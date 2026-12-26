"""Collect typed diagnostics from one pinned Android transport."""

import re

import audit_performance
from audit_report import FIRMWARE, SCHEMA, evaluate_protected, measurement_context, probe, read_input_json, result, version


def one(pattern, text, flags=0):
    values = re.findall(pattern, text, flags)
    return values[0] if len(values) == 1 else None


def properties(shell, definitions):
    values = {}
    for key, (words, pattern) in definitions.items():
        values[key] = probe(" ".join(words), lambda: one(pattern, shell(*words)))
    return values


def inventory(adb, toolkit, spec, verified_policy):
    installed, enabled, disabled = (set(adb.packages(flag)) for flag in (None, "-e", "-d"))
    toolkit.require(installed and installed == enabled | disabled and not enabled & disabled,
                    "Inconsistent inventory")
    items = {name: {"effective": "enabled" if name in enabled else "disabled",
                    "override": None, "version_code": None} for name in sorted(installed)}
    detail = probe("dumpsys package packages", lambda: toolkit.package_details(
        adb.shell("dumpsys", "package", "packages"), installed))
    for name, entry in (detail["data"] or {}).items():
        if ((entry["override"] in (2, 3, 4) and name in enabled)
                or (entry["override"] == 1 and name in disabled)):
            entry["override"] = None
        items[name].update(entry)
    system = probe("pm list packages -s", lambda: set(adb.packages("-s")))
    third_party = probe("pm list packages -3", lambda: set(adb.packages("-3")))
    counts = {"installed": len(installed), "enabled": len(enabled), "disabled": len(disabled)}
    checks = {}
    if (system["data"] is not None and third_party["data"] is not None
            and installed == system["data"] | third_party["data"] and not system["data"] & third_party["data"]):
        counts.update(system=len(system["data"]), third_party=len(third_party["data"]))
        checks["package_origins"] = result("PASS", "pm list packages -s/-3",
                                           {key: counts[key] for key in ("system", "third_party")})
    elif system["status"] != "PASS" or third_party["status"] != "PASS":
        checks["package_origins"] = next(check for check in (system, third_party) if check["status"] != "PASS")
    else:
        checks["package_origins"] = result("UNKNOWN", "pm list packages -s/-3",
                                          reason="system and third-party lists do not partition the inventory")
    checks["packages"] = result("PASS", "pm list packages (user 0)", {"counts": counts, "items": items})
    partial = any(None in (row["override"], row["version_code"]) for row in items.values())
    checks["package_details"] = result(
        detail["status"] if detail["status"] != "PASS" else "WARN" if partial else "PASS",
        detail["source"], {"overrides_known": sum(row["override"] is not None for row in items.values()),
                           "versions_known": sum(row["version_code"] is not None for row in items.values())},
        detail["reason"] or ("some states or versions unavailable" if partial else None),
    )
    checks["protected_packages"] = evaluate_protected(items, True, set(spec["protected"]))
    if not verified_policy:
        checks["protected_packages"]["status"] = "UNKNOWN"
        checks["protected_packages"]["reason"] = "policy is unverified on this firmware or SDK"
    return checks


def profile_check(checks, profile):
    packages = checks["packages"]["data"]
    animations = checks["animations"]["data"]
    if packages is None or animations is None:
        return result("UNKNOWN", "owner baseline", reason="package inventory or settings unavailable")
    items = packages["items"]
    expected = set(profile["packages"])
    disabled = {name for name, state in items.items() if state["effective"] == "disabled"}
    changes = {
        "expected_not_disabled": sorted(expected - disabled),
        "extra_disabled": sorted(disabled - expected),
        "animation_drift": sorted(key for key, value in profile["animations"].items()
                                  if animations[key] != value),
        "different_overrides": sorted(name for name in expected & disabled
                                      if items[name]["override"] is not None and items[name]["override"] != 3),
    }
    unknown = sorted(name for name in expected & disabled if items[name]["override"] is None)
    status = "WARN" if any(changes.values()) else "UNKNOWN" if unknown else "PASS"
    return result(status, "owner baseline", {**changes, "unknown_overrides": unknown})


def bool_setting(value):
    return {"0": False, "1": True}.get(value)


