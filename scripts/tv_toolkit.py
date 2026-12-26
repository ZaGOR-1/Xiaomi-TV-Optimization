#!/usr/bin/env python3
"""Inspect one authorized Android TV and selectively manage reviewed settings."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from audit_report import (
    CommandError, add_commands, audit_command, command_reason, comparison_command, sanitize_diagnostic, version,
)

from private_output import check_windows_acl, new_destination, private_directory

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = re.compile(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+")
SERIAL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:\[\]%-]{0,127}")
TRANSPORT_ID = re.compile(r"transport_id:([1-9][0-9]{0,18})")
PACKAGE_HEADER = re.compile(r"^  Package \[([^\]]+)\]", re.M)
USER_ZERO = re.compile(r"^    User 0: (.*)$", re.M)
ANIMATIONS = ("window_animation_scale", "transition_animation_scale", "animator_duration_scale")
ANIMATION_VALUE = re.compile(r"(?:[0-9]{1,4}(?:\.[0-9]{1,8})?|\.[0-9]{1,8})")
PROFILES = {
    "conservative": "selective",
    "balanced": "selective",
    "owner-baseline": "observed",
    "experimental": "research",
}
# This independent, narrow write allowlist rejects any additions to editable profile data.
OPTIONAL_APPS = {
    "com.amazon.amazonvideo.livingroom",
    "com.google.android.youtube.tvmusic",
    "com.iqiyi.i18n.tv",
    "com.netflix.ninja",
}
PACKAGE_COMMAND = {0: "default-state", 1: "enable", 3: "disable-user"}
PROPERTIES = {
    "model": "ro.product.model",
    "device": "ro.product.device",
    "product": "ro.product.name",
    "firmware": "ro.build.display.id",
    "sdk": "ro.build.version.sdk",
}
DETAILS = {
    "android": ("getprop", "ro.build.version.release"),
    "platform": ("getprop", "ro.board.platform"),
    "abi": ("getprop", "ro.product.cpu.abilist"),
    "security-patch": ("getprop", "ro.build.version.security_patch"),
    "boot-lock": ("getprop", "ro.boot.vbmeta.device_state"),
    "verified-boot": ("getprop", "ro.boot.verifiedbootstate"),
    "selinux": ("getenforce",),
    "kernel": ("uname", "-r"),
}
PERFORMANCE = {
    "uptime": ("cat", "/proc/uptime"),
    "load": ("cat", "/proc/loadavg"),
    "cpu": ("head", "-n", "5", "/proc/stat"),
    "frequency": (
        "cat", "/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq",
        "/sys/devices/system/cpu/cpu1/cpufreq/scaling_cur_freq",
        "/sys/devices/system/cpu/cpu2/cpufreq/scaling_cur_freq",
        "/sys/devices/system/cpu/cpu3/cpufreq/scaling_cur_freq",
    ),
    "top": ("top", "-b", "-n", "1", "-m", "15", "-o", "PID,STAT,%CPU,%MEM,TIME+"),
    "memory": ("cat", "/proc/meminfo"),
    "zram": ("cat", "/sys/block/zram0/disksize", "/sys/block/zram0/mm_stat"),
    "storage": ("df", "-h", "/data"),
    "thermal": ("dumpsys", "thermalservice"),
    "gms-pss": ("dumpsys", "meminfo", "com.google.android.gms"),
    "launcher-pss": ("dumpsys", "meminfo", "com.google.android.apps.tv.launcherx"),
}
DEEP = {
    **PERFORMANCE,
    "process-states": ("ps", "-A", "-o", "PID,STAT"),
    "memory-pressure": ("cat", "/proc/pressure/memory"),
    "io-pressure": ("cat", "/proc/pressure/io"),
    "buffers": ("logcat", "-g"),
    "kernel-recent": ("logcat", "-b", "kernel", "-d", "-t", "100"),
    "home": (
        "cmd", "package", "resolve-activity", "--brief", "--user", "0",
        "-a", "android.intent.action.MAIN", "-c", "android.intent.category.HOME",
    ),
}
NETWORK = {
    "private-dns-mode": ("settings", "get", "global", "private_dns_mode"),
    "private-dns-specifier": ("settings", "get", "global", "private_dns_specifier"),
    "network-services": ("dumpsys", "-l"),
    "ipv4-route": ("ip", "-4", "route"),
    "ipv6-route": ("ip", "-6", "route"),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def device_spec():
    return load_json(ROOT / "devices/mitv-moor2/device.json")


def package_id(value):
    return isinstance(value, str) and bool(PACKAGE.fullmatch(value))


def load_profile(name):
    require(isinstance(name, str) and name in PROFILES, "Unknown profile")
    profile = load_json(ROOT / "profiles" / (name + ".json"))
    require(set(profile) == {"mode", "packages", "animations"}, "Invalid profile keys")
    require(profile["mode"] == PROFILES[name], "Invalid profile mode")
    packages = profile["packages"]
    require(
        isinstance(packages, list) and all(map(package_id, packages))
        and len(set(packages)) == len(packages), "Invalid profile package list",
    )
    if profile["mode"] == "selective":
        require(set(packages).isdisjoint(device_spec()["protected"]), "Protected profile package")
        require(set(packages) <= OPTIONAL_APPS, "Unreviewed selectable package")
    settings = profile["animations"]
    require(isinstance(settings, dict) and all(
        key in ANIMATIONS and value == "0.5" for key, value in settings.items()
    ), "Invalid profile animations")
    if profile["mode"] == "research":
        require(not packages and not settings, "Experimental profile must have no operations")
    return profile


class Adb:
    def __init__(self, serial, timeout=15):
        require(SERIAL.fullmatch(serial), "Invalid ADB serial")
        self.serial = serial
        require(10 <= timeout <= 20, "ADB timeout must be 10�20 seconds")
        self.timeout = timeout
        self.transport = None

    def run(self, *args):
        selector = ["-s", self.serial] if self.transport is None else ["-t", self.transport]
        result = subprocess.run(
            ["adb", *selector, *args], capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=self.timeout, check=False,
        )
        if result.returncode or result.stderr.strip() or (
            args[0] == "shell" and re.match(
                r"(?i)^(?:Error:|Permission (?:denied|denial)\b|Security exception:|"
                r"Can.t find service:|Unknown command:|logcat:)",
                result.stdout.lstrip()
            )
        ):
            raise CommandError(command_reason(result.stdout + "\n" + result.stderr))
        return result.stdout

    def pin_transport(self):
        # Bind approved operations to the connection selected by the explicit serial.
        rows = [line.split() for line in self.run("devices", "-l").splitlines()]
        matches = [row for row in rows if row and row[0] == self.serial]
        require(len(matches) == 1 and matches[0][1:2] == ["device"],
                "Cannot uniquely identify the ready ADB transport")
        ids = [match[1] for field in matches[0][2:] if (match := TRANSPORT_ID.fullmatch(field))]
        require(len(ids) == 1, "ADB did not report a unique transport ID")
        self.transport = ids[0]
        require(self.run("get-serialno").strip() == self.serial, "ADB transport changed")

    def shell(self, *args):
        # ADB concatenates shell arguments remotely. Callers use fixed words or validated tokens.
        return self.run("shell", *args).strip()

    def identity(self):
        return {key: self.shell("getprop", prop) for key, prop in PROPERTIES.items()}

    def checked_identity(self):
        current = self.identity()
        expected = device_spec()
        require(all(current[key] == expected[key] for key in PROPERTIES),
                "Model, product, device, SDK or firmware mismatch")
        return current

    def device_id(self):
        serial = self.shell("getprop", "ro.serialno")
        require(SERIAL.fullmatch(serial) and serial.lower() not in {"unknown", "null"}
                and bool(serial.strip("0")), "Unique hardware serial unavailable")
        return hashlib.sha256(serial.encode()).hexdigest()

    def packages(self, flag=None):
        args = ["pm", "list", "packages", "--user", "0"]
        if flag:
            args.append(flag)
        lines = self.shell(*args).splitlines()
        require(all(line.startswith("package:") and (
            package_id(line[8:]) or line[8:] == "android"
        ) for line in lines), "Unexpected package listing")
        return sorted({line[8:] for line in lines})

    def package_state(self, package):
        require(package_id(package), "Invalid package ID")
        require(package in self.packages(), f"Package unavailable for user 0: {package}")
        dump = self.run("shell", "dumpsys", "package", package)
        state = package_details(dump, {package}).get(package, {}).get("override")
        require(state is not None, "Invalid explicit user-0 package state")
        return state

    def animation(self, key):
        require(key in ANIMATIONS, "Invalid animation setting")
        state = self.run("shell", "settings", "get", "global", key).removesuffix("\n")
        if state == "null":
            # The shell prints null for a missing key and for the literal value "null".
            rows = self.run("shell", "settings", "list", "global").splitlines()
            require(all("=" in row for row in rows) and
                    not any(row.startswith(key + "=") for row in rows),
                    "Cannot confirm animation setting is absent")
            return None
        require(ANIMATION_VALUE.fullmatch(state),
                "Cannot determine initial animation value")
        return state

    def inventory(self, identity):
        packages = self.packages()
        enabled, disabled = self.packages("-e"), self.packages("-d")
        require(packages and set(enabled).isdisjoint(disabled)
                and set(packages) == set(enabled) | set(disabled),
                "Inconsistent package inventory. Retry after package activity settles")
        return {
            "captured_at": utc(),
            "identity": identity,
            "installed": packages,
            "enabled": enabled,
            "disabled": disabled,
            "animations": {key: self.animation(key) for key in ANIMATIONS},
        }


def package_details(dump, names):
    sections = re.split(r"^(\S[^\n]*:)\n", dump, flags=re.M)
    active = [body for title, body in zip(sections[1::2], sections[2::2])
              if title == "Packages:"]
    require(len(active) == 1, "Cannot identify the active Packages section")
    blocks = PACKAGE_HEADER.split(active[0])
    results = {}
    for name, block in zip(blocks[1::2], blocks[2::2]):
        if name not in names:
            continue
        require(name not in results, "Duplicate active package")
        rows = USER_ZERO.findall(block)
        fields = rows[0].split() if len(rows) == 1 else []
        states = [field.removeprefix("enabled=") for field in fields if field.startswith("enabled=")]
        versions = re.findall(r"^    versionCode=([0-9]+)(?: |$)", block, re.M)
        results[name] = {
            "override": int(states[0]) if "installed=true" in fields and len(states) == 1
            and states[0] in {"0", "1", "2", "3", "4"} else None,
            "version_code": int(versions[0]) if len(versions) == 1 else None,
        }
    return results


def utc():
    return datetime.now(timezone.utc).isoformat()


def encoded(record):
    return (json.dumps(record, indent=2, sort_keys=True) + "\n").encode()


def durable_write(path, data):
    fd, temporary = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            if os.name == "nt":
                check_windows_acl(Path(temporary), directory=False)
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        # Publish a complete record without replacing any previous evidence.
        os.link(temporary, path)
    finally:
        os.unlink(temporary)


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_snapshot(path, baseline):
    path = new_destination(path)
    with private_directory(path, create=True):
        payload = encoded(baseline)
        durable_write(path / "baseline.json", payload)
        digest = hashlib.sha256(payload).hexdigest()
        durable_write(path / "SHA256SUMS", (digest + "  baseline.json\n").encode())
        if os.name != "nt":
            sync_dir(path)
            sync_dir(path.parent)
    return digest


def verify_snapshot(path):
    payload = (path / "baseline.json").read_bytes()
    digest = hashlib.sha256(payload).hexdigest()
    expected = (path / "SHA256SUMS").read_bytes()
    require(expected == (digest + "  baseline.json\n").encode(), "Snapshot checksum mismatch")
    return digest, json.loads(payload)


def valid_target(kind, name):
    if kind == "package":
        require(package_id(name), "Invalid package ID")
        require(name not in device_spec()["protected"], "Protected package")
        require(name in OPTIONAL_APPS, "Package is outside the write allowlist")
    else:
        require(kind == "animation" and name in ANIMATIONS, "Invalid animation setting")


def read_target(adb, kind, name):
    return adb.package_state(name) if kind == "package" else adb.animation(name)


def mutate(adb, kind, name, value):
    valid_target(kind, name)
    if kind == "package":
        require(type(value) is int and value in PACKAGE_COMMAND, "Unsupported package restore state")
        adb.shell("pm", PACKAGE_COMMAND[value], "--user", "0", name)
    elif value is None:
        adb.shell("settings", "delete", "global", name)
    else:
        require(ANIMATION_VALUE.fullmatch(value), "Invalid animation value")
        adb.shell("settings", "put", "global", name, value)
    require(read_target(adb, kind, name) == value, "ADB write could not be verified")
    if kind == "package":
        flag = "-d" if value == 3 else "-e"
        require(name in adb.packages(flag), "Effective package state could not be verified")


def change(adb, args):
    profile = load_profile(args.profile)
    require(profile["mode"] == "selective", "Profile is documentation only")
    kind, name = ("package", args.package) if args.package else ("animation", args.animation)
    valid_target(kind, name)
    choices = profile["packages"] if kind == "package" else profile["animations"]
    require(name in choices, "Target is outside the selected profile")
    identity = adb.checked_identity()
    device_id = adb.device_id() if args.apply else None
    before = read_target(adb, kind, name)
    after = 3 if kind == "package" else choices[name]
    if before == after:
        print("Already in the requested state")
        return
    if kind == "package":
        require(before in (0, 1) and name in adb.packages("-e"),
                "Package has a pre-existing disabled or unsupported state")
    print(f"{'Apply' if args.apply else 'Dry run'}: {name} {before!r} -> {after!r}")
    if not args.apply:
        return
    require(args.journal is not None, "--apply requires a new --journal directory")
    baseline = adb.inventory(identity)
    if kind == "package":
        require(name in baseline["enabled"], "Package availability or effective state changed")
    else:
        require(baseline["animations"][name] == before, "Animation state changed during capture")
    record = {
        "kind": kind, "name": name, "before": before, "after": after,
        "device": device_id, "profile": args.profile,
    }
    digest = write_snapshot(args.journal, {**baseline, "operation": record})
    verified_digest, _ = verify_snapshot(args.journal)
    require(verified_digest == digest, "Snapshot changed before apply")
    require(adb.checked_identity() == identity and adb.device_id() == record["device"]
            and read_target(adb, kind, name) == before, "Device or initial state changed")
    if kind == "package":
        require(name in adb.packages("-e"), "Effective package state changed during capture")
    durable_write(args.journal / "attempted.json", encoded({"snapshot": digest, "at": utc()}))
    sync_dir(args.journal)
    mutate(adb, kind, name, after)
    require(adb.device_id() == device_id, "Device changed during apply")
    durable_write(args.journal / "applied.json", encoded({"state": after, "at": utc()}))
    sync_dir(args.journal)
    print("Verified. Keep this private journal for rollback.")


def rollback(adb, args):
    digest, baseline = verify_snapshot(args.journal)
    attempt = load_json(args.journal / "attempted.json")
    require(attempt.get("snapshot") == digest, "Attempt does not match snapshot")
    require(not (args.journal / "restored.json").exists(), "Journal already restored")
    operation = baseline["operation"]
    kind, name = operation["kind"], operation["name"]
    valid_target(kind, name)
    before, after = operation["before"], operation["after"]
    profile = load_profile(operation["profile"])
    require(profile["mode"] == "selective", "Invalid journal profile")
    if kind == "package":
        require(name in profile["packages"] and type(before) is int
                and before in (0, 1) and type(after) is int and after == 3
                and name in baseline["enabled"],
                "Invalid journal package state")
    else:
        require(profile["animations"].get(name) == after == "0.5"
                and before == baseline["animations"][name]
                and (before is None or ANIMATION_VALUE.fullmatch(before)),
                "Invalid journal animation state")
    require(baseline["identity"] == adb.checked_identity()
            and operation["device"] == adb.device_id(), "Rollback device mismatch")
    state = read_target(adb, kind, name)
    require(state in (before, after), "Device state changed independently. Review manually")
    if kind == "package":
        flag = "-e" if state == before else "-d"
        require(name in adb.packages(flag), "Effective package state changed. Review manually")
    print(f"{'Restore' if args.apply else 'Dry run'}: {name} {state!r} -> {before!r}")
    if args.apply:
        if state != before:
            mutate(adb, kind, name, before)
        require(adb.device_id() == operation["device"], "Device changed during rollback")
        durable_write(args.journal / "restored.json", encoded({"state": before, "at": utc()}))
        sync_dir(args.journal)


def profile_verify(adb, name):
    profile = load_profile(name)
    require(profile["mode"] != "research", "Research profile has no states to verify")
    adb.checked_identity()
    disabled = set(adb.packages("-d"))
    installed = set(adb.packages())
    okay = True
    for package in profile["packages"]:
        state = "missing" if package not in installed else (
            "disabled" if package in disabled else "not disabled"
        )
        print(f"{package}: {state}")
        okay &= state == "disabled"
    for key, expected in profile["animations"].items():
        current = adb.animation(key)
        print(f"{key}: {current!r} (expected {expected})")
        okay &= current == expected
    return 0 if okay else 1


def diagnostic_summary(name, output):
    if name == "kernel-recent":
        return f"Bounded kernel capture: {len(output.splitlines())} lines. Log text omitted."
    if name in {"ipv4-route", "ipv6-route"}:
        lines = output.splitlines()
        default = any(line.split()[:1] == ["default"] for line in lines)
        return f"Route lines: {len(lines)}. Default route: {'present' if default else 'absent'}."
    if name == "network-services":
        services = {line.strip() for line in output.splitlines()}
        selected = sorted(services & {"connectivity", "dnsresolver", "netd"})
        return f"Selected services: {', '.join(selected) or 'none listed'}."
    if name == "private-dns-specifier":
        return "Not set" if output in {"", "null"} else "Configured (hostname omitted)"
    if name == "private-dns-mode" and output not in {"off", "opportunistic", "hostname", "null"}:
        return "Unrecognized mode (value omitted)"
    return sanitize_diagnostic(output)


def diagnostics(adb, commands):
    failed = False
    for name, words in commands.items():
        print(f"=== {name} ===")
        try:
            print(diagnostic_summary(name, adb.shell(*words)))
        except (ValueError, subprocess.TimeoutExpired):
            print("Unavailable (timeout, unsupported command or restricted access)")
            failed = True
    return 1 if failed else 0


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--version", action="version", version=version)
    sub = cli.add_subparsers(dest="command", required=True)
    for name in ("connectivity", "inventory", "packages", "snapshot", "performance",
                 "deep-audit", "network", "verify-profile", "change", "rollback"):
        command = sub.add_parser(name, allow_abbrev=False)
        command.add_argument("--serial", required=True)
        command.add_argument("--timeout", type=int, choices=range(10, 21), default=15)
    sub.choices["snapshot"].add_argument("directory", type=Path)
    sub.add_parser("verify-snapshot").add_argument("directory", type=Path)
    sub.add_parser("validate-profiles")
    sub.add_parser("preview").add_argument("profile", choices=PROFILES)
    sub.choices["verify-profile"].add_argument("profile", choices=PROFILES)
    change_cli = sub.choices["change"]
    change_cli.add_argument("profile", choices=PROFILES)
    selection = change_cli.add_mutually_exclusive_group(required=True)
    selection.add_argument("--package")
    selection.add_argument("--animation", choices=ANIMATIONS)
    change_cli.add_argument("--journal", type=Path)
    change_cli.add_argument("--apply", action="store_true")
    sub.choices["rollback"].add_argument("journal", type=Path)
    sub.choices["rollback"].add_argument("--apply", action="store_true")
    add_commands(sub)
    return cli


def main():
    args = parser().parse_args()
    try:
        if args.command == "preview":
            print(encoded(load_profile(args.profile)).decode(), end="")
            return 0
        if args.command == "validate-profiles":
            for name in PROFILES:
                load_profile(name)
            return 0
        if args.command == "verify-snapshot":
            verify_snapshot(args.directory)
            print("Snapshot checksum matches")
            return 0
        if args.command == "compare-baseline":
            return comparison_command(args, sys.modules[__name__])
        if args.command in {"change", "rollback"} and args.apply:
            require(sys.platform.startswith("linux"), "Applied changes and rollback require Linux")
        adb = Adb(args.serial, args.timeout)
        require(adb.run("get-state").strip() == "device", "ADB transport is not ready")
        if args.command == "full-audit":
            return audit_command(adb, args, sys.modules[__name__])
        if args.command == "connectivity":
            print("ADB transport ready")
        elif args.command == "inventory":
            identity = {key: sanitize_diagnostic(value) for key, value in adb.identity().items()}
            print(encoded(identity).decode(), end="")
            return diagnostics(adb, DETAILS)
        elif args.command in {"packages", "snapshot"}:
            baseline = adb.inventory(adb.identity())
            if args.command == "snapshot":
                write_snapshot(args.directory, baseline)
            else:
                print(encoded(baseline).decode(), end="")
        elif args.command == "verify-profile":
            return profile_verify(adb, args.profile)
        elif args.command in {"change", "rollback"}:
            operation = change if args.command == "change" else rollback
            if args.apply:
                # One local Unix account serializes writes across its toolkit processes.
                import fcntl

                lock_dir = Path.home() / ".local/state/xiaomi-tv-optimization"
                lock_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
                with (lock_dir / "write.lock").open("ab") as lock:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    adb.pin_transport()
                    if args.command == "rollback":
                        with private_directory(args.journal) as journal:
                            args.journal = journal
                            operation(adb, args)
                    else:
                        operation(adb, args)
            else:
                operation(adb, args)
        else:
            return diagnostics(adb, {
                "performance": PERFORMANCE, "deep-audit": DEEP, "network": NETWORK,
            }[args.command])
    except KeyboardInterrupt:
        print("Interrupted. If a write was attempted, inspect its private journal.", file=sys.stderr)
        return 130
    except (ValueError, OSError, KeyError, TypeError, AttributeError, subprocess.TimeoutExpired) as error:
        if isinstance(error, subprocess.TimeoutExpired):
            message = "ADB command timed out. If a write was attempted, inspect its journal."
        elif isinstance(error, OSError):
            message = f"Local or ADB execution error ({error.strerror or type(error).__name__})"
        else:
            message = str(error)
        print(f"Error: {message}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
