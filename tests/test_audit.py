"""Synthetic diagnostics, transport, publication and DNS regressions."""

import contextlib
import io
import json
import re
import socket
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import audit_device as device  # noqa: E402
import audit_network as net  # noqa: E402
import audit_performance as perf  # noqa: E402
import audit_report as report  # noqa: E402
import private_output as storage  # noqa: E402
import tv_toolkit as tv  # noqa: E402


class PerformanceTests(unittest.TestCase):
    def test_cpu(self):
        start = perf.cpu_counters("cpu 8 9 10 11 12 13 14 15 16 17")
        end = tuple(x + d for x, d in zip(start, [20, 0, 0, 70, 10, 0, 0, 0]))
        self.assertEqual(perf.cpu_delta(start, end), {"busy_pct": 20, "iowait_pct": 10})
        for first, second in [(start, start), (end, start), (start[:6], end[:6])]:
            with self.assertRaises(ValueError):
                perf.cpu_delta(first, second)
        with self.assertRaises(ValueError):
            perf.cpu_counters("cpu0 1 2 3 4 5 6 7 8")

    def test_cpu_summary(self):
        shell = MagicMock(side_effect=[
            "cpu 0 0 0 0 0 0 0 0", "cpu 10 0 0 80 10 0 0 0",
            "cpu 10 0 0 80 10 0 0 0", "cpu 30 0 0 150 20 0 0 0",
        ])
        with patch.object(perf.time, "sleep"):
            data = perf.sample_cpu(shell, 2, 1)
        self.assertEqual(data["busy_pct"], {"mean": 15, "median": 15, "min": 10, "max": 20})

    def test_memory_pss_and_zram(self):
        self.assertEqual(perf.memory("MemTotal: 100 kB\nMemAvailable: 40 kB\nSwapTotal: 10 kB\n"
                                     "SwapFree: 8 kB\nMemFree: 1 kB")["available_kib"], 40)
        self.assertIsNone(perf.pss("Permission Denial"))
        self.assertEqual(perf.pss(" TOTAL PSS: 105 TOTAL RSS: 20"), [105])
        self.assertEqual(perf.zram("1000\n500 100 250 0 0")["logical_to_physical_ratio"], 2)
        self.assertIsNone(perf.zram("1000\n0 0 0")["compression_ratio"])
        self.assertEqual(perf.zram_algorithm("lz4 [mzc_hybrid]"), "mzc_hybrid")

    def test_optional_memory_pressure_and_swap_are_typed(self):
        self.assertIsNone(perf.pressure(""))
        self.assertEqual(report.probe("cpu PSI", lambda: perf.pressure("unrecognized"))["status"], "UNKNOWN")
        with self.assertRaises(ValueError):
            perf.pressure("some avg10=0.00 avg60=0.10 avg300=0.20 total=17\ninvalid full row")
        self.assertEqual(perf.pressure("some avg10=0.00 avg60=0.10 avg300=0.20 total=17")["some"]["total_us"], 17)
        value = perf.swap_devices("Filename Type Size Used Priority\n/dev/block/zram0 partition 4096 1024 -2")
        self.assertEqual(value, {"devices": 1, "total_kib": 4096, "used_kib": 1024})
        self.assertNotIn("zram0", str(value))

    def test_tasks_and_thermal(self):
        text = "PID TID VSZ STAT ARGS\n 1 5 0 D [vendor]\n 2 2 100 D app process\n 3 3 0 D unknown\n"
        self.assertEqual(perf.tasks(text), {"total": 3, "d_state": 3, "d_userspace": 1,
                                           "d_kernel_like": 1, "d_unclassified": 1})
        self.assertIsNone(perf.thermal("Thermal service unavailable"))
        self.assertEqual(perf.thermal("Thermal Status: 0\nTemperature{mValue=50.0, mType=0, mName=cpu}"),
                         {"status": 0, "cpu_max_c": 50.0})
        with self.assertRaises(ValueError):
            perf.tasks("PID TID VSZ STAT ARGS")
        with self.assertRaises((ValueError, IndexError)):
            perf.tasks("PID TID VSZ STAT ARGS\n 1")

    def test_jobs_alarms_logs(self):
        self.assertEqual(device.job_count("Registered 94 jobs:\n"), 94)
        self.assertEqual(device.alarm_batches("Pending alarm batches: 19"), 19)
        self.assertIsNone(device.alarm_batches("No recognized section"))
        self.assertEqual(device.logs("--------- beginning of crash")["sample_lines"], 0)
        prefix = "12-26 09:00:00.123  1234  5678 E x: "
        counts = device.logs("\n".join(prefix + line for line in
                                       ("sensitive body LDM INFO", "MDrv_LD_GetDataAddr", "WARNING Call trace")))
        self.assertEqual(counts["warning_trace_oops_lines"], 1)
        self.assertNotIn("sensitive body", json.dumps(counts))


    def test_crash_buffer_empty_is_distinct_from_inaccessible(self):
        def capture(*outputs):
            shell = MagicMock(side_effect=outputs)
            return report.probe("crash", lambda: device.log_sample(shell, "crash")), shell

        empty, shell = capture("", "crash: ring buffer is 256 KiB (0 B consumed), max entry is 5120 B")
        self.assertEqual(empty["status"], "PASS")
        self.assertEqual(empty["data"]["sample_lines"], 0)
        self.assertEqual(empty["data"]["sample_state"], "empty_visible_sample")
        self.assertEqual(shell.call_args.args, ("logcat", "-b", "crash", "-g"))
        marker, shell = capture("--------- beginning of crash")
        self.assertEqual(marker["data"]["sample_lines"], 0)
        self.assertEqual(shell.call_count, 1)
        for args, status, reason in (
            (["", ""], "UNAVAILABLE", "metric missing"),
            (["", "unknown buffer description"], "UNKNOWN", "unrecognized or inconsistent data"),
            (["", "crash: ring buffer is 256 KiB (40 KiB readable)"],
             "UNKNOWN", "unrecognized or inconsistent data"),
            (["", "crash: ring buffer is 256 KiB"], "UNKNOWN", "unrecognized or inconsistent data"),
            (["--------- beginning of system"], "UNKNOWN", "unrecognized or inconsistent data"),
            (["device-private garbage"], "UNKNOWN", "unrecognized or inconsistent data"),
            ([report.CommandError("permission denied")], "UNAVAILABLE", "permission denied"),
            ([report.CommandError("unsupported command or missing source")], "UNAVAILABLE",
             "unsupported command or missing source"),
            ([report.CommandError("command failed or returned diagnostics")], "UNAVAILABLE",
             "command failed or returned diagnostics"),
            ([subprocess.TimeoutExpired("logcat", 15)], "UNAVAILABLE", "timeout"),
            (["", report.CommandError("permission denied")], "UNAVAILABLE", "permission denied"),
        ):
            row, _ = capture(*args)
            self.assertEqual((row["status"], row["reason"]), (status, reason))
            self.assertIsNone(row["data"])