def services(text):
    if not text.startswith("Currently running services:"):
        return None
    names = {line.strip() for line in text.splitlines()[1:]}
    return {name: name in names for name in ("activity", "package", "tv_input", "hdmi_control",
                                              "media_session", "bluetooth_manager", "webviewupdate")}


def logs(text, buffer=None):
    rows = text.splitlines()
    if not rows or not all(re.match(r"^(?:--------- (?:beginning of|switch to) [a-z]+$|"
                                    r"\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d+\s)", line)
                           for line in rows):
        raise ValueError("Unrecognized logcat output")
    headers = [line for line in rows if line.startswith("---------")]
    if buffer and any(line.rsplit(" ", 1)[-1] != buffer for line in headers):
        raise ValueError("Unexpected logcat buffer header")
    return log_counts([line for line in rows if not line.startswith("---------")])


def log_counts(lines):
    return {
        "sample_lines": len(lines),
        "ldm_info_lines": sum("LDM INFO" in line for line in lines),
        "ldm_get_data_address_lines": sum("MDrv_LD_GetDataAddr" in line for line in lines),
        "warning_trace_oops_lines": sum(bool(re.search(r"WARNING|Call trace|Oops", line, re.I))
                                        for line in lines),
    }


def log_sample(shell, buffer):
    text = shell("logcat", "-v", "threadtime", "-b", buffer, "-d", "-t", "100")
    if text:
        totals = logs(text, buffer)
        if buffer == "crash" and not totals["sample_lines"]:
            totals["sample_state"] = "empty_visible_sample"
        return totals
    if buffer != "crash":
        return None
    # Some Android builds omit the header when there are no visible crash entries.
    # Confirm that logd recognizes the selected buffer before reporting an empty sample.
    info = shell("logcat", "-b", "crash", "-g")
    if not info:
        return None
    metadata = re.search(r"(?mi)^crash:\s+ring buffer is\s+[0-9]+(?:\.[0-9]+)?\s*(?:[KMGT]i?B|B)\b([^\n]*)", info)
    if not metadata:
        raise ValueError("Unrecognized crash-buffer metadata")
    counts = re.findall(r"(?i)([0-9]+(?:\.[0-9]+)?)\s*(?:[KMGT]i?B|B)\s+(consumed|readable)\b",
                        metadata[1])
    if not counts or any(float(value) != 0 for value, _ in counts):
        raise ValueError("Empty crash output conflicts with buffer usage or cannot be verified")
    return {**log_counts([]), "sample_state": "empty_visible_sample"}


def job_count(text):
    section = one(r"(?ms)^\s*Registered\s+(\d+)\s+jobs?:\s*$", text)
    if section is not None:
        return int(section)
    registered = one(r"(?ms)^Registered jobs:\s*\n(.*?)(?=^\S|\Z)", text)
    if registered and re.search(r"(?m)^\s*JOB #", registered):
        return len(re.findall(r"(?m)^\s*JOB #", registered))
    return None


def alarm_batches(text):
    count = one(r"(?m)^\s*Pending alarm batches:\s*(\d+)\s*$", text)
    if count is not None:
        return int(count)
    batches = one(r"(?ms)^Pending alarm batches:\s*\n(.*?)(?=^\S|\Z)", text)
    if batches and re.search(r"(?m)^\s*Batch\{", batches):
        return len(re.findall(r"(?m)^\s*Batch\{", batches))
    return None


