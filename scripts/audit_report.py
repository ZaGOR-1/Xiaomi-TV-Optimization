"""Structured audit results, report publication and offline comparison."""

import ipaddress
import json
import math
import os
import re
import subprocess
from collections import Counter
from datetime import datetime
from pathlib import Path
from uuid import uuid4

version = "0.3.0"
SCHEMA = 1
STATUSES = ("PASS", "WARN", "FAIL", "UNKNOWN", "UNAVAILABLE", "NOT TESTED")
TERMINAL_ESCAPE = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\))")
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")
SENSITIVE = re.compile(
    r"(?i)\b(?:account\s*\{|(?:account(?:name|id|email)?|email|user(?:name|_id)|"
    r"serial(?:no|number)?|[b]?ssid|token|password|passwd|psk|authorization|cookie|"
    r"hostname|host|credential|api[_-]?key)\b\s*[:=]|\bbearer\s+\S+)"
)
ADDRESS = re.compile(
    r"(?i)(?<![\w:])(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}(?![\w:])|"
    r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])|"
    r"(?<![\w:])[0-9a-f:.]*:[0-9a-f:.]+(?:%[\w.-]+)?|"
    r"(?<![\w:])::(?![\w:])"
)
EMAIL = re.compile(r"(?i)[\w.!#$%&'*+/=?^{}|~-]+(?:@|%40|\\u0040)[\w.-]+")


def sanitize_diagnostic(value):
    def redact(match):
        token = match[0]
        for candidate in (token, token.rstrip(".")):
            try:
                address = ipaddress.ip_address(candidate)
            except ValueError:
                continue
            return f"[redacted IPv{address.version}]" + token[len(candidate):]
        if re.fullmatch(r"(?i)(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}", token):
            return "[redacted MAC]"
        return token

    value = CONTROL.sub("", TERMINAL_ESCAPE.sub("", value))
    return "\n".join("[redacted diagnostic line]" if SENSITIVE.search(line)
                     else ADDRESS.sub(redact, EMAIL.sub("[redacted account]", line))
                     for line in value.splitlines())


class CommandError(ValueError):
    """A failed diagnostic with a fixed, shareable reason."""


def command_reason(output):
    output = output.lower()
    for markers, reason in (
        (("permission denied", "permission denial", "operation not permitted", "securityexception"),
         "permission denied"),
        (("not found", "unknown command", "unknown option", "can't find service",
          "invalid option", "not supported"), "unsupported command or missing source"),
        (("offline", "unauthorized", "no devices"), "ADB transport unavailable"),
    ):
        if any(marker in output for marker in markers):
            return reason
    return "command failed or returned diagnostics"


def result(status, source, data=None, reason=None):
    return {"status": status, "source": source, "data": data, "reason": reason}


def probe(source, collect):
    try:
        data = collect()
    except subprocess.TimeoutExpired:
        return result("UNAVAILABLE", source, reason="timeout")
    except CommandError as error:
        return result("UNAVAILABLE", source, reason=str(error))
    except OSError:
        return result("UNAVAILABLE", source, reason="local execution error")
    except (ValueError, KeyError, IndexError):
        return result("UNKNOWN", source, reason="unrecognized or inconsistent data")
    if data is None:
        return result("UNAVAILABLE", source, reason="metric missing")
    return result("PASS", source, data)


def data(report, name):
    row = report["checks"].get(name, {})
    return row.get("data")


PACKAGE_ID = re.compile(r"(?:android|mitv\.service|[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+)")
FIRMWARE = re.compile(r"[A-Z][A-Z0-9]{1,19}(?:\.[0-9]{1,12}){1,5}")
SCOPE = {"model": "MiTV-MOOR2", "device": "venom", "product": "flipped"}
STOCK_HOME = "com.google.android.apps.tv.launcherx/.home.HomeActivity"
ANIMATION_KEYS = ("window_animation_scale", "transition_animation_scale", "animator_duration_scale")
METRICS = {
    "cpu": ("busy_pct.median", "busy_pct.mean", "busy_pct.min", "busy_pct.max",
            "iowait_pct.median", "sample_interval_seconds"),
    "memory": ("total_kib", "available_kib", "swap_total_kib", "swap_used_kib"),
    "zram": ("capacity_bytes", "logical_bytes", "compressed_bytes", "physical_bytes"),
    "thermal": ("cpu_max_c", "status"),
    "storage": ("total_kib", "used_kib", "available_kib"),
    "load": ("one_minute", "five_minutes", "fifteen_minutes"),
}


def fields(value):
    return value if isinstance(value, dict) else {}