class NetworkTests(unittest.TestCase):
    ID = 3000
    DOMAIN = "test.invalid"
    QUESTION = b"\x04test\x07invalid\x00"

    def response(self, flags=0x8180, qtype=1, answer=b"", txid=ID):
        return (struct.pack("!6H", txid, flags, 1, bool(answer), 0, 0)
                + self.QUESTION + struct.pack("!HH", qtype, 1) + answer)

    def test_result_codes(self):
        for code, expected in [(0, "NOERROR_NO_ADDRESS"), (2, "SERVFAIL"), (3, "NXDOMAIN"),
                               (5, "REFUSED")]:
            self.assertEqual(net.classify(self.response(flags=0x8180 | code), self.ID, self.DOMAIN, "A"),
                             expected)
        self.assertEqual(net.classify(self.response(flags=0x8380), self.ID, self.DOMAIN, "A"), "TRUNCATED")

    def test_address_validation(self):
        for kind, record, payload in [(1, "A", b"\xc0\x00\x02\x01"), (28, "AAAA", bytes(16))]:
            rr = b"\xc0\x0c" + struct.pack("!HHIH", kind, 1, 60, len(payload)) + payload
            packet = self.response(qtype=kind, answer=rr)
            self.assertEqual(net.classify(packet, self.ID, self.DOMAIN, record), "ADDRESS")
            with self.assertRaises(ValueError):
                net.classify(packet[:-1], self.ID, self.DOMAIN, record)
            with self.assertRaises(ValueError):
                net.classify(packet, self.ID + 1, self.DOMAIN, record)
            other_owner = self.response(qtype=kind, answer=b"\x03bad\x00" + rr[2:])
            self.assertEqual(net.classify(other_owner, self.ID, self.DOMAIN, record), "NOERROR_NO_ADDRESS")

    def test_udp_timeout_and_tcp_framing(self):
        with patch.object(net.socket, "socket") as factory, patch.object(net.secrets, "randbelow", return_value=3000):
            sock = factory.return_value.__enter__.return_value
            sock.recv.side_effect = socket.timeout
            self.assertEqual(net.query("192.0.2.1", 53, self.DOMAIN, "A", "UDP", 10), "TIMEOUT")
            factory.assert_called_once_with(socket.AF_INET, socket.SOCK_DGRAM)
            reply = self.response(flags=0x8183, qtype=28)
            sock.recv.side_effect = [struct.pack("!H", len(reply)), reply[:3], reply[3:]]
            self.assertEqual(net.query("2001:db8::1", 5353, self.DOMAIN, "AAAA", "TCP", 10), "NXDOMAIN")
            packet = sock.sendall.call_args.args[0]
            self.assertEqual(struct.unpack("!H", packet[:2])[0], len(packet) - 2)
            self.assertEqual(sock.connect.call_args.args[0], ("2001:db8::1", 5353))

    def test_openwrt_parsers_and_safe_ssh(self):
        values = '{"dnsmasq":{"instances":{"one":{"running":true}}}}'
        self.assertEqual(net.router_service(values, "dnsmasq"), {"running": 1, "instances": 1})
        self.assertTrue(net.dnsmasq_rule("address=/example.invalid/#", "sub.example.invalid"))
        self.assertFalse(net.dnsmasq_rule("address=/example.invalid/192.0.2.1", "example.invalid"))
        self.assertEqual(net.router_dnsmasq_config(
            "dhcp.@dnsmasq[0]=dnsmasq\ndhcp.@dnsmasq[0].allservers='1'"), [
                {"allservers": True, "noresolv": None},
            ])
        rules = 'table inet fw4 {\nip saddr 192.0.2.4 udp dport 53 redirect to :53\n}'
        data = net.interception(rules)
        self.assertTrue(data["rule_hints"]["udp"])
        self.assertFalse(data["empirically_verified"])
        self.assertNotIn("192.0.2.4", str(data))
        with patch.object(net.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, values, "")) as run:
            self.assertEqual(net.openwrt_ssh("router-alias", 10, "ubus", "call", "system", "board"), values)
            self.assertEqual(run.call_args.args[0][-3:], ["--", "router-alias", "ubus call system board"])
            self.assertNotIn("shell", run.call_args.kwargs)

    def test_nxdomain_without_list_evidence_is_unknown_and_domains_are_omitted(self):
        args = tv.parser().parse_args(["full-audit", "--serial", "synthetic", "--resolver", "192.0.2.1",
                                       "--block-domain", self.DOMAIN, "--upstream", "192.0.2.2"])
        net.validate_options(args)
        with patch.object(net, "query", side_effect=["NXDOMAIN", "ADDRESS"] * 4):
            checks = net.collect_network(None, args)
        self.assertEqual(len(checks), 4)
        self.assertTrue(all(row["status"] == "UNKNOWN" for row in checks.values()))
        self.assertNotIn(self.DOMAIN, json.dumps(checks))
        args.openwrt = "fixture"
        with patch.object(net, "query", side_effect=["NXDOMAIN", "ADDRESS"] * 4), patch.object(
            net, "openwrt", return_value={"router_rule_block_1": report.result("PASS", "list", True)},
        ):
            row = net.collect_network(None, args)["dns_block_1_A_udp"]
        self.assertEqual(row["status"], "UNKNOWN")
        self.assertTrue(row["data"]["consistent_with_list_filtering"])
        self.assertFalse(row["data"]["resolver_list_link_verified"])
        self.assertEqual(row["data"]["filtering_attribution"], "unconfirmed")
        self.assertEqual(row["data"]["control"], "block_1")
        self.assertEqual(row["data"]["origin"], "host")
        self.assertIn("NXDOMAIN was observed", checks["dns_block_1_AAAA_tcp"]["reason"])
        self.assertEqual(checks["dns_block_1_AAAA_tcp"]["data"]["record"], "AAAA")
        self.assertEqual(checks["dns_block_1_AAAA_tcp"]["data"]["transport"], "TCP")
        args.block_domain = ["example.invalid; reboot"]
        with self.assertRaises(ValueError):
            net.validate_options(args)