def basic_checks(adb, toolkit, spec):
    shell = adb.shell
    os_fields = properties(shell, {
        "android": (("getprop", "ro.build.version.release"), r"^(\d+(?:\.\d+)*)$"),
        "security_patch": (("getprop", "ro.build.version.security_patch"), r"^(\d{4}-\d{2}-\d{2})$"),
        "kernel": (("uname", "-r"), r"^(\d+\.\d+\.\d+\+{0,2})$"),
        "platform": (("getprop", "ro.board.platform"), r"^(m7632)$"),
        "build_type": (("getprop", "ro.build.type"), r"^(user|userdebug|eng)$"),
        "abi": (("getprop", "ro.product.cpu.abilist"),
                r"^((?:armeabi-v7a|armeabi|arm64-v8a|x86_64|x86)(?:,(?:armeabi-v7a|armeabi|arm64-v8a|x86_64|x86))*)$"),
    })
    android_values = {key: item["data"] for key, item in os_fields.items()}
    security = properties(shell, {
        "bootloader": (("getprop", "ro.boot.vbmeta.device_state"), r"^(locked|unlocked)$"),
        "verified_boot": (("getprop", "ro.boot.verifiedbootstate"), r"^(green|orange|yellow|red)$"),
        "selinux": (("getenforce",), r"^(Enforcing|Permissive|Disabled)$"),
        "shell_identity": (("id", "-u"), r"^(0|2000)$"),
    })
    for key, expected in {"bootloader": "locked", "verified_boot": "green",
                          "selinux": "Enforcing", "shell_identity": "2000"}.items():
        if security[key]["status"] == "PASS" and security[key]["data"] != expected:
            security[key]["status"] = "FAIL"
    checks = {
        "android": result("PASS" if all(android_values.values()) else "WARN", "Android properties and uname",
                          android_values),
        **{f"android_{key}": value for key, value in os_fields.items() if value["status"] != "PASS"},
        **security,
        "home": probe("resolve-activity HOME", lambda: one(
            r"(?m)^([A-Za-z][\w.]+/[.\w$]+)$", shell(*toolkit.DEEP["home"]))),
        "animations": probe("global animation settings", lambda: {
            key: adb.animation(key) for key in toolkit.ANIMATIONS}),
        "android_tv_services": probe("dumpsys -l", lambda: services(shell("dumpsys", "-l"))),
        "bluetooth": probe("dumpsys bluetooth_manager", lambda: one(
            r"(?m)^\s*state: (ON|OFF|TURNING_ON|TURNING_OFF)\s*$", shell("dumpsys", "bluetooth_manager"))),
        "webview": probe("dumpsys webviewupdate", lambda: webview(shell("dumpsys", "webviewupdate"))),
        "hdmi_cec": probe("hdmi_control_enabled", lambda: bool_setting(
            shell("settings", "get", "global", "hdmi_control_enabled"))),
        "jobs": probe("dumpsys jobscheduler", lambda: job_count(shell("dumpsys", "jobscheduler"))),
        "alarm_batches": probe("dumpsys alarm", lambda: alarm_batches(shell("dumpsys", "alarm"))),
    }
    if checks["home"]["status"] == "PASS" and checks["home"]["data"] != spec["live_baseline"]["home_activity"]:
        checks["home"]["status"] = "FAIL"
    if checks["android_tv_services"]["data"] and not all(checks["android_tv_services"]["data"].values()):
        checks["android_tv_services"].update(status="WARN", reason="expected service absent")
    if checks["webview"]["data"] == {"provider_present": False}:
        checks["webview"].update(status="FAIL", reason="active WebView provider is null")
    for buffer in ("system", "kernel", "crash"):
        check = probe(f"logcat {buffer}, at most 100 entries", lambda: log_sample(shell, buffer))
        if check["data"] and (check["data"]["warning_trace_oops_lines"]
                              or (buffer == "crash" and check["data"]["sample_lines"])):
            check["status"] = "WARN"
        if buffer == "crash" and check["status"] == "PASS" and check["data"].get("sample_state"):
            check["reason"] = "No visible entries in this bounded crash sample"
        checks[f"log_{buffer}"] = check
    return checks


def observe_workload(shell, home, suffix=""):
    return {
        f"home_foreground{suffix}": probe("activity manager", lambda: foreground(
            shell("dumpsys", "activity", "activities"), home)),
        f"media_sessions{suffix}": probe("media session stack", lambda: media_sessions(
            shell("dumpsys", "media_session"))),
    }


def foreground(text, home):
    component = one(r"(?m)^\s*mResumedActivity:.*? ([A-Za-z][\w.]+/[.\w$]+)", text)
    return component == home if component else None


def media_sessions(text):
    counts = re.findall(r"(?m)^\s*Sessions Stack.*?[- ](\d+) sessions?\b", text)
    return sum(map(int, counts)) if counts else None


def webview(text):
    if re.search(r"(?m)^\s*Current WebView package .*:\s*\([A-Za-z][\w.]+,", text):
        return {"provider_present": True}
    if re.search(r"(?mi)^\s*Current WebView package is null\s*$", text):
        return {"provider_present": False}
    return None