def numeric(value):
    return value if type(value) in (int, float) and abs(value) < 2**63 and math.isfinite(value) else None


def metric(value, path):
    for key in path.split("."):
        value = fields(value).get(key)
    return numeric(value)


def string_match(value, pattern):
    return value if isinstance(value, str) and re.fullmatch(pattern, value) else None


def imported_policy(report):
    row = fields(report["checks"].get("protected_packages"))
    raw = fields(row.get("data"))
    # Use the checked-in registry as an allowlist for imported policy output.
    root = Path(__file__).resolve().parents[1]
    spec = json.loads((root / "devices/mitv-moor2/device.json").read_text(encoding="utf-8"))
    safe = {}
    for key in ("missing", "unexpected_disabled", "historical_exceptions"):
        items = raw.get(key)
        if isinstance(items, list):
            safe[key] = sorted(set(x for x in items if isinstance(x, str) and x in spec["protected"]))
    status = row.get("status", "UNKNOWN")
    if status not in STATUSES:
        status = "UNKNOWN"
    return result(status, "current report policy", safe)


def compare(before, after):
    differences = {"protected_packages": imported_policy(after)}

    def changed(name, old, new, severity="WARN"):
        if old is None or new is None:
            differences[name] = result("UNKNOWN", "two reports", reason="field unavailable or incomparable")
        elif old != new:
            differences[name] = result(severity, "two reports", {"before": old, "after": new})

    old_id, new_id = fields(data(before, "identity")), fields(data(after, "identity"))
    if any(old_id.get(key) != expected or new_id.get(key) != expected for key, expected in SCOPE.items()):
        differences["device_comparability"] = result("FAIL", "two reports",
                                                      reason="device family differs or is unknown")
        return differences
    for key, pattern in (("firmware", FIRMWARE), ("sdk", r"[0-9]{1,3}")):
        changed(key, string_match(old_id.get(key), pattern), string_match(new_id.get(key), pattern))
    old_os, new_os = fields(data(before, "android")), fields(data(after, "android"))
    changed("security_patch", string_match(old_os.get("security_patch"), r"\d{4}-\d{2}-\d{2}"),
            string_match(new_os.get("security_patch"), r"\d{4}-\d{2}-\d{2}"))

    def home(value):
        return ("stock" if value == STOCK_HOME else "changed component") if isinstance(value, str) else None

    old_home, new_home = data(before, "home"), data(after, "home")
    changed("home", home(old_home), home(new_home))
    if isinstance(old_home, str) and isinstance(new_home, str) and old_home != new_home:
        differences.setdefault("home", result("WARN", "two reports", reason="HOME component changed"))
    for key in ANIMATION_KEYS:
        old, new = fields(data(before, "animations")), fields(data(after, "animations"))
        # A captured absent key differs from unavailable animation data.
        def scale(values):
            if key in values and values[key] is None:
                return "unset"
            return string_match(values.get(key), r"(?:[0-9]{1,4}(?:\.[0-9]{1,8})?|\.[0-9]{1,8})")

        changed(key, scale(old), scale(new))
    old, new = fields(data(before, "packages")), fields(data(after, "packages"))
    for key in ("installed", "enabled", "disabled"):
        changed(f"package_count_{key}", metric(old, f"counts.{key}"), metric(new, f"counts.{key}"), "PASS")

    def packages(values):
        return {key: fields(value) for key, value in fields(values).items() if PACKAGE_ID.fullmatch(key)}

    old_items, new_items = old.get("items"), new.get("items")
    if not isinstance(old_items, dict) or not isinstance(new_items, dict):
        differences["package_ids"] = result("UNKNOWN", "two reports", reason="complete inventory IDs unavailable")
    else:
        old_ids, new_ids = packages(old_items).keys(), packages(new_items).keys()
        if added := sorted(new_ids - old_ids):
            differences["new_packages"] = result("PASS", "two inventories", added)
        if missing := sorted(old_ids - new_ids):
            differences["missing_packages"] = result("WARN", "two inventories", missing)
    old_items = packages(old_items if isinstance(old_items, dict) else old.get("known_items"))
    new_items = packages(new_items if isinstance(new_items, dict) else new.get("known_items"))
    for name in sorted(old_items.keys() & new_items):
        old_item, new_item = old_items[name], new_items[name]

        def state(item):
            value = item.get("effective")
            return value if value in ("enabled", "disabled") else None

        def override(item):
            value = item.get("override")
            return value if type(value) is int and 0 <= value <= 4 else None

        changed(f"{name}/effective", state(old_item), state(new_item))
        changed(f"{name}/override", override(old_item), override(new_item))
        previous, current = metric(old_item, "version_code"), metric(new_item, "version_code")
        routine = (previous is not None and current is not None and current > previous
                   and state(old_item) is not None and state(old_item) == state(new_item)
                   and override(old_item) is not None and override(old_item) == override(new_item))
        changed(f"{name}/version_code", previous, current, "PASS" if routine else "WARN")
    for check, paths in METRICS.items():
        for path in paths:
            changed(f"{check}/{path}", metric(data(before, check), path), metric(data(after, check), path), "PASS")
    for package in ("com.google.android.apps.tv.launcherx", "com.google.android.gms"):
        def pss_value(source):
            row = fields(fields(data(source, "pss")).get(package))
            values = row.get("data")
            if isinstance(values, list) and values and all(numeric(value) is not None for value in values):
                return numeric(sum(values))
            return None

        changed(f"pss/{package}", pss_value(before), pss_value(after), "PASS")
    return differences