def complete_inventory(items):
    enabled = sum(row["effective"] == "enabled" for row in items.values())
    return {"counts": {"installed": len(items), "enabled": enabled, "disabled": len(items) - enabled},
            "items": items}


def private_fixture(root):
    folder = Path(root) / "private"
    with storage.private_directory(folder, create=True):
        pass
    return folder


class TransportAndReportTests(unittest.TestCase):
    def test_adb_arguments_and_status_mapping(self):
        adb = tv.Adb("synthetic:5555", 12)
        with patch.object(tv.subprocess, "run", return_value=subprocess.CompletedProcess(
            [], 0, "PID STAT\n1 S", "",
        )) as run:
            adb.shell("ps", "-o", "PID,STAT")
            self.assertEqual(run.call_args.args[0], ["adb", "-s", "synthetic:5555", "shell", "ps", "-o", "PID,STAT"])
            self.assertEqual(run.call_args.kwargs["timeout"], 12)
        for output, reason in [("Permission Denial: private account", "permission denied"),
                               ("logcat: Permission denied", "permission denied"),
                               ("logcat: unknown option", "unsupported command or missing source"),
                               ("Unknown command: ps", "unsupported command or missing source")]:
            with patch.object(tv.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, output, "")):
                check = report.probe("ps", lambda: adb.shell("ps"))
                self.assertEqual((check["status"], check["reason"]), ("UNAVAILABLE", reason))
        with patch.object(tv.subprocess, "run", side_effect=subprocess.TimeoutExpired("secret serial", 12)):
            self.assertEqual(report.probe("ps", lambda: adb.shell("ps"))["reason"], "timeout")

    def test_multiple_adb_devices_pin_only_explicit_serial(self):
        adb = tv.Adb("selected")
        with patch.object(adb, "run", side_effect=[
            "List of devices attached\nother device transport_id:1\nselected device transport_id:2\n", "selected",
        ]):
            adb.pin_transport()
        self.assertEqual(adb.transport, "2")
        for rows in ("selected offline transport_id:2", "selected device transport_id:2\nselected device transport_id:3"):
            with patch.object(adb, "run", return_value=rows), self.assertRaises(ValueError):
                adb.pin_transport()

    def test_non_linux_apply_rejected_before_adb(self):
        for args in (["change", "balanced", "--package", "com.netflix.ninja"], ["rollback", "journal"]):
            with patch.object(tv.sys, "platform", "win32"), patch.object(tv.sys, "argv", [
                "tv_toolkit", *args, "--serial", "synthetic", "--apply",
            ]), patch.object(tv.subprocess, "run") as run, contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(tv.main(), 1)
            run.assert_not_called()

    def test_package_inventory_and_exact_states(self):
        adb = MagicMock()
        adb.packages.side_effect = lambda flag=None: {
            None: ["com.example.app"], "-e": ["com.example.app"], "-d": [], "-s": [], "-3": ["com.example.app"],
        }[flag]
        adb.shell.return_value = (
            "Packages:\n  Package [com.example.app] (id):\n    versionCode=37 minSdk=28\n"
            "    User 0: installed=true hidden=false enabled=0\nHidden system packages:\n"
            "  Package [com.example.app] (old):\n    versionCode=12 minSdk=28\n"
        )
        checks = device.inventory(adb, tv, {"protected": []}, True)
        data = checks["packages"]["data"]
        self.assertEqual(data["items"]["com.example.app"],
                         {"effective": "enabled", "override": 0, "version_code": 37})
        adb.packages.side_effect = lambda flag=None: ["com.example.app"]
        self.assertEqual(report.probe("inventory", lambda: device.inventory(
            adb, tv, {"protected": []}, True))["status"], "UNKNOWN")

    def test_compare_partial_and_complete(self):
        def audit(items, fw="EXAMPLE.1"):
            return {"checks": {"identity": report.result(
                "PASS", "fixture", {**report.SCOPE,
                                    "firmware": fw, "sdk": "30"}),
                "packages": report.result("PASS", "fixture", items)}}
        old = {"com.example.app": {"version_code": 1, "override": 0, "effective": "enabled"}}
        new = {"com.example.app": {"version_code": 2, "override": 0, "effective": "enabled"},
               "com.example.new": {"version_code": 1, "override": 0, "effective": "enabled"}}
        diffs = report.compare(audit(complete_inventory(old)), audit(complete_inventory(new), "EXAMPLE.2"))
        self.assertEqual(diffs["new_packages"]["data"], ["package-2"])
        self.assertEqual(diffs["package-1/version_code"]["status"], "PASS")
        self.assertEqual(diffs["firmware"]["status"], "WARN")
        partial = report.compare(audit({"known_items": old}), audit(complete_inventory(new)))
        self.assertEqual(partial["package_ids"]["status"], "UNKNOWN")
        self.assertNotIn("new_packages", partial)
        before, after = audit(complete_inventory(old)), audit(complete_inventory(new))
        before["checks"]["identity"]["data"]["model"] = "different"
        after["checks"]["protected_packages"] = report.result("FAIL", "private host", {
            "unexpected_disabled": ["com.android.vending", "sensitive.invalid"],
        }, "Bearer synthetic-secret")
        diffs = report.compare(before, after)
        self.assertEqual(diffs["device_comparability"]["status"], "FAIL")
        self.assertNotEqual(diffs["protected_packages"]["status"], "PASS")
        self.assertNotIn("synthetic-secret", str(diffs))
        self.assertNotIn("sensitive.invalid", str(diffs))

    def test_comparison_summary_keeps_unchanged_distinct_from_missing(self):
        def capture(*, version, extra):
            checks = {
                "identity": report.result("PASS", "fixture", {**report.SCOPE, "firmware": "TEST.2", "sdk": "30"}),
                "home": report.result("PASS", "fixture", report.STOCK_HOME),
                "animations": report.result("PASS", "fixture", {report.ANIMATION_KEYS[0]: "0.5"}),
                "packages": report.result("PASS", "fixture", complete_inventory({
                    "com.example.stable": {"effective": "enabled", "override": 0, "version_code": 1},
                    "com.example.updated": {"effective": "enabled", "override": 0, "version_code": version},
                    "com.example.partial": {"effective": "disabled", "override": 3},
                    extra: {"effective": "enabled", "override": 1, "version_code": 1},
                })),
            }
            return {"checks": checks}

        before = capture(version=1, extra="com.example.removed")
        after = capture(version=2, extra="com.example.added")
        changes = report.compare(before, after)
        values = changes["package_comparison"]["data"]
        self.assertEqual([values[k] for k in ("added", "removed", "unchanged", "modified", "not_compared")],
                         [1, 1, 1, 1, 1])
        self.assertEqual(values["fields"]["version_code"], {"unchanged": 1, "changed": 1, "not_compared": 1})
        self.assertEqual(changes["home"]["outcome"], "unchanged")
        self.assertEqual(changes["firmware"]["outcome"], "unchanged")
        self.assertEqual(changes[report.ANIMATION_KEYS[0]]["outcome"], "unchanged")
        self.assertEqual(changes[report.ANIMATION_KEYS[1]]["outcome"], "not_compared")
        self.assertEqual(changes["protected_packages"]["status"], "UNKNOWN")
        self.assertIn("package-2/version_code", changes)
        text = report.markdown({"kind": "baseline-comparison", "checks": changes,
                                "captured_at": tv.utc(), "toolkit_version": report.version, "summary": {}})
        self.assertIn("Configuration consistency", text)
        self.assertIn("Package changes by field", text)
        self.assertIn("Fields not compared", text)
        self.assertNotIn("package-2/version_code", text)

    def test_different_sampling_conditions_are_limited_and_deltas_remain_observations(self):
        def capture(count, interval, busy, uptime, home_after=True):
            return {"checks": {key: report.result("PASS", "fixture", value) for key, value in {
                "identity": {**report.SCOPE, "firmware": "TEST.2", "sdk": "30"},
                "cpu": {"sample_interval_seconds": interval, "samples": [{}] * count,
                        "busy_pct": {"median": busy}},
                "uptime": uptime, "home_foreground": True, "home_foreground_after": home_after,
                "media_sessions": 0, "media_sessions_after": 0,
            }.items()}}

        old = capture(3, 2, 3.88, 60)
        new = capture(5, 6, 2.1, 120, home_after=False)
        changes = report.compare(old, new)
        context = changes["performance_comparability"]["data"]
        self.assertEqual(context["assessment"], "limited")
        self.assertEqual(context["workload_changed_within"], ["after"])
        self.assertEqual(context["before"]["sample_count"], 3)
        self.assertEqual(context["after"]["sample_count"], 5)
        self.assertIn("sample_interval_seconds", context["different_fields"])
        self.assertIn("uptime_seconds", context["different_fields"])
        sample = changes["cpu/busy_pct.median"]
        self.assertEqual(sample["assessment"], "observational")
        self.assertEqual(sample["data"]["delta"], -1.78)
        text = report.markdown({"kind": "baseline-comparison", "checks": changes,
                                "captured_at": tv.utc(), "toolkit_version": report.version, "summary": {}})
        self.assertIn("| CPU busy median | % | 3.88 | 2.1 | -1.78 pp |", text)
        self.assertEqual(report.compare_measurement_context(old, old)["data"]["assessment"], "observational")
        del new["checks"]["uptime"]
        self.assertIn("uptime_seconds", report.compare_measurement_context(old, new)["data"]["missing_fields"])

    def test_imported_hostname_is_never_published_as_package_id(self):
        def capture(items):
            return {"checks": {
                "identity": report.result("PASS", "fixture", {**report.SCOPE, "firmware": "TEST.2", "sdk": "30"}),
                "packages": report.result("PASS", "fixture", complete_inventory(items)),
            }}

        entry = {"effective": "enabled", "override": 0, "version_code": 1}
        old = {"com.example.app": entry}
        changes = report.compare(capture(old), capture({**old, "private.example.test": entry}))
        self.assertNotIn("private.example.test", json.dumps(changes))
        self.assertEqual(changes["package_comparison"]["data"]["added"], 1)

    def test_forged_protected_pass_cannot_mask_missing_package(self):
        spec = tv.device_spec()
        snapshot = {"checks": {
            "identity": report.result("PASS", "fixture", {key: spec[key] for key in tv.PROPERTIES}),
            "protected_packages": report.result("PASS", "fixture", {"missing": ["com.android.vending"]}),
        }}
        self.assertEqual(report.compare(snapshot, snapshot)["protected_packages"]["status"], "FAIL")

    def test_snapshot_rejects_git_destination_before_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            target = root / "snapshot"
            with self.assertRaises((ValueError, OSError)):
                tv.write_snapshot(target, {})
            self.assertFalse(target.exists())

    def test_imported_values_are_not_republished_as_arbitrary_text(self):
        def audit(home):
            return {"checks": {
                "identity": report.result("PASS", "fixture", {**report.SCOPE, "firmware": "TEST.2", "sdk": "30"}),
                "home": report.result("PASS", "fixture", home),
                "memory": report.result("PASS", "fixture", {"available_kib": 100, "raw": "Bearer hidden"}),
            }}

        checks = report.compare(audit("private-host.invalid"), audit(report.STOCK_HOME))
        content = {"captured_at": tv.utc(), "toolkit_version": report.version, "checks": checks, "summary": {}}
        for serialized in (json.dumps(content), report.markdown(content)):
            self.assertNotIn("private-host.invalid", serialized)
            self.assertNotIn("Bearer hidden", serialized)
        self.assertEqual(checks["home"]["status"], "WARN")

    def test_privacy_ipv6_bearer_and_other_fields(self):
        source = ("Authorization: Bearer synthetic-test-value\n"
                  "bearer synthetic-test-value\n192.0.2.3 [2001:db8::2]:443 ::ffff:192.0.2.9\n"
                  "mac 02:00:00:00:00:ab\nssid=TestSSID\nabc@example.invalid\nhostname: internal.invalid")
        safe = tv.sanitize_diagnostic(source)
        for value in ("synthetic-test-value", "192.0.2.", "2001:db8", "02:00:00", "TestSSID",
                      "abc@", "internal.invalid"):
            self.assertNotIn(value, safe)
        self.assertIn("[redacted IPv6]", safe)

    def test_reports_roundtrip_markdown_and_exclusive_write(self):
        args = tv.parser().parse_args(["full-audit", "--serial", "synthetic", "--format", "json"])
        content = {"schema_version": 1, "kind": "tv-audit", "captured_at": tv.utc(),
                   "toolkit_version": report.version, "checks": {"unknown": report.result("UNKNOWN", "fixture"),
                   "identity": report.result("PASS", "fixture", {**report.SCOPE, "firmware": "TEST.2", "sdk": "30"})}}
        with tempfile.TemporaryDirectory() as tmp:
            folder = private_fixture(tmp)
            args.output = folder / "audit.json"
            with contextlib.redirect_stdout(io.StringIO()):
                report.publish(content, args, tv)
            loaded = report.read_report(args.output)
            self.assertEqual(loaded["captured_at"], content["captured_at"])
            self.assertEqual(loaded["checks"]["identity"]["data"], content["checks"]["identity"]["data"])
            with self.assertRaises(FileExistsError):
                report.publish(content, args, tv)
        self.assertIn("## Status summary", report.markdown(content))
        self.assertIn("| unknown | UNKNOWN |", report.markdown(content))
        self.assertEqual(content["summary"]["UNKNOWN"], 1)

    def test_show_saved_path_is_opt_in_and_never_in_export(self):
        args = tv.parser().parse_args(["full-audit", "--serial", "synthetic", "--format", "markdown"])
        content = {"kind": "tv-audit", "captured_at": tv.utc(), "toolkit_version": report.version, "checks": {}}
        with tempfile.TemporaryDirectory() as tmp:
            folder = private_fixture(tmp).resolve()
            for opt_in in (False, True):
                args.output = folder / f"test-{opt_in}.md"
                args.show_saved_path = opt_in
                with contextlib.redirect_stdout(io.StringIO()) as stdout:
                    report.publish(content, args, tv)
                self.assertEqual(str(folder) in stdout.getvalue(), opt_in)
                self.assertNotIn(str(folder), args.output.read_text(encoding="utf-8"))
            args.stdout = True
            with self.assertRaisesRegex(ValueError, "omit --stdout"):
                report.check_report_options(args)

    def test_dangling_output_link_is_rejected_before_publication(self):
        args = tv.parser().parse_args(["full-audit", "--serial", "synthetic", "--output", "audit.json"])
        with patch.object(Path, "lstat"), patch.object(tv, "durable_write") as save:
            with self.assertRaises(FileExistsError):
                report.publish({"checks": {}}, args, tv)
        save.assert_not_called()

    def test_legacy_sanitization_masks_credentials_and_private_paths(self):
        marker = "OPENSSH " + "PRIVATE KEY"
        sample = ("Proxy-Authorization: Basic test-credential\n"
                  "ssh://owner@private.example/hidden\n"
                  "C:\\Users\\local-owner\\private\n"
                  "path /home/local-owner/private\n"
                  f"-----BEGIN {marker}-----\n"
                  f"synthetic-key-material\n-----END {marker}-----")
        safe = report.sanitize_diagnostic(sample)
        for value in ("test-credential", "private.example", "local-owner", "synthetic-key-material"):
            self.assertNotIn(value, safe)

    def test_report_cannot_write_in_checkout(self):
        args = tv.parser().parse_args(["full-audit", "--serial", "synthetic", "--output", "audit.json"])
        with patch.object(tv, "durable_write") as save, self.assertRaisesRegex(ValueError, "outside"):
            report.publish({"checks": {}}, args, tv)
        save.assert_not_called()

    def test_manual_acceptance_template_matches_supported_fields(self):
        example = tv.load_json(tv.ROOT / "examples" / "acceptance.example.json")
        self.assertEqual(example, dict.fromkeys(device.FUNCTIONAL_TESTS, "NOT TESTED"))

    def test_full_audit_end_to_end_with_mocked_adb(self):
        args = tv.parser().parse_args(["full-audit", "--serial", "synthetic", "--stdout",
                                       "--samples", "1", "--interval", "0.25"])
        adb = MagicMock()
        adb.run.return_value = "device"
        spec = tv.device_spec()
        adb.identity.return_value = {key: spec[key] for key in tv.PROPERTIES}
        adb.animation.return_value = "0.5"
        adb.shell.side_effect = report.CommandError("permission denied")
        adb.packages.side_effect = report.CommandError("permission denied")
        with contextlib.redirect_stdout(io.StringIO()) as stdout:
            self.assertEqual(report.audit_command(adb, args, tv), 0)
        data = json.loads(stdout.getvalue())
        self.assertEqual(data["checks"]["log_crash"]["status"], "UNAVAILABLE")
        self.assertIsNone(data["checks"]["log_crash"]["data"])
        self.assertEqual(data["checks"]["owner_profile"]["status"], "UNKNOWN")
        self.assertEqual(data["functional_acceptance"]["chromecast"], "NOT TESTED")
        self.assertNotIn("synthetic", stdout.getvalue())
        self.assertFalse(any(re.search(r"\b(?:put|disable-user|reboot)\b", " ".join(call.args))
                             for call in adb.shell.call_args_list))


class ImportedEvidenceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.spec = tv.device_spec()
        self.entry = {"effective": "enabled", "override": 0, "version_code": 1}

    def capture(self, items):
        return {
            "schema_version": 1, "kind": "tv-audit", "toolkit_version": report.version, "captured_at": tv.utc(),
            "checks": {
                "identity": report.result("PASS", "fixture", {key: self.spec[key] for key in tv.PROPERTIES}),
                "packages": report.result("PASS", "fixture", complete_inventory(items)),
            },
            "functional_acceptance": {}, "provenance": {},
        }

    def file(self, filename, value):
        path = self.folder / filename
        path.write_text(json.dumps(value), encoding="utf-8")
        return path

    def compare_args(self, before, after, format):
        return tv.parser().parse_args(["compare-baseline", str(before), str(after), "--format", format, "--stdout"])

    def test_both_commands_omit_imported_names_and_untrusted_metadata_in_both_formats(self):
        secrets = ("private.example.test", "nas.home.arpa", "192.0.2.44", "2001:db8::44",
                   "fixture-token", "forged-device-capture", "untrusted-nested-data")
        items = dict.fromkeys(self.spec["protected"], self.entry)
        imported = self.capture({
            **items, secrets[0]: {**self.entry, "ignored": {secrets[2]: secrets[6]}}, secrets[1]: self.entry,
        })
        imported.update(provenance={"type": "captured", "source": secrets[5]},
                        differences={"new_packages": [*secrets]}, summary={"PASS": 1, secrets[2]: 4})
        imported["checks"]["packages"].update(source=secrets[3], reason="Bearer " + secrets[4])
        imported["checks"]["home"] = report.result("PASS", secrets[5], secrets[1])
        before = self.file("before.json", imported)
        clean = self.capture(items)
        after = self.file("after.json", clean)
        for format in ("json", "markdown"):
            commands = (
                (report.comparison_command, (self.compare_args(before, after, format), tv)),
                (report.comparison_command, (self.compare_args(after, before, format), tv)),
                (report.audit_command, (None, tv.parser().parse_args([
                    "full-audit", "--serial", "synthetic", "--baseline", str(before), "--format", format, "--stdout",
                ]), tv)),
            )
            for command, args in commands:
                output = io.StringIO()
                live = self.capture(items)
                live["checks"]["protected_packages"] = report.result("PASS", "live fixture")
                with patch.object(device, "collect", return_value=live), contextlib.redirect_stdout(output):
                    self.assertEqual(command(*args), 0)
                for value in secrets:
                    self.assertNotIn(value, output.getvalue())
                self.assertIn("package-1", output.getvalue())
        self.assertEqual(report.compare(imported, clean)["package_comparison"]["data"]["removed"], 2)

    def test_rejects_malformed_or_contradictory_inventory_and_duplicate_keys(self):
        for key in ("192.0.2.44", "2001:db8::44", "com.example.x/override", "example.invalid\nextra"):
            source = self.file("invalid.json", self.capture({key: self.entry}))
            with self.assertRaisesRegex(ValueError, "Malformed package inventory"):
                report.read_report(source)
        for counts in ({"installed": True, "enabled": 1, "disabled": 0},
                       {"installed": 2, "enabled": 2, "disabled": 0},
                       {"installed": 1, "enabled": 0, "disabled": 1}):
            snapshot = self.capture({"com.example.app": self.entry})
            snapshot["checks"]["packages"]["data"]["counts"] = counts
            with self.assertRaises(ValueError):
                report.read_report(self.file("invalid.json", snapshot))
        snapshot = self.capture({"com.example.app": {**self.entry, "override": 3}})
        with self.assertRaisesRegex(ValueError, "Invalid package state"):
            report.read_report(self.file("invalid.json", snapshot))
        snapshot = self.capture({"com.example.app": self.entry})
        self.file("duplicate.json", snapshot).write_text(
            json.dumps(snapshot).replace('"schema_version": 1', '"schema_version": 1, "schema_version": 1'),
            encoding="utf-8",
        )
        with self.assertRaises(ValueError):
            report.read_report(self.folder / "duplicate.json")

    def test_policy_is_recomputed_and_propagates_failure_despite_summary(self):
        protected = dict.fromkeys(self.spec["protected"], self.entry)
        cases = [
            (protected, {}, "PASS"),
            ({k: v for k, v in protected.items() if k != "com.android.vending"}, {}, "FAIL"),
            ({**protected, "com.android.vending": {**self.entry, "effective": "disabled", "override": 3}}, {}, "FAIL"),
            ({**protected, "com.duokan.factorytest": {**self.entry, "effective": "disabled", "override": 3}},
             {"historical_exceptions": ["com.duokan.factorytest"]}, "WARN"),
            (protected, {"missing": ["com.android.vending"]}, "FAIL"),
        ]
        before = self.file("before.json", self.capture(protected))
        for items, claim, expected in cases:
            after = self.capture(items)
            if expected != "WARN":
                after["checks"]["protected_packages"] = report.result("PASS", "fixture", claim)
            after["summary"] = {"PASS": 999, "FAIL": 0}
            with contextlib.redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(report.comparison_command(
                    self.compare_args(before, self.file("after.json", after), "json"), tv), int(expected == "FAIL"))
            saved = json.loads(stdout.getvalue())
            self.assertEqual(saved["checks"]["protected_packages"]["status"], expected)
            self.assertEqual(saved["summary"]["FAIL"] != 0, expected == "FAIL")

    def test_other_firmware_does_not_hide_contradictory_claims(self):
        snapshot = self.capture(dict.fromkeys(self.spec["protected"], self.entry))
        before = self.file("before.json", snapshot)
        snapshot["checks"]["identity"]["data"]["firmware"] = "TEST1.1"
        snapshot["checks"]["protected_packages"] = report.result(
            "PASS", "fixture", {"missing": ["com.android.vending"]})
        self.assertEqual(report.imported_policy(snapshot)["status"], "FAIL")
        after = self.file("after.json", snapshot)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(report.comparison_command(self.compare_args(before, after, "json"), tv), 1)
        self.assertEqual(json.loads(out.getvalue())["summary"]["FAIL"], 1)
        snapshot["checks"]["protected_packages"] = report.result(
            "WARN", "fixture", {"historical_exceptions": ["com.duokan.factorytest"]})
        self.assertEqual(report.imported_policy(snapshot)["status"], "FAIL")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(report.comparison_command(self.compare_args(
                self.file("contradiction.json", snapshot), before, "json"), tv), 1)
        self.assertEqual(json.loads(out.getvalue())["checks"]["baseline_protected_packages"]["status"], "FAIL")

    def test_partial_policy_is_unknown_and_cannot_override_live_policy(self):
        data = self.capture({"com.duokan.factorytest": {**self.entry, "effective": "disabled", "override": 3}})
        packages = data["checks"]["packages"]["data"]
        packages["known_items"] = packages.pop("items")
        data["checks"]["protected_packages"] = report.result("PASS", "fixture", {})
        self.assertEqual(report.imported_policy(data)["status"], "UNKNOWN")
        self.assertEqual(report.imported_policy(data)["data"]["historical_exceptions"], ["com.duokan.factorytest"])
        args = tv.parser().parse_args(["full-audit", "--serial", "synthetic", "--stdout",
                                      "--baseline", str(self.file("partial.json", data))])
        for status in ("FAIL", "PASS"):
            live = self.capture(dict.fromkeys(self.spec["protected"], self.entry))
            live["checks"]["protected_packages"] = report.result(status, "live fixture",
                {"missing": ["com.android.vending"] if status == "FAIL" else []})
            with patch.object(device, "collect", return_value=live), contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(report.audit_command(None, args, tv), int(status == "FAIL"))
            saved = json.loads(out.getvalue())
            self.assertEqual(saved["differences"]["protected_packages"]["status"], status)

    def test_faulty_baseline_is_reported_without_overriding_fresh_live_policy(self):
        baseline = self.capture(dict.fromkeys(self.spec["protected"], self.entry))
        baseline["checks"]["protected_packages"] = report.result(
            "PASS", "forged", {"missing": ["com.android.vending"]})
        args = tv.parser().parse_args(["full-audit", "--serial", "synthetic", "--stdout",
                                      "--baseline", str(self.file("contradiction.json", baseline))])
        live = self.capture(dict.fromkeys(self.spec["protected"], self.entry))
        live["checks"]["protected_packages"] = report.result("PASS", "live fixture")
        with patch.object(device, "collect", return_value=live), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(report.audit_command(None, args, tv), 1)
        saved = json.loads(out.getvalue())
        self.assertEqual(saved["checks"]["protected_packages"]["status"], "PASS")
        self.assertEqual(saved["differences"]["protected_packages"]["status"], "PASS")
        self.assertEqual(saved["differences"]["baseline_protected_packages"]["status"], "FAIL")
        self.assertEqual(saved["summary"]["FAIL"], 0)
        self.assertEqual(saved["comparison_summary"]["FAIL"], 1)

    def test_manual_acceptance_rejects_duplicate_keys_and_unexpected_values_before_adb(self):
        for invalid in ('{"home":"PASS","home":"FAIL"}', '{"home":{"status":"PASS"}}', '{"hostname":"PASS"}'):
            acceptance = self.folder / "manual.json"
            acceptance.write_text(invalid, encoding="utf-8")
            args = tv.parser().parse_args(["full-audit", "--serial", "synthetic", "--acceptance", str(acceptance)])
            adb = MagicMock()
            with self.assertRaises(ValueError):
                device.collect(adb, args, tv)
            adb.pin_transport.assert_not_called()


class PrivateOutputTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def test_default_report_and_explicit_snapshot_share_private_storage(self):
        args = tv.parser().parse_args(["full-audit", "--serial", "synthetic"])
        with patch.object(report, "private_home", return_value=self.folder), contextlib.redirect_stdout(io.StringIO()):
            report.publish({"kind": "tv-audit", "checks": {}}, args, tv)
        private = self.folder / ".xiaomi-tv-audits"
        exports = list(private.glob("tv-audit-*.json"))
        self.assertEqual(len(exports), 1)
        snapshot = private / "snapshot"
        self.assertEqual(tv.write_snapshot(snapshot, {"fixture": 1}), tv.verify_snapshot(snapshot)[0])
        with self.assertRaises(FileExistsError):
            tv.write_snapshot(snapshot, {"fixture": 2})
        self.assertEqual(tv.verify_snapshot(snapshot)[1], {"fixture": 1})
        args.output = exports[0]
        with self.assertRaises(FileExistsError):
            report.publish({"checks": {}}, args, tv)

    def test_git_worktree_marker_and_ancestral_link_are_rejected(self):
        worktree = self.folder / "worktree"
        worktree.mkdir()
        (worktree / ".git").write_text("gitdir: synthetic", encoding="utf-8")
        nested = worktree / "nested"
        nested.mkdir()
        args = tv.parser().parse_args(["full-audit", "--serial", "synthetic", "--output", str(nested / "audit.json")])
        with self.assertRaisesRegex(ValueError, "Git working trees"):
            report.publish({"checks": {}}, args, tv)
        self.assertFalse(args.output.exists())
        dest = private_fixture(self.folder)
        link = self.folder / "link"
        if os.name == "nt":
            creation = subprocess.run(["pwsh.exe", "-NoProfile", "-NonInteractive", "-Command",
                                       'New-Item -ItemType Junction -Path $env:TV_TEST_LINK -Target $env:TV_TEST_TARGET'
                                       ' -ErrorAction Stop | Out-Null'],
                                      env={**os.environ, "TV_TEST_LINK": str(link), "TV_TEST_TARGET": str(dest)},
                                      capture_output=True, timeout=15, check=True)
            self.assertEqual(creation.returncode, 0)
        else:
            link.symlink_to(dest, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "symlinks, junctions"):
            tv.write_snapshot(link / "snapshot", {})
        self.assertFalse((dest / "snapshot").exists())

    @unittest.skipUnless(os.name == "nt", "native Windows ACL")
    def test_windows_denies_shared_inherited_acl_and_verification_failures(self):
        shared = private_fixture(self.folder)
        child = shared / "child"
        child.mkdir()
        script = """
$ErrorActionPreference = 'Stop'
$dir = [IO.DirectoryInfo]::new($env:TV_TEST_SHARED)
$acl = [IO.FileSystemAclExtensions]::GetAccessControl($dir)
$everyone = [Security.Principal.SecurityIdentifier]::new('S-1-1-0')
$rule = [Security.AccessControl.FileSystemAccessRule]::new(
    $everyone, 'ReadAndExecute', 'ContainerInherit,ObjectInherit', 'None', 'Allow')
$acl.AddAccessRule($rule)
[IO.FileSystemAclExtensions]::SetAccessControl($dir, $acl)
"""
        subprocess.run(["pwsh.exe", "-NoProfile", "-NonInteractive", "-Command", script],
                       env={**os.environ, "TV_TEST_SHARED": str(shared)}, capture_output=True, timeout=15, check=True)
        for folder in (shared, child):
            args = tv.parser().parse_args(["full-audit", "--serial", "synthetic", "--output", str(folder / "bad.json")])
            with self.assertRaisesRegex(ValueError, "ACL"):
                report.publish({"checks": {}}, args, tv)
            self.assertFalse(args.output.exists())
        with patch.object(storage.subprocess, "run", side_effect=FileNotFoundError("fixture")):
            with self.assertRaisesRegex(ValueError, "PowerShell"):
                storage.check_windows_acl(shared)


if __name__ == "__main__":
    unittest.main()