def collect(adb, args, toolkit):
    from audit_network import collect_network, validate_options

    validate_options(args)
    acceptance = dict.fromkeys(FUNCTIONAL_TESTS, "NOT TESTED")
    if args.acceptance:
        submitted = read_input_json(args.acceptance, 16 * 1024)
        toolkit.require(isinstance(submitted, dict) and submitted.keys() <= acceptance.keys()
                        and all(value in ("PASS", "FAIL", "NOT TESTED") for value in submitted.values()),
                        "Invalid manual acceptance file")
        acceptance.update(submitted)
    adb.pin_transport()
    spec = toolkit.device_spec()
    identity = adb.identity()
    if any(identity[key] != spec[key] for key in ("model", "device", "product")) or not (
        FIRMWARE.fullmatch(identity["firmware"])
        and re.fullmatch(r"\d{1,3}", identity["sdk"])
    ):
        raise ValueError("Device identity is unknown or malformed. Audit stopped.")
    verified_policy = all(identity[key] == spec[key] for key in ("firmware", "sdk"))
    captured_at = toolkit.utc()
    checks = {"identity": result("PASS" if verified_policy else "WARN", "ADB properties", identity,
                                 None if verified_policy else "reference firmware or SDK differs")}
    checks.update(basic_checks(adb, toolkit, spec))
    if not verified_policy and checks["home"]["status"] == "FAIL":
        checks["home"].update(status="WARN", reason="reference HOME differs on another firmware")
    package_check = probe("package manager user 0", lambda: inventory(adb, toolkit, spec, verified_policy))
    if package_check["data"] is None:
        checks["packages"] = package_check
        checks["protected_packages"] = result("UNKNOWN", "device protected policy",
                                             reason="inventory unavailable")
    else:
        checks.update(package_check["data"])
    checks["owner_profile"] = (profile_check(checks, toolkit.load_profile("owner-baseline"))
                               if verified_policy else result("UNKNOWN", "owner baseline",
                                                              reason="reference firmware or SDK differs"))
    home = spec["live_baseline"]["home_activity"]
    checks.update(observe_workload(adb.shell, home))
    checks["uptime"] = probe("/proc/uptime", lambda: float(adb.shell("cat", "/proc/uptime").split()[0]))
    checks.update(audit_performance.collect(adb.shell, args.samples, args.interval))
    checks.update(observe_workload(adb.shell, home, "_after"))
    checks.update(collect_network(adb, args))
    if adb.identity() != identity or adb.run("get-state").strip() != "device":
        raise ValueError("ADB transport or device identity changed. Audit stopped.")
    return {
        "schema_version": SCHEMA, "kind": "tv-audit", "toolkit_version": version,
        "captured_at": captured_at, "checks": checks,
        "measurement_context": measurement_context({"checks": checks}),
        "provenance": {"type": "captured", "source": "read-only ADB shell; optional host DNS and SSH",
                       "manual_acceptance": "owner-supplied" if args.acceptance else "not tested"},
        "functional_acceptance": acceptance,
        "limitations": [
            "Samples describe current behavior. They do not establish optimization gains.",
            "Load includes D-state tasks. Kernel-like classification is a ps heuristic.",
            "Log markers describe bounded samples. An empty crash sample does not establish crash history.",
            "Package dumps may be restricted or change during collection. Version codes are observations.",
            "Route presence is configuration evidence. Host DNS probes run from the host, outside Android.",
        ],
        "recommended_actions": [
            "Review protected-package, HOME and boot-integrity failures with the owner.",
            "Exercise the manual functions relevant to the installation.",
            "Compare performance only with equivalent uptime, workload and sampling.",
        ],
    }


FUNCTIONAL_TESTS = (
    "home", "remote_buttons", "bluetooth_remote", "assistant", "youtube", "play_store", "lampa",
    "torrserve", "hdmi_inputs", "tv_sound", "network", "standby_wake", "settings", "update_screen",
    "max_wbd", "chromecast", "hdmi_cec_operation", "arc_earc", "dolby_audio", "hdr_dolby_vision",
)