def read_report(path):
    with path.open(encoding="utf-8") as handle:
        report = json.load(handle)
    if (not isinstance(report, dict) or report.get("schema_version") != SCHEMA
            or report.get("kind") != "tv-audit" or not isinstance(report.get("checks"), dict)
            or not isinstance(report.get("captured_at"), str)
            or any(not isinstance(row, dict) or row.get("status") not in STATUSES
                   for row in report["checks"].values())):
        raise ValueError("Unsupported or malformed audit report")
    stamp = report["captured_at"]
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2}))?", stamp):
        raise ValueError("Invalid report timestamp")
    datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    return report


def markdown(report):
    lines = ["# Xiaomi TV audit", "", f"Toolkit {report['toolkit_version']}",
             f"Captured {report['captured_at']}", "", "## Status summary", ""]
    lines.extend(f"- {key} · {value}" for key, value in report["summary"].items())
    for section in ("provenance", "checks", "differences", "functional_acceptance",
                    "limitations", "recommended_actions"):
        if section in report:
            # Indented code prevents report values from turning into Markdown or HTML.
            lines.extend(("", f"## {section.replace('_', ' ').capitalize()}", ""))
            content = json.dumps(report[section], ensure_ascii=False, indent=2, sort_keys=True)
            lines.extend(f"    {line}" for line in content.splitlines())
    return "\n".join(lines) + "\n"


