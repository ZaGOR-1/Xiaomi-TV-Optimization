"""Structured audit results, report publication and offline comparison."""

import ipaddress
import json
import math
import os
import re
import subprocess
from collections import Counter
from datetime import datetime
from html import escape
from pathlib import Path
from uuid import uuid4

from private_output import new_destination, private_directory, private_home

version = "0.3.0"
SCHEMA = 1
STATUSES = ("PASS", "WARN", "FAIL", "UNKNOWN", "UNAVAILABLE", "NOT TESTED")
TERMINAL_ESCAPE = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\))")
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")
SENSITIVE = re.compile(
    r"(?i)(?:\baccount\s*\{|\b(?:account(?:name|id|email)?|email|user(?:name|_id)|"
    r"serial(?:no|number)?|[b]?ssid|token|password|passwd|psk|authorization|cookie|"
    r"hostname|host|credential|api[_-]?key|proxy-authorization|set-cookie|identityfile)"
    r"\b\s*[:=]|\bbearer\s+\S+|\b(?:ssh|sftp)://|"
    r"(?:[A-Z]:[\\/](?:Users|Documents and Settings)[\\/]|"
    r"/(?:home|Users|root|data/user)/|\\\\[A-Z0-9_-]+\\))"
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

    value = re.sub(r"(?is)-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?"
                   r"(?:-----END [A-Z0-9 ]*PRIVATE KEY-----|\Z)", "[redacted private key]", value)
    value = CONTROL.sub("", TERMINAL_ESCAPE.sub("", value))
    return "\n".join("[redacted diagnostic line]" if SENSITIVE.search(line)
                     else ADDRESS.sub(redact, EMAIL.sub("[redacted account]", line))
                     for line in value.splitlines())


class CommandError(ValueError):
    """A failed diagnostic with a fixed, shareable reason."""


def command_reason(output):
    output = output.lower()
    for markers, reason in (
        (("permission denied", "permission denial", "operation not permitted", "securityexception", "security exception"),
         "permission denied"),
        (("not found", "unknown command", "unknown option", "can't find service", "no such file",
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


def raw_data(report, name):
    return fields(report["checks"].get(name)).get("data")


def data(report, name):
    row = report["checks"].get(name, {})
    return row.get("data") if row.get("status") in {"PASS", "WARN", "FAIL"} else None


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


def policy_spec():
    root = Path(__file__).resolve().parents[1]
    return json.loads((root / "devices/mitv-moor2/device.json").read_text(encoding="utf-8"))


def evaluate_protected(items, complete, protected):
    disabled = {name for name in protected & items.keys() if items[name]["effective"] == "disabled"}
    exceptions = disabled & {"com.duokan.factorytest"}
    missing = protected - items.keys() if complete else set()
    unexpected = disabled - exceptions
    evidence = {"missing": sorted(missing), "unexpected_disabled": sorted(unexpected),
                "historical_exceptions": sorted(exceptions)}
    status = ("FAIL" if missing or unexpected else "UNKNOWN" if not complete else
              "WARN" if exceptions else "PASS")
    return result(status, "repository protected-package policy", evidence,
                  None if complete else "complete inventory evidence unavailable")


def imported_policy(report):
    spec = policy_spec()
    identity = fields(data(report, "identity"))
    applicable = all(identity.get(key) == spec[key] for key in ("model", "product", "device", "firmware", "sdk"))
    inventory = fields(raw_data(report, "packages"))
    items, complete = package_inventory(inventory)
    protected = set(spec["protected"])
    decision = (evaluate_protected(items, complete, protected) if applicable else
                result("UNKNOWN", "repository protected-package policy",
                       {"missing": [], "unexpected_disabled": [], "historical_exceptions": []},
                       "firmware-specific policy unverified"))
    row = fields(report["checks"].get("protected_packages"))
    expected = decision["data"]
    if row.get("data") is not None and not isinstance(row["data"], dict):
        return result("FAIL", decision["source"], expected, "malformed protected-package claims")
    claims = fields(row.get("data"))
    for key in expected:
        if key not in claims:
            continue
        supplied = claims[key]
        if not isinstance(supplied, list) or any(not isinstance(name, str) for name in supplied):
            return result("FAIL", decision["source"], expected, "malformed protected-package claims")
        known = set(supplied)
        if (len(known) != len(supplied) or not known <= protected
                or (applicable and complete and known != set(expected[key]))
                or (key != "historical_exceptions" and bool(known))):
            return result("FAIL", decision["source"], expected,
                          "claimed protected-package findings are inconsistent or adverse")
        if key == "historical_exceptions" and (
            not known <= {"com.duokan.factorytest"}
            or any(items[name]["effective"] == "enabled" for name in known & items.keys())
            or (complete and not known <= items.keys())
        ):
            return result("FAIL", decision["source"], expected, "protected exception contradicts inventory evidence")
    if row.get("status") == "FAIL" and decision["status"] != "FAIL":
        return result("FAIL", decision["source"], expected, "declared failure conflicts with inventory evidence")
    if row.get("status") == "PASS" and decision["status"] == "WARN":
        return result("FAIL", decision["source"], expected, "declared PASS conflicts with protected-package exception")
    return decision


CONFIGURATION = ("firmware", "sdk", "security_patch", "home", *ANIMATION_KEYS)
PSS_PACKAGES = ("com.google.android.apps.tv.launcherx", "com.google.android.gms")


def measurement_context(report):
    cpu = fields(data(report, "cpu"))
    samples = cpu.get("samples")
    context = {"sample_count": len(samples) if isinstance(samples, list) and samples else None,
               "sample_interval_seconds": metric(cpu, "sample_interval_seconds"),
               "uptime_seconds": numeric(data(report, "uptime"))}
    for key in ("home_foreground", "home_foreground_after", "media_sessions", "media_sessions_after"):
        value = data(report, key)
        context[key] = (value if type(value) is bool else None) if key.startswith("home_") else (
            value if type(value) is int and 0 <= value < 2**31 else None)
    return context


def compare_measurement_context(before, after):
    old, new = measurement_context(before), measurement_context(after)
    missing = [key for key in old if old[key] is None or new[key] is None]
    different = [key for key in old if key not in missing and old[key] != new[key]]
    workload_changed = [
        label for label, capture in (("before", old), ("after", new))
        if any(capture[key] is not None and capture[key + "_after"] is not None
               and capture[key] != capture[key + "_after"] for key in ("home_foreground", "media_sessions"))
    ]
    limited = bool(different or workload_changed)
    status = "WARN" if limited else "UNKNOWN" if missing else "PASS"
    reason = ("Sampling or recorded workload conditions differ" if limited else
              "Some sampling or workload context is unavailable" if missing else
              "Recorded conditions match; benchmark equivalence was not established")
    return result(status, "recorded sampling context", {
        "assessment": "limited" if limited or missing else "observational",
        "before": old, "after": new, "different_fields": different,
        "missing_fields": missing, "workload_changed_within": workload_changed,
    }, reason)


def animation_scale(values, key):
    if key in values and values[key] is None:
        return "unset"
    return string_match(values.get(key), r"(?:[0-9]{1,4}(?:\.[0-9]{1,8})?|\.[0-9]{1,8})")


def package_fields(row):
    state = row.get("effective")
    override = row.get("override")
    version_code = row.get("version_code")
    return {
        "effective": state if state in ("enabled", "disabled") else None,
        "override": override if type(override) is int and 0 <= override <= 4 else None,
        "version_code": version_code if type(version_code) is int and 0 <= version_code < 2**63 else None,
    }


def package_inventory(row):
    complete = "items" in row
    values = fields(row.get("items" if complete else "known_items"))
    safe = {key: package_fields(value) for key, value in values.items()
            if len(key) <= 255 and PACKAGE_ID.fullmatch(key) and isinstance(value, dict)}
    counts = fields(row.get("counts"))
    enabled = sum(entry["effective"] == "enabled" for entry in safe.values())
    disabled = sum(entry["effective"] == "disabled" for entry in safe.values())
    consistent = (type(counts.get("installed")) is int and counts["installed"] == len(values)
                  and counts.get("enabled") == enabled and counts.get("disabled") == disabled
                  and all(type(counts.get(key)) is int for key in ("enabled", "disabled")))
    return safe, complete and bool(values) and consistent and enabled + disabled == len(safe) == len(values)


def compare_packages(old, new, differences, changed):
    old_items, old_full = package_inventory(old)
    new_items, new_full = package_inventory(new)
    complete = old_full and new_full
    # IDs remain useful for matching in memory. Only repository-published IDs
    # or report-local ordinal labels can reach check keys and rendered values.
    public = set(policy_spec()["protected"])
    root = Path(__file__).resolve().parents[1]
    public.update(json.loads((root / "profiles/owner-baseline.json").read_text(encoding="utf-8"))["packages"])
    labels = {name: f"package-{index}" for index, name in enumerate(
        sorted((old_items.keys() | new_items.keys()) - public), 1)}

    def label(name):
        return labels.get(name, name)

    added = sorted(new_items.keys() - old_items.keys()) if complete else None
    removed = sorted(old_items.keys() - new_items.keys()) if complete else None
    if added:
        differences["new_packages"] = result("PASS", "two inventories", [label(name) for name in added])
    if removed:
        differences["missing_packages"] = result("WARN", "two inventories", [label(name) for name in removed])
    if not complete:
        differences["package_ids"] = result("UNKNOWN", "two reports", reason="complete inventory IDs unavailable")
    unchanged, modified, not_compared = 0, 0, 0
    field_counts = {key: dict.fromkeys(("unchanged", "changed", "not_compared"), 0)
                    for key in ("effective", "override", "version_code")}
    common = old_items.keys() & new_items.keys()
    for name in sorted(common):
        previous, current = old_items[name], new_items[name]

        def state(key):
            if previous[key] is None or current[key] is None:
                return "not_compared"
            return "unchanged" if previous[key] == current[key] else "changed"

        states = {key: state(key) for key in field_counts}
        outcomes = states.values()
        if "changed" in outcomes:
            modified += 1
        elif "not_compared" in outcomes:
            not_compared += 1
        else:
            unchanged += 1
        for key, outcome in states.items():
            field_counts[key][outcome] += 1
            routine = (key == "version_code" and outcome == "changed" and current[key] > previous[key]
                       and states["effective"] == states["override"] == "unchanged")
            changed(f"{label(name)}/{key}", previous[key], current[key], "PASS" if routine else "WARN")
    reason = None if complete and not any(row["not_compared"] for row in field_counts.values()) else (
        "Counts of shared packages describe available fields; some inventory or package details are incomplete")
    differences["package_comparison"] = result("UNKNOWN" if reason else "PASS", "two inventories", {
        "complete_inventory": complete, "added": len(added) if added is not None else None,
        "removed": len(removed) if removed is not None else None, "shared": len(common),
        "unchanged": unchanged, "modified": modified, "not_compared": not_compared,
        "fields": field_counts,
    }, reason)


def compare(before, after, *, live_policy=None):
    # A fresh collector supplies its policy via this call argument, never from file metadata.
    differences = {"protected_packages": live_policy if live_policy is not None else imported_policy(after)}
    baseline_policy = imported_policy(before)
    if baseline_policy["status"] == "FAIL":
        differences["baseline_protected_packages"] = baseline_policy

    def changed(name, old, new, severity="WARN", *, include_unchanged=False, observation=False):
        if old is None or new is None:
            row = result("UNKNOWN", "two reports", reason="field unavailable or incomparable")
            row["outcome"] = "not_compared"
        elif old != new or include_unchanged:
            equal = old == new
            row = result("PASS" if equal else severity, "two reports", {"before": old, "after": new})
            row["outcome"] = "unchanged" if equal else "changed"
        else:
            return
        if observation:
            row["assessment"] = "observational"
            if row["data"] is not None:
                delta = new - old
                row["data"]["delta"] = round(delta, 6) if isinstance(delta, float) else delta
                row["reason"] = "Numeric difference only; device health was not assessed"
        differences[name] = row

    old_id, new_id = fields(data(before, "identity")), fields(data(after, "identity"))
    if any(old_id.get(key) != expected or new_id.get(key) != expected for key, expected in SCOPE.items()):
        differences["device_comparability"] = result("FAIL", "two reports",
                                                      reason="device family differs or is unknown")
        return differences
    firmware = policy_spec()["firmware"]
    old_fw, new_fw = (string_match(row.get("firmware"), FIRMWARE) for row in (old_id, new_id))

    def firmware_label(value):
        return value if value in (None, firmware) else "other build"

    changed("firmware", firmware_label(old_fw), firmware_label(new_fw), include_unchanged=True)
    if old_fw != new_fw and firmware_label(old_fw) == firmware_label(new_fw) == "other build":
        differences["firmware"].update(status="WARN", outcome="changed", reason="Firmware build changed")
    changed("sdk", string_match(old_id.get("sdk"), r"[0-9]{1,3}"),
            string_match(new_id.get("sdk"), r"[0-9]{1,3}"), include_unchanged=True)
    old_os, new_os = fields(data(before, "android")), fields(data(after, "android"))
    changed("security_patch", string_match(old_os.get("security_patch"), r"\d{4}-\d{2}-\d{2}"),
            string_match(new_os.get("security_patch"), r"\d{4}-\d{2}-\d{2}"), include_unchanged=True)

    def home(value):
        return ("stock" if value == STOCK_HOME else "other component") if isinstance(value, str) and value else None

    old_home, new_home = data(before, "home"), data(after, "home")
    changed("home", home(old_home), home(new_home), include_unchanged=True)
    if old_home != new_home and home(old_home) == home(new_home) == "other component":
        differences["home"].update(status="WARN", outcome="changed", reason="HOME component changed")
    old, new = fields(data(before, "animations")), fields(data(after, "animations"))
    for key in ANIMATION_KEYS:
        changed(key, animation_scale(old, key), animation_scale(new, key), include_unchanged=True)
    old, new = fields(raw_data(before, "packages")), fields(raw_data(after, "packages"))
    for key in ("installed", "enabled", "disabled"):
        changed(f"package_count_{key}", metric(old, f"counts.{key}"), metric(new, f"counts.{key}"),
                "PASS", include_unchanged=True)
    compare_packages(old, new, differences, changed)
    differences["performance_comparability"] = compare_measurement_context(before, after)
    for check, paths in METRICS.items():
        for path in paths:
            changed(f"{check}/{path}", metric(data(before, check), path), metric(data(after, check), path),
                    "PASS", include_unchanged=True, observation=True)
    for package in PSS_PACKAGES:
        def pss_value(source):
            row = fields(fields(data(source, "pss")).get(package))
            values = row.get("data")
            if isinstance(values, list) and values and all(numeric(value) is not None for value in values):
                return numeric(sum(values))
            return None

        changed(f"pss/{package}", pss_value(before), pss_value(after), "PASS", include_unchanged=True, observation=True)
    return differences


def read_input_json(path, limit):
    def unique_keys(pairs):
        value = dict(pairs)
        if len(value) != len(pairs):
            raise ValueError("Duplicate JSON keys")
        return value

    def reject_constant(_value):
        raise ValueError("Non-finite JSON number")

    with path.open("rb") as handle:
        payload = handle.read(limit + 1)
    if len(payload) > limit:
        raise ValueError("JSON input exceeds the size limit")
    try:
        return json.loads(payload.decode("utf-8"), object_pairs_hook=unique_keys, parse_constant=reject_constant)
    except (RecursionError, UnicodeError, ValueError):
        raise ValueError("Invalid, ambiguous or excessively nested JSON input") from None


def validate_inventory(row):
    if not isinstance(row, dict) or ("items" in row and "known_items" in row):
        raise ValueError("Invalid package inventory structure")
    counts = row.get("counts")
    keys = ("installed", "enabled", "disabled")
    if not isinstance(counts, dict) or any(type(counts.get(key)) is not int or
                                           not 0 <= counts[key] <= 100_000 for key in keys):
        raise ValueError("Invalid package counts")
    if counts["installed"] < 1 or counts["installed"] != counts["enabled"] + counts["disabled"]:
        raise ValueError("Inconsistent package counts")
    origins = ("system", "third_party")
    if any(key in counts for key in origins) and (
        any(type(counts.get(key)) is not int or not 0 <= counts[key] <= counts["installed"] for key in origins)
        or sum(counts[key] for key in origins) != counts["installed"]
    ):
        raise ValueError("Inconsistent package origin counts")
    key = "items" if "items" in row else "known_items"
    values = row.get(key, {})
    if not isinstance(values, dict) or len(values) > counts["installed"]:
        raise ValueError("Invalid package inventory entries")
    for name, entry in values.items():
        if not 1 <= len(name) <= 255 or not PACKAGE_ID.fullmatch(name) or not isinstance(entry, dict):
            raise ValueError("Malformed package inventory entry")
        typed = package_fields(entry)
        if (typed["effective"] is None or any(typed[key] != entry.get(key) or
                                             type(typed[key]) is not type(entry.get(key)) for key in typed)
                or typed["override"] in (2, 3, 4) and typed["effective"] != "disabled"
                or typed["override"] == 1 and typed["effective"] != "enabled"):
            raise ValueError("Invalid package state or version")
    if "items" in row and not package_inventory(row)[1]:
        raise ValueError("Complete package inventory does not match its counts")
    if any(sum(entry["effective"] == state for entry in values.values()) > counts[state]
           for state in ("enabled", "disabled")):
        raise ValueError("Known package states exceed inventory counts")


def read_report(path):
    report = read_input_json(path, 16 * 1024 * 1024)
    if (not isinstance(report, dict) or type(report.get("schema_version")) is not int
            or report["schema_version"] != SCHEMA or report.get("kind") != "tv-audit"
            or not isinstance(report.get("checks"), dict) or not isinstance(report.get("captured_at"), str)
            or any(not isinstance(row, dict) or row.get("status") not in STATUSES
                   for row in report["checks"].values())):
        raise ValueError("Unsupported or malformed audit report")
    package_row = raw_data(report, "packages")
    if package_row is not None:
        if report["checks"]["packages"]["status"] not in ("PASS", "WARN"):
            raise ValueError("Package inventory contradicts its availability status")
        validate_inventory(package_row)
    identity = raw_data(report, "identity")
    if not isinstance(identity, dict) or any(not isinstance(identity.get(key), str) for key in (
        "model", "device", "product", "firmware", "sdk",
    )) or not string_match(identity["firmware"], FIRMWARE) or not string_match(identity["sdk"], r"[0-9]{1,3}"):
        raise ValueError("Invalid report identity")
    stamp = report["captured_at"]
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2}))?", stamp):
        raise ValueError("Invalid report timestamp")
    datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    # Return only the evidence used by comparison. Imported metadata, reasons,
    # summaries and already-rendered differences are never presentation inputs.
    allowed = {"identity", "android", "packages", "protected_packages", "home", "animations", "uptime",
               "home_foreground", "home_foreground_after", "media_sessions", "media_sessions_after",
               "pss", *METRICS}
    return {"captured_at": stamp, "checks": {
        key: {"status": row["status"], "data": row.get("data")}
        for key, row in report["checks"].items() if key in allowed
    }}


METRIC_LABELS = {
    "cpu/busy_pct.median": ("CPU busy median", "%"),
    "cpu/busy_pct.mean": ("CPU busy mean", "%"),
    "cpu/busy_pct.min": ("CPU busy minimum", "%"),
    "cpu/busy_pct.max": ("CPU busy maximum", "%"),
    "cpu/iowait_pct.median": ("CPU I/O wait median", "%"),
    "cpu/sample_interval_seconds": ("CPU sample interval", "s"),
    "memory/total_kib": ("RAM total", "KiB"),
    "memory/available_kib": ("Available RAM", "KiB"),
    "memory/swap_total_kib": ("Swap total", "KiB"),
    "memory/swap_used_kib": ("Swap used", "KiB"),
    "zram/capacity_bytes": ("ZRAM capacity", "bytes"),
    "zram/logical_bytes": ("ZRAM logical data", "bytes"),
    "zram/compressed_bytes": ("ZRAM compressed data", "bytes"),
    "zram/physical_bytes": ("ZRAM physical memory", "bytes"),
    "thermal/cpu_max_c": ("Maximum CPU temperature", "deg C"),
    "thermal/status": ("Android thermal status", "level"),
    "storage/total_kib": ("Data partition size", "KiB"),
    "storage/used_kib": ("Data partition used", "KiB"),
    "storage/available_kib": ("Data partition available", "KiB"),
    "load/one_minute": ("One-minute load average", "load"),
    "load/five_minutes": ("Five-minute load average", "load"),
    "load/fifteen_minutes": ("Fifteen-minute load average", "load"),
    **{f"pss/{key}": (f"PSS ({key})", "KiB") for key in PSS_PACKAGES},
}


def cell(value):
    if value is None:
        return "-"
    if isinstance(value, (dict, list, bool)):
        value = json.dumps(value, ensure_ascii=False, sort_keys=True)
    value = escape(str(value)).replace(chr(92), chr(92) * 2).replace("|", chr(92) + "|")
    value = CONTROL.sub("", value).replace("\n", " ")
    return re.sub(r"([\[\]\x60*])", lambda match: chr(92) + match[0], value)


def table(lines, title, headings, rows):
    rows = list(rows)
    if rows:
        lines.extend(("", f"## {title}", "", "| " + " | ".join(headings) + " |",
                      "| " + " | ".join("---" for _ in headings) + " |"))
        lines.extend("| " + " | ".join(map(cell, row)) + " |" for row in rows)


def markdown_comparison(lines, checks):
    table(lines, "Configuration consistency", ("Field", "Outcome", "Before", "After"), (
        (key, row.get("outcome"), fields(row["data"]).get("before"), fields(row["data"]).get("after"))
        for key in CONFIGURATION if (row := checks.get(key))
    ))
    if row := checks.get("package_comparison"):
        values = row["data"]
        table(lines, "Package inventory", ("Added", "Removed", "Shared", "Unchanged", "Modified", "Not compared"),
              [tuple(values[key] for key in ("added", "removed", "shared", "unchanged", "modified", "not_compared"))])
        table(lines, "Package changes by field", ("Field", "Unchanged", "Changed", "Not compared"), (
            (key, counts["unchanged"], counts["changed"], counts["not_compared"])
            for key, counts in values["fields"].items()
        ))
        if row["reason"]:
            lines.extend(("", cell(row["reason"])))
    table(lines, "Package changes", ("Field", "Before", "After"), (
        (key, row["data"].get("before"), row["data"].get("after"))
        for key, row in checks.items() if key.endswith(("/effective", "/override", "/version_code"))
        and isinstance(row["data"], dict) and row.get("assessment") != "observational"
    ))
    for key, label in (("new_packages", "Added package IDs"), ("missing_packages", "Removed package IDs")):
        if key in checks:
            lines.extend(("", f"**{label}**", *[f"- {cell(name)}" for name in checks[key]["data"]]))
    if row := checks.get("performance_comparability"):
        context = row["data"]
        lines.extend(("", f"**Performance comparability - {cell(context['assessment'])}**", "", cell(row["reason"])))
        table(lines, "Sampling and workload context", ("Field", "Before", "After"), (
            (key.replace("_", " "), previous, context["after"][key])
            for key, previous in context["before"].items()
        ))
    table(lines, "Performance differences", ("Observation", "Unit", "Before", "After", "Delta"), (
        (*METRIC_LABELS[key], row["data"]["before"], row["data"]["after"],
         f"{row['data']['delta']:+g}" + (" pp" if METRIC_LABELS[key][1] == "%" else ""))
        for key, row in checks.items() if (key in METRIC_LABELS and isinstance(row["data"], dict)
                                           and row.get("assessment") == "observational")
    ))
    grouped = Counter()
    for key, row in checks.items():
        if row.get("outcome") == "not_compared":
            group = ("Performance metrics" if row.get("assessment") == "observational" else
                     f"Package {key.rsplit('/', 1)[1]}" if "/" in key else "Configuration and counts")
            grouped[group] += 1
    table(lines, "Fields not compared", ("Group", "Unavailable or incomparable fields"), sorted(grouped.items()))
    table(lines, "Policy and comparison limits", ("Check", "Status", "Evidence"), (
        (key, row["status"], row["data"] or row["reason"])
        for key, row in checks.items() if key in {"protected_packages", "baseline_protected_packages", "device_comparability", "package_ids"}
    ))


def markdown_observations(lines, report):
    checks = report["checks"]
    observations = []
    for key, (label, unit) in METRIC_LABELS.items():
        check, path = key.split("/", 1)
        if check == "pss":
            continue
        value = metric(data(report, check), path)
        if value is not None:
            observations.append((label, value, unit))
    for key, label in (("processes", "D-state processes"), ("threads", "D-state threads")):
        if (value := metric(data(report, key), "d_state")) is not None:
            observations.append((label, value, "tasks"))
    for key, label in (("jobs", "Registered jobs"), ("alarm_batches", "Pending alarm batches")):
        if (value := numeric(data(report, key))) is not None:
            observations.append((label, value, "count"))
    for key in PSS_PACKAGES:
        values = fields(fields(data(report, "pss")).get(key)).get("data")
        if values:
            observations.append((f"PSS ({key})", values, "KiB per reported process"))
    table(lines, "Performance observations", ("Measurement", "Value", "Unit"), observations)
    context = report.get("measurement_context", {})
    table(lines, "Sampling and workload context", ("Field", "Value"),
          ((key.replace("_", " "), value) for key, value in context.items()))
    counts = fields(data(report, "packages")).get("counts", {})
    table(lines, "Package inventory", ("Category", "Count"), counts.items())
    health = {"identity", "bootloader", "verified_boot", "selinux", "shell_identity", "home",
              "animations", "protected_packages", "owner_profile", "webview", "android_tv_services"}
    table(lines, "Health and configuration checks", ("Check", "Status", "Evidence"), (
        (key, row["status"], row["data"] if row["data"] is not None else row["reason"])
        for key, row in checks.items() if key in health
    ))
    table(lines, "Additional observations", ("Check", "Status", "Evidence"), (
        (key, row["status"], row["data"] if row["data"] is not None else row["reason"])
        for key, row in checks.items() if key not in health and not key.startswith(("dns_", "ipv"))
        and key not in {"packages", "pss", "uptime", "processes", "threads", "jobs", "alarm_batches", "media_sessions",
                        "media_sessions_after", "home_foreground", "home_foreground_after",
                        *{name.split("/", 1)[0] for name in METRIC_LABELS}}
        and row["status"] in {"PASS", "WARN", "FAIL"}
    ))
    table(lines, "Host-originated DNS controls", ("Control", "Record", "Transport", "Local response",
                                                "Upstream response", "Filtering attribution", "Reason"), (
        (row["data"].get("control"), row["data"].get("record"), row["data"].get("transport"),
         row["data"]["local"], row["data"]["upstream"], row["data"].get("filtering_attribution"), row["reason"])
        for key, row in checks.items() if key.startswith("dns_") and isinstance(row["data"], dict)
    ))
    table(lines, "Android connectivity and routes", ("Check", "Source", "Status", "Evidence"), (
        (key, row["source"], row["status"], row["data"] if row["data"] is not None else row["reason"])
        for key, row in checks.items() if key.startswith("ipv")
    ))
    table(lines, "Unavailable, unknown or omitted diagnostics", ("Check", "Status", "Reason"), (
        (key, row["status"], row["reason"])
        for key, row in checks.items() if row["status"] in {"UNAVAILABLE", "UNKNOWN", "NOT TESTED"}
        and not key.startswith(("dns_", "ipv"))
    ))
    table(lines, "Manual functional acceptance", ("Function", "Owner status"), fields(
        report.get("functional_acceptance")).items())


def markdown(report):
    lines = ["# Xiaomi TV audit", "", f"Toolkit {cell(report['toolkit_version'])}",
             f"Captured {cell(report['captured_at'])}"]
    comparing = report.get("kind") == "baseline-comparison"
    table(lines, "Status summary", ("Status", "Count"), report["summary"].items())
    if comparing:
        lines.extend(("", "Statuses describe comparison results. Performance deltas are observations."))
        markdown_comparison(lines, report["checks"])
    else:
        markdown_observations(lines, report)
        if "differences" in report:
            lines.extend(("", "# Baseline comparison"))
            table(lines, "Baseline comparison status summary", ("Status", "Count"),
                  report.get("comparison_summary", {}).items())
            markdown_comparison(lines, report["differences"])
    table(lines, "Evidence provenance", ("Field", "Value"), fields(report.get("provenance")).items())
    for key, title in (("limitations", "Limitations"), ("recommended_actions", "Recommended actions")):
        if report.get(key):
            lines.extend(("", f"## {title}", "", *(f"- {cell(line)}" for line in report[key])))
    return "\n".join(lines) + "\n"


def status_counts(checks):
    return dict.fromkeys(STATUSES, 0) | dict(Counter(row["status"] for row in checks.values()))


def publish(report, args, toolkit):
    report["summary"] = status_counts(report["checks"])
    if "differences" in report:
        report["comparison_summary"] = status_counts(report["differences"])
    output = markdown(report) if args.format == "markdown" else toolkit.encoded(report).decode()
    if args.stdout:
        print(output, end="")
        return
    ext = "md" if args.format == "markdown" else "json"
    if args.output:
        path = new_destination(args.output)
        folder = path.parent
        create = False
    else:
        folder = private_home() / ".xiaomi-tv-audits"
        create = not folder.exists()
        path = folder / f"{report['kind']}-{uuid4().hex}.{ext}"
    try:
        with private_directory(folder, create=create) as parent:
            path = new_destination(parent / path.name)
            toolkit.durable_write(path, output.encode("utf-8"))
    except OSError as error:
        if os.name == "nt" and getattr(error, "winerror", None) in (1, 50):
            raise ValueError("Report destination must support hard links, such as local NTFS") from None
        raise
    location = str(path) if args.show_saved_path else path.name
    print("Saved " + (location if location.isprintable() else ascii(location)))
    if not args.output and not args.show_saved_path:
        private_dir = r"$env:LOCALAPPDATA\.xiaomi-tv-audits" if os.name == "nt" else "~/.xiaomi-tv-audits"
        print(f"Default report directory: {private_dir}. Use --show-saved-path for the absolute path.")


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
        command.add_argument("--show-saved-path", action="store_true",
                             help="Print the absolute saved path locally; incompatible with --stdout")


def check_report_options(args):
    if args.stdout and args.show_saved_path:
        raise ValueError("--show-saved-path requires a saved report; omit --stdout")


def comparison_command(args, toolkit):
    check_report_options(args)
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

    check_report_options(args)
    if not 0.25 <= args.interval <= 15:
        raise ValueError("Sample interval must be 0.25–15 seconds")
    before = read_report(args.baseline) if args.baseline else None
    report = collect(adb, args, toolkit)
    if before:
        report["differences"] = compare(before, report, live_policy=report["checks"]["protected_packages"])
        report["provenance"]["baseline_timestamp"] = before["captured_at"]
    publish(report, args, toolkit)
    return int(any(row["status"] == "FAIL" for section in ("checks", "differences")
                   for row in report.get(section, {}).values())
               or "FAIL" in report["functional_acceptance"].values())
