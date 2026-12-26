"""Optional DNS probes from the host and read-only router diagnostics."""

import ipaddress
import re
import secrets
import shlex
import socket
import struct
import subprocess
import time

from audit_report import CommandError, command_reason, probe, result

DOMAIN_LABEL = re.compile(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?")
RECORDS = {"A": 1, "AAAA": 28}
RCODES = {2: "SERVFAIL", 3: "NXDOMAIN", 5: "REFUSED"}


def domain_name(value):
    value = value.removesuffix(".").lower()
    if len(value) > 253 or not all(DOMAIN_LABEL.fullmatch(label) for label in value.split(".")):
        raise ValueError("Control domains must be ASCII DNS names")
    return value


def literal(value):
    if "%" in value:
        raise ValueError("Scoped addresses are unsupported")
    try:
        return ipaddress.ip_address(value)
    except ValueError:
        raise ValueError("Network targets must be literal IP addresses") from None


def validate_options(args):
    if args.openwrt and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", args.openwrt):
        raise ValueError("OpenWrt requires a trusted SSH alias")
    if args.openwrt_list and (not args.openwrt or not args.openwrt_list.startswith("/")
                             or not re.fullmatch(r"/[A-Za-z0-9_./-]{1,240}", args.openwrt_list)):
        raise ValueError("OpenWrt blocklist requires an SSH alias and an absolute router file path")
    if args.openwrt_cache and (not args.openwrt or not re.fullmatch(r"/[A-Za-z0-9_./-]{1,240}", args.openwrt_cache)):
        raise ValueError("OpenWrt cache requires an SSH alias and an absolute gzip file path")
    if not all(1 <= port <= 65535 for port in (args.resolver_port, args.upstream_port)):
        raise ValueError("DNS port must be 1–65535")
    if args.upstream and not args.resolver:
        raise ValueError("Upstream comparison requires a local resolver")
    if len(args.allow_domain) + len(args.block_domain) > 12:
        raise ValueError("At most 12 DNS controls are supported")
    allow, block = map(lambda seq: {domain_name(x) for x in seq}, (args.allow_domain, args.block_domain))
    if allow & block:
        raise ValueError("A DNS name cannot be both an allow and block control")
    if args.resolver and not (allow or block):
        raise ValueError("Provide at least one DNS control")
    if (allow or block) and not (args.resolver or args.openwrt_list):
        raise ValueError("DNS controls need a resolver or router blocklist")
    for family, value in ((4, args.ipv4_target), (6, args.ipv6_target)):
        if value and literal(value).version != family:
            raise ValueError("Connectivity target address family mismatch")
    for target in (args.resolver, args.upstream):
        if target:
            literal(target)


def read_name(packet, offset):
    labels, traversed, end = [], set(), None
    length = 0
    while offset < len(packet):
        if offset in traversed or len(traversed) > 127:
            raise ValueError("Invalid DNS name compression")
        traversed.add(offset)
        size = packet[offset]
        offset += 1
        if not size:
            return b".".join(labels).lower(), end if end is not None else offset
        if size & 0xC0 == 0xC0:
            if offset >= len(packet):
                break
            target = ((size & 0x3F) << 8) | packet[offset]
            if target < 12 or target >= offset - 1:
                raise ValueError("Invalid DNS compression pointer")
            end = offset + 1 if end is None else end
            offset = target
        elif size <= 63 and offset + size <= len(packet):
            label = packet[offset:offset + size]
            if b"." in label:
                raise ValueError("Ambiguous DNS label")
            labels.append(label)
            length += size + 1
            if length > 254:
                raise ValueError("DNS name too long")
            offset += size
        else:
            break
    raise ValueError("Incomplete DNS name")


def classify(packet, txid, domain, record):
    if len(packet) < 12:
        raise ValueError("Incomplete DNS header")
    ident, flags, questions, answers, authority, additional = struct.unpack_from("!6H", packet)
    if ident != txid or not flags & 0x8000 or flags & 0x7800 or questions != 1:
        raise ValueError("DNS response does not match the query")
    queried, offset = read_name(packet, 12)
    qtype = RECORDS[record]
    if queried != domain.encode("ascii") or packet[offset:offset + 4] != struct.pack("!HH", qtype, 1):
        raise ValueError("DNS question mismatch")
    if flags & 0x0200:
        return "TRUNCATED"
    offset += 4
    address_owners, cname, extended = set(), {}, None
    for index in range(answers + authority + additional):
        name, offset = read_name(packet, offset)
        if len(packet) < offset + 10:
            raise ValueError("Truncated resource record")
        kind, record_class, ttl, size = struct.unpack_from("!HHIH", packet, offset)
        offset += 10
        end = offset + size
        if end > len(packet):
            raise ValueError("Truncated resource data")
        if kind == 41:
            if extended is not None or name or index < answers + authority:
                raise ValueError("Invalid OPT record")
            extended = ttl >> 24
        if index < answers and record_class == 1:
            if kind == qtype:
                if size != (4 if record == "A" else 16):
                    raise ValueError("Invalid address record")
                address_owners.add(name)
            elif kind == 5:
                canonical, finish = read_name(packet, offset)
                if finish != end or (name in cname and cname[name] != canonical):
                    raise ValueError("Invalid DNS alias record")
                cname[name] = canonical
        offset = end
    if offset != len(packet):
        raise ValueError("Unexpected DNS trailing bytes")
    code = (flags & 0x0F) | ((extended or 0) << 4)
    if code:
        return RCODES.get(code, f"RCODE_{code}")
    seen = set()
    while queried in cname:
        if queried in seen:
            raise ValueError("DNS alias loop")
        seen.add(queried)
        queried = cname[queried]
    return "ADDRESS" if queried in address_owners else "NOERROR_NO_ADDRESS"


def query(address, port, domain, record, transport, timeout):
    address = literal(address)
    family = socket.AF_INET if address.version == 4 else socket.AF_INET6
    socktype = socket.SOCK_STREAM if transport == "TCP" else socket.SOCK_DGRAM
    txid = secrets.randbelow(65536)
    question = b"".join(bytes((len(label),)) + label.encode("ascii") for label in domain.split(".")) + b"\0"
    packet = struct.pack("!6H", txid, 0x0100, 1, 0, 0, 0) + question + struct.pack("!HH", RECORDS[record], 1)
    deadline = time.monotonic() + timeout

    def set_remaining(sock):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError
        sock.settimeout(remaining)

    def receive(sock, size):
        chunks = bytearray()
        while len(chunks) < size:
            set_remaining(sock)
            chunk = sock.recv(size - len(chunks))
            if not chunk:
                raise ValueError("Incomplete DNS TCP response")
            chunks.extend(chunk)
        return bytes(chunks)

    try:
        with socket.socket(family, socktype) as sock:
            set_remaining(sock)
            sock.connect((str(address), port))
            set_remaining(sock)
            if transport == "TCP":
                sock.sendall(struct.pack("!H", len(packet)) + packet)
                size = struct.unpack("!H", receive(sock, 2))[0]
                reply = receive(sock, size)
            else:
                sock.sendall(packet)
                set_remaining(sock)
                reply = sock.recv(65535)
        return classify(reply, txid, domain, record)
    except TimeoutError:
        return "TIMEOUT"
    except OSError:
        return "NETWORK_ERROR"
    except ValueError:
        return "INVALID_RESPONSE"


def openwrt_ssh(alias, timeout, *words):
    # OpenSSH invokes a remote shell. Quote every word and keep the alias in the positional slot.
    try:
        process = subprocess.run(
            ["ssh", "-T", "-a", "-x", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
             "-o", "ClearAllForwardings=yes", "-o", "PermitLocalCommand=no",
             "-o", "ControlMaster=no", "-o", "ControlPath=none",
             "-o", f"ConnectTimeout={timeout}", "--", alias, shlex.join(words)],
            stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace",
            timeout=timeout, check=False,
        )
    except FileNotFoundError:
        raise CommandError("SSH executable unavailable") from None
    if process.returncode or process.stderr.strip():
        raise CommandError(command_reason(process.stdout + "\n" + process.stderr))
    return process.stdout.strip()


def router_board(output):
    import json

    release = json.loads(output)["release"]
    allowed = {
        "version": r"\d{2}\.\d{2}\.\d+(?:-rc\d+)?",
        "target": r"(?:mediatek/filogic)",
    }
    if not all(re.fullmatch(pattern, release.get(key, "")) for key, pattern in allowed.items()):
        return None
    return {**{key: release[key] for key in allowed}, "ax3000t": "ax3000t" in output.lower()}


def router_service(output, name):
    import json

    values = json.loads(output)
    instances = values[name]["instances"] if name in values else {}
    flags = [entry["running"] for entry in instances.values()]
    if not all(type(value) is bool for value in flags):
        raise ValueError("Invalid service status")
    return {"instances": len(flags), "running": sum(flags)}


def router_dnsmasq_config(output):
    sections = re.findall(r"(?m)^dhcp\.(@dnsmasq\[\d+\]|[A-Za-z0-9_]+)=dnsmasq$", output)
    if not sections:
        return None
    settings = []
    for section in sections:
        row = {}
        for key in ("noresolv", "allservers"):
            value = re.search(rf"(?m)^dhcp\.{re.escape(section)}\.{key}='([01])'$", output)
            row[key] = bool(int(value[1])) if value else None
        settings.append(row)
    return settings


def router_proxy_config(output):
    providers = {
        "cloudflare": {"https://cloudflare-dns.com/dns-query", "https://1.1.1.1/dns-query"},
        "quad9": {"https://dns.quad9.net/dns-query", "https://dns11.quad9.net/dns-query"},
    }
    urls = re.findall(r"(?m)^https-dns-proxy\.[^=\s]+\.resolver_url='([^'\n]+)'$", output)
    ports = re.findall(r"(?m)^https-dns-proxy\.[^=\s]+\.listen_port='(\d{1,5})'$", output)
    if not urls:
        return None
    return {"configured_providers": sorted(name for name, known in providers.items() if known & set(urls)),
            "other_provider_entries": sum(not any(url in known for known in providers.values()) for url in urls),
            "configured_listener_count": len(ports)}


def interception(output):
    if not re.search(r"(?m)^\s*table inet fw4 \{", output):
        return None
    hints = {}
    for protocol in ("tcp", "udp"):
        hints[protocol] = any(
            re.search(rf"\b{protocol} dport (?:53\b|\{{[^}}]*\b53\b)", line)
            and re.search(r"\b(?:redirect|dnat)\b", line.split("comment ", 1)[0])
            for line in output.splitlines()
        )
    return {"rule_hints": hints, "empirically_verified": False}


def dnsmasq_rule(line, domain):
    match = re.fullmatch(r"(?:server|address)=/([^/\s]+)/(?:#)?", line.strip())
    return bool(match and (domain == match[1] or domain.endswith("." + match[1])))


def blocklist_evidence(ssh, path, domain):
    # Map grep's documented no-match status to successful empty output.
    labels = domain.split(".")
    for index in range(len(labels)):
        suffix = ".".join(labels[index:])
        rows = ssh("sh", "-c", 'grep "$@"; code=$?; [ "$code" -eq 0 ] || [ "$code" -eq 1 ]',
                   "grep", "-F", "-m", "10", "--", f"/{suffix}/", path)
        if any(dnsmasq_rule(row, domain) for row in rows.splitlines()):
            return True
    return False


def openwrt(args, domains):
    def ssh(*words):
        return openwrt_ssh(args.openwrt, args.timeout, *words)

    checks = {
        "router_identity": probe("ubus system board", lambda: router_board(ssh("ubus", "call", "system", "board"))),
        "router_interception": probe("fw4 nftables table", lambda: interception(
            ssh("nft", "list", "table", "inet", "fw4"))),
        "router_dnsmasq_config": probe("UCI dnsmasq flags", lambda: router_dnsmasq_config(
            ssh("uci", "-q", "show", "dhcp"))),
        "router_proxy_config": probe("UCI proxy provider allowlist", lambda: router_proxy_config(
            ssh("uci", "-q", "show", "https-dns-proxy"))),
        "router_firewall_validation": probe("fw4 check", lambda:
                                              True if "Ruleset passes nftables check." in ssh("fw4", "check")
                                              else None),
    }
    for name in ("dnsmasq", "https-dns-proxy", "adblock-fast"):
        row = probe("ubus service list", lambda: router_service(
            ssh("ubus", "call", "service", "list", '{"name":"' + name + '"}'), name))
        if row["data"] is not None and not row["data"]["running"]:
            row["status"] = "WARN" if name != "adblock-fast" else "UNKNOWN"
        checks["router_" + name] = row
    if args.openwrt_cache:
        checks["router_cache"] = probe("gzip -t on specified cache", lambda: (
            ssh("gzip", "-t", "--", args.openwrt_cache), True
        )[1])
    if args.openwrt_list:
        path = args.openwrt_list
        checks["router_blocklist"] = probe("specified router list file", lambda: {
            "lines": int(ssh("wc", "-l", path).split()[0]), "size_bytes": int(ssh("wc", "-c", path).split()[0]),
            "modified_epoch": int(ssh("stat", "-c", "%Y", path)),
        })
        for tag, domain in domains:
            if tag.startswith("block_"):
                checks[f"router_rule_{tag}"] = probe("specified dnsmasq-format list",
                                                    lambda: blocklist_evidence(ssh, path, domain))
    return checks


def private_dns(adb):
    mode = adb.shell("settings", "get", "global", "private_dns_mode")
    specifier = adb.shell("settings", "get", "global", "private_dns_specifier")
    if mode not in {"null", "off", "opportunistic", "hostname"} or not specifier:
        raise ValueError("Unrecognized Private DNS settings")
    return {"mode": mode, "specifier_configured": specifier != "null"}


def default_dns_path(text):
    active = re.search(r"(?m)^Active default network:\s*(\d+)\s*$", text)
    if not active:
        return None
    candidates = [line for line in text.splitlines()
                  if f"network{{{active[1]}}}" in line and "DnsAddresses:" in line]
    if len(candidates) != 1:
        return None
    value = re.search(r"DnsAddresses:\s*\[([^\]]*)\]", candidates[0])
    if not value:
        return None
    resolvers = [literal(address.strip().lstrip("/")) for address in value[1].split(",") if address.strip()]
    active_mode = re.search(r"UsePrivateDns:\s*(true|false)\b", candidates[0])
    return {"address_families": sorted({resolver.version for resolver in resolvers}),
            "resolver_count": len(resolvers),
            "private_dns_active": active_mode[1] == "true" if active_mode else None}


def dns_result(tag, record, transport, local, upstream, evidence):
    allow = tag.startswith("allow_")
    matching_observations = bool(evidence and upstream == "ADDRESS" and local == "NXDOMAIN")
    attribution = "not_applicable" if allow else "unconfirmed"
    if local in {"TIMEOUT", "NETWORK_ERROR"}:
        status, reason = "UNAVAILABLE", "Host resolver did not return a usable response"
    elif local in {"INVALID_RESPONSE", "TRUNCATED"}:
        status, reason = "UNKNOWN", "The host response could not be classified"
    elif allow:
        status = "PASS" if local == "ADDRESS" else "WARN"
        reason = None if local == "ADDRESS" else "Allow control did not return an address for this query type"
    elif local == "ADDRESS":
        status, reason = "WARN", "Block control returned an address; address or interception policy is unverified"
    else:
        status = "UNKNOWN"
        if matching_observations:
            reason = "Responses match the supplied rule, but the resolver's active list is unverified"
        elif local == "NXDOMAIN":
            reason = "NXDOMAIN was observed; upstream and active-rule evidence do not establish intentional filtering"
        else:
            reason = "This DNS response does not establish intentional filtering"
    return result(status, "host DNS probe", {
        "origin": "host", "control": tag, "record": record, "transport": transport,
        "local": local, "upstream": upstream, "filtering_attribution": attribution,
        "matching_list_rule": evidence, "consistent_with_list_filtering": matching_observations,
        "resolver_list_link_verified": False,
    }, reason)


def collect_network(adb, args):
    checks = {}
    if args.network or args.ipv4_target or args.ipv6_target:
        checks["private_dns"] = probe("Android global Private DNS settings", lambda: private_dns(adb))
        checks["default_dns_path"] = probe("Android default link properties", lambda: default_dns_path(
            adb.shell("dumpsys", "connectivity")))
        for flag, target in (("-4", args.ipv4_target), ("-6", args.ipv6_target)):
            checks[f"ipv{flag[1]}_default_route"] = probe("Android route configuration", lambda: {
                "present": any(line.startswith("default ") for line in
                               adb.shell("ip", flag, "route", "show", "table", "all").splitlines())
            })
            check = result("NOT TESTED", "Android-originated ICMP", reason="no target supplied")
            if target:
                check = probe("Android-originated ICMP", lambda: bool(re.search(
                    r"\b[1-9]\d* (?:packets )?received\b",
                    adb.shell("ping" if flag == "-4" else "ping6", "-c", "1", "-W", "2", str(literal(target))),
                )))
                if check["data"] is False:
                    check.update(status="UNKNOWN", reason="no confirmed ICMP reply")
            checks[f"ipv{flag[1]}_connectivity"] = check
    domains = [(f"{kind}_{i}", domain_name(domain))
               for kind, values in (("allow", args.allow_domain), ("block", args.block_domain))
               for i, domain in enumerate(values, 1)]
    if args.openwrt:
        checks.update(openwrt(args, domains))
    if args.resolver:
        for tag, domain in domains:
            evidence = checks.get(f"router_rule_{tag}", {}).get("data")
            for record in RECORDS:
                for transport in ("UDP", "TCP"):
                    local = query(args.resolver, args.resolver_port, domain, record, transport, args.timeout)
                    upstream = query(args.upstream, args.upstream_port, domain, record, transport, args.timeout) \
                        if args.upstream else None
                    checks[f"dns_{tag}_{record}_{transport.lower()}"] = dns_result(
                        tag, record, transport, local, upstream, evidence,
                    )
    if not checks:
        checks["network"] = result("NOT TESTED", "network audit", reason="opt-in")
    return checks