def check_windows_acl(parent, create=False):
    # Use SIDs to avoid locale-specific names. The destination must be an existing private directory.
    script = """
$ErrorActionPreference = 'Stop'
$self = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$allowed = @($self, 'S-1-5-18', 'S-1-5-32-544')
if ($env:TV_AUDIT_MAKE_PRIVATE -eq '1') {
    $null = New-Item -ItemType Directory -Path $env:TV_AUDIT_ACL_PATH -ErrorAction Stop
    $newAcl = Get-Acl -LiteralPath $env:TV_AUDIT_ACL_PATH
    $newAcl.SetAccessRuleProtection($true, $false)
    foreach ($sid in $allowed) {
        $id = [Security.Principal.SecurityIdentifier]::new($sid)
        $rule = [Security.AccessControl.FileSystemAccessRule]::new(
            $id, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow')
        $newAcl.AddAccessRule($rule)
    }
    Set-Acl -LiteralPath $env:TV_AUDIT_ACL_PATH -AclObject $newAcl
}
$p = Get-Item -LiteralPath $env:TV_AUDIT_ACL_PATH
if (!$p.PSIsContainer) { exit 1 }
$acl = Get-Acl -LiteralPath $p.FullName
$owner = $acl.GetOwner([Security.Principal.SecurityIdentifier]).Value
if ($owner -notin $allowed) { exit 1 }
foreach ($rule in $acl.GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier])) {
    if ($rule.AccessControlType -eq 'Allow' -and $rule.IdentityReference.Value -notin $allowed) { exit 1 }
}
exit 0
"""
    try:
        check = subprocess.run(
            ["pwsh.exe", "-NoProfile", "-NonInteractive", "-Command", script],
            env={**os.environ, "TV_AUDIT_ACL_PATH": str(parent), "TV_AUDIT_MAKE_PRIVATE": str(int(create))},
            capture_output=True, timeout=15, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        raise ValueError("PowerShell 7 is required to verify the Windows report directory ACL") from None
    if check.returncode:
        raise ValueError("Report parent ACL must allow only this user, Windows SYSTEM and Administrators")


def publish(report, args, toolkit):
    report["summary"] = dict.fromkeys(STATUSES, 0) | dict(
        Counter(row["status"] for row in report["checks"].values())
    )
    output = markdown(report) if args.format == "markdown" else toolkit.encoded(report).decode()
    if args.stdout:
        print(output, end="")
        return
    ext = "md" if args.format == "markdown" else "json"
    if args.output:
        path = args.output.resolve()
    else:
        base = Path(os.environ.get("LOCALAPPDATA", Path.home())) if os.name == "nt" else Path.home()
        folder = base / ".xiaomi-tv-audits"
        if folder.resolve().is_relative_to(toolkit.ROOT):
            raise ValueError("Report directory must be outside the repository")
        if os.name == "nt" and not folder.exists():
            check_windows_acl(folder, create=True)
        else:
            folder.mkdir(mode=0o700, exist_ok=True)
        path = folder.resolve() / f"{report['kind']}-{uuid4().hex}.{ext}"
    if path.is_relative_to(toolkit.ROOT):
        raise ValueError("Report path must be outside the repository")
    if os.name == "nt":
        check_windows_acl(path.parent)
    else:
        mode = path.parent.stat().st_mode
        if mode & 0o077:
            raise ValueError("Report parent must be private (chmod 700)")
    try:
        toolkit.durable_write(path, output.encode("utf-8"))
    except OSError as error:
        if os.name == "nt" and getattr(error, "winerror", None) in (1, 50):
            raise ValueError("Report destination must support hard links, such as local NTFS") from None
        raise
    print(f"Saved {path.name}")


def add_commands(sub):
    audit = sub.add_parser("full-audit", allow_abbrev=False)
    audit.add_argument("--serial", required=True)
    audit.add_argument("--timeout", type=int, choices=range(10, 21), default=15)
    audit.add_argument("--samples", type=int, choices=range(1, 21), default=5)
    audit.add_argument("--interval", type=float, default=6)
    audit.add_argument("--baseline", type=Path)
    audit.add_argument("--acceptance", type=Path, help="Optional owner-supplied status-only JSON")
    audit.add_argument("--network", action="store_true")
    audit.add_argument("--resolver", help="Literal IP address, queried from this host")
    audit.add_argument("--upstream", help="Optional literal resolver IP queried from this host")
    audit.add_argument("--resolver-port", type=int, default=53)
    audit.add_argument("--upstream-port", type=int, default=53)
    audit.add_argument("--allow-domain", action="append", default=[])
    audit.add_argument("--block-domain", action="append", default=[])
    audit.add_argument("--openwrt", help="Existing trusted OpenSSH host alias")
    audit.add_argument("--ipv4-target", help="Optional literal IP for an Android ICMP probe")
    audit.add_argument("--ipv6-target", help="Optional literal IP for an Android ICMP probe")
    audit.add_argument("--openwrt-list", help="Optional active dnsmasq-format list path on the router")
    audit.add_argument("--openwrt-cache", help="Optional gzip cache path on the router")
    comparison = sub.add_parser("compare-baseline", allow_abbrev=False)
    comparison.add_argument("baseline", type=Path)
    comparison.add_argument("current", type=Path)
    for command in (audit, comparison):
        command.add_argument("--format", choices=("json", "markdown"), default="json")
        destination = command.add_mutually_exclusive_group()
        destination.add_argument("--stdout", action="store_true")
        destination.add_argument("--output", type=Path)


def comparison_command(args, toolkit):
    before, after = read_report(args.baseline), read_report(args.current)
    diffs = compare(before, after)
    report = {
        "schema_version": SCHEMA, "kind": "baseline-comparison", "toolkit_version": version,
        "captured_at": toolkit.utc(), "checks": diffs,
        "provenance": {"baseline_timestamp": before["captured_at"],
                       "current_timestamp": after["captured_at"]},
        "limitations": ["Performance differences are observational. Physical device identity is not verified."],
    }
    publish(report, args, toolkit)
    return 1 if any(row["status"] == "FAIL" for row in diffs.values()) else 0


def audit_command(adb, args, toolkit):
    from audit_device import collect

    if not 0.25 <= args.interval <= 15:
        raise ValueError("Sample interval must be 0.25–15 seconds")
    before = read_report(args.baseline) if args.baseline else None
    report = collect(adb, args, toolkit)
    if before:
        report["differences"] = compare(before, report)
        report["provenance"]["baseline_timestamp"] = before["captured_at"]
    publish(report, args, toolkit)
    return int(any(row["status"] == "FAIL" for row in report["checks"].values())
               or "FAIL" in report["functional_acceptance"].values())
