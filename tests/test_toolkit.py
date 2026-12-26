"""Synthetic ADB state machine and CLI safety regression tests."""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import tv_toolkit as tv  # noqa: E402


APP = "com.netflix.ninja"
KEY = "animator_duration_scale"
SERIAL = "192.0.2.10:5555"
HARDWARE_ID = "synthetic-device-a"
FW = "RTM5.220609.003.1300"


class FakeAdb:
    def __init__(self):
        self.installed = {APP: 0, "com.android.vending": 1}
        self.settings = {}
        self.writes = []
        self.firmware = FW
        self.hardware_id = HARDWARE_ID
        self.failure = None
        self.noop = False
        self.transport = "device"
        self.transport_id = "7"
        self.package_dump = None
        self.effective_disabled = set()
        self.diagnostic_results = {}

    def run(self, argv, **kwargs):
        assert argv[0] == "adb" and kwargs["timeout"] == 15
        assert "shell" not in kwargs
        args = argv[3:]
        if argv[1] == "-t" and argv[2] != self.transport_id:
            return subprocess.CompletedProcess(argv, 1, "", "transport not found")
        assert argv[1:3] in (["-s", SERIAL], ["-t", self.transport_id])
        if args == ["devices", "-l"]:
            return subprocess.CompletedProcess(
                argv, 0, f"List of devices attached\n{SERIAL} {self.transport} transport_id:{self.transport_id}\n", "",
            )
        if args == ["get-serialno"]:
            return subprocess.CompletedProcess(argv, 0, SERIAL, "")
        if args == ["get-state"]:
            return subprocess.CompletedProcess(argv, 0, self.transport, "")
        assert args[0] == "shell"
        args = args[1:]
        result = self.shell(args, argv)
        return subprocess.CompletedProcess(argv, 0, result, "")

    def shell(self, args, argv):
        if tuple(args) in self.diagnostic_results:
            return self.diagnostic_results[tuple(args)]
        if args[0] == "getprop":
            props = {
                "ro.product.model": "MiTV-MOOR2", "ro.product.device": "venom",
                "ro.product.name": "flipped", "ro.build.display.id": self.firmware,
                "ro.build.version.sdk": "30", "ro.serialno": self.hardware_id,
            }
            return props[args[1]]
        if args[:3] == ["pm", "list", "packages"]:
            flag = args[-1]
            disabled = self.effective_disabled | {name for name, value in self.installed.items() if value >= 2}
            return "\n".join(f"package:{name}" for name, value in self.installed.items()
                             if flag == "0" or (flag == "-d" and name in disabled)
                             or (flag == "-e" and name not in disabled))
        if args[:2] == ["dumpsys", "package"]:
            name = args[-1]
            return self.package_dump or (
                f"Packages:\n  Package [{name}] (abc):\n"
                f"    User 0: ceDataInode=0 installed=true hidden=false enabled={self.installed[name]}"
            )
        if args[:2] == ["settings", "get"]:
            return self.settings.get(args[-1], "null")
        if args == ["settings", "list", "global"]:
            return "\n".join(f"{key}={value}" for key, value in self.settings.items())
        assert argv[1] == "-t", "Writes must use the pinned transport"
        self.writes.append(tuple(args))
        if not self.noop:
            if args[0] == "pm":
                states = {"default-state": 0, "enable": 1, "disable-user": 3}
                self.installed[args[-1]] = states[args[1]]
            elif args[1] == "delete":
                self.settings.pop(args[-1], None)
            else:
                self.settings[args[-2]] = args[-1]
        if self.failure:
            raise self.failure(argv)
        return ""


class ToolkitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name)
        self.fake = FakeAdb()
        real_run = tv.subprocess.run

        def run(argv, **kwargs):
            if argv[0] == "pwsh.exe":
                return real_run(argv, **kwargs)
            return self.fake.run(argv, **kwargs)

        replacement = patch.object(tv.subprocess, "run", side_effect=run)
        replacement.start()
        self.addCleanup(replacement.stop)
        e = patch.dict(os.environ, {"HOME": str(self.directory)})
        e.start()
        self.addCleanup(e.stop)
        self.journal = self.directory / "journal"

    def cli(self, *args, expected=0):
        out, err = io.StringIO(), io.StringIO()
        with patch.object(sys, "argv", ["tv_toolkit.py", *map(str, args)]):
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                result = tv.main()
        self.assertEqual(result, expected, err.getvalue())
        return out.getvalue(), err.getvalue()

    def change(self, *extra, package=APP, expected=0):
        return self.cli("change", "balanced", "--serial", SERIAL, "--package",
                        package, "--journal", self.journal, *extra, expected=expected)

    def rollback(self, *extra, expected=0):
        return self.cli("rollback", "--serial", SERIAL, self.journal, *extra, expected=expected)

    def test_dry_run_reads_without_write_or_journal(self):
        out, _ = self.change()
        self.assertIn("Dry run", out)
        self.assertEqual(self.fake.writes, [])
        self.assertFalse(self.journal.exists())

    def test_deep_audit_omits_kernel_bodies_and_redacts_account_diagnostics(self):
        account = "demo" + "@" + "example.invalid"
        encoded = "demo%40example.invalid"
        diagnostic = {
            tv.DEEP["kernel-recent"]: "kernel: opaque-private-value",
            tv.DEEP["thermal"]: f"Temperature CPU: 50.0\nSource {account}\nSource {encoded}",
            tv.DEEP["launcher-pss"]: "PSS 123456 KiB\nAccount {name=opaque-account}",
            tv.DEEP["process-states"]: "PID STAT\n123 S",
        }
        self.fake.diagnostic_results = {command: "sample" for command in tv.DEEP.values()}
        self.fake.diagnostic_results.update(diagnostic)
        output, errors = self.cli("deep-audit", "--serial", SERIAL)
        for private_value in (account, encoded, "opaque-private-value", "opaque-account"):
            self.assertNotIn(private_value, output + errors)
        for public_value in ("Temperature CPU: 50.0", "PSS 123456 KiB", "123 S", "1 lines"):
            self.assertIn(public_value, output)
        self.assertEqual(self.fake.writes, [])

    def test_network_diagnostics_omit_addresses_and_resolver_hostname(self):
        self.fake.diagnostic_results = {
            tv.NETWORK["private-dns-mode"]: "hostname",
            tv.NETWORK["private-dns-specifier"]: "resolver.example.invalid",
            tv.NETWORK["network-services"]: "dnsresolver",
            tv.NETWORK["ipv4-route"]: "default via 192.0.2.1 dev wlan0",
            tv.NETWORK["ipv6-route"]: "default via 2001:db8::1 dev wlan0",
        }
        output, errors = self.cli("network", "--serial", SERIAL)
        for private_value in ("resolver.example.invalid", "192.0.2.1", "2001:db8::1", "wlan0"):
            self.assertNotIn(private_value, output + errors)
        self.assertEqual(output.count("Default route: present"), 2)
        self.assertIn("hostname omitted", output)
        self.assertEqual(self.fake.writes, [])

    def test_diagnostics_strip_escape_sequences_and_sensitive_fields(self):
        raw = "\x1b[31mValue: 123\x1b[0m\nSSID=synthetic-name\npeer 00:11:22:33:44:55"
        self.assertEqual(tv.sanitize_diagnostic(raw),
                         "Value: 123\n[redacted diagnostic line]\npeer [redacted MAC]")

    def test_invalid_package_and_shell_injection_never_write(self):
        for value in ("bad", "com.example/Component", "com.example.app; id",
                      "com.example.$(id)", "com.example.app\nwhoami"):
            with self.subTest(value=value):
                self.change("--apply", package=value, expected=1)
        with patch.object(tv.subprocess, "run") as run:
            self.cli("connectivity", "--serial", "device; id", expected=1)
            run.assert_not_called()
        self.assertEqual(self.fake.writes, [])

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux write journal")
    def test_linux_apply_rejects_invalid_inputs_before_journaling(self):
        self.fake.firmware = "MISMATCH"
        self.change("--apply", expected=1)
        self.fake.firmware = FW
        self.change("--apply", package="com.android.vending", expected=1)
        self.fake.package_dump = f"Hidden system packages:\n  Package [{APP}] (old):\n"
        self.change("--apply", expected=1)
        self.fake.package_dump = None
        self.fake.installed.pop(APP)
        self.change("--apply", expected=1)
        self.fake.settings[KEY] = "null"
        self.cli("change", "conservative", "--serial", SERIAL, "--animation", KEY, "--apply",
                 "--journal", self.journal, expected=1)
        self.assertFalse(self.journal.exists())
        self.assertEqual(self.fake.writes, [])

    def test_firmware_mismatch(self):
        self.fake.firmware = "INCOMPATIBLE"
        _, err = self.change(expected=1)
        self.assertIn("firmware mismatch", err)
        self.assertFalse(self.journal.exists())
        self.assertEqual(self.fake.writes, [])

    def test_missing_package(self):
        del self.fake.installed[APP]
        _, err = self.change(expected=1)
        self.assertIn("unavailable", err)
        self.assertEqual(self.fake.writes, [])

    def test_protected_and_unreviewed_packages(self):
        _, err = self.change(package="com.android.vending", expected=1)
        self.assertIn("Protected package", err)
        _, err = self.change(package="com.example.other", expected=1)
        self.assertIn("write allowlist", err)
        self.assertEqual(self.fake.writes, [])

    def test_owner_and_experimental_profiles_never_write(self):
        for name in ("owner-baseline", "experimental"):
            self.cli("change", name, "--serial", SERIAL, "--package", APP,
                     "--apply", "--journal", self.journal, expected=1)
        self.assertEqual(self.fake.writes, [])

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux write journal")
    def test_failure_after_mutation_leaves_recoverable_journal(self):
        self.fake.failure = lambda argv: subprocess.TimeoutExpired(argv, 15)
        self.change("--apply", expected=1)
        self.assertEqual(self.fake.installed[APP], 3)
        self.assertTrue((self.journal / "attempted.json").is_file())
        self.assertFalse((self.journal / "applied.json").exists())
        self.assertEqual(len(self.fake.writes), 1)
        self.fake.failure = None
        self.rollback()
        self.assertEqual(len(self.fake.writes), 1)
        self.rollback("--apply")
        self.assertEqual(self.fake.installed[APP], 0)
        self.assertIn("default-state", self.fake.writes[-1])

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux write journal")
    def test_verified_apply_and_restore_explicit_enable(self):
        self.fake.installed[APP] = 1
        self.change("--apply")
        self.assertTrue((self.journal / "applied.json").is_file())
        self.assertEqual(self.fake.installed[APP], 3)
        self.rollback("--apply")
        self.assertEqual(self.fake.installed[APP], 1)
        self.assertIn("enable", self.fake.writes[-1])
        self.rollback("--apply", expected=1)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux write journal")
    def test_failed_readback_cannot_claim_success(self):
        self.fake.noop = True
        self.change("--apply", expected=1)
        self.assertFalse((self.journal / "applied.json").exists())
        self.assertEqual(len(self.fake.writes), 1)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux write journal")
    def test_declines_preexisting_disabled_package(self):
        for state in (2, 3, 4):
            self.fake.installed[APP] = state
            self.change("--apply", expected=0 if state == 3 else 1)
        self.assertFalse(self.journal.exists())
        self.assertFalse(self.fake.writes)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux write journal")
    def test_rollback_refuses_drift_and_other_device(self):
        self.change("--apply")
        self.fake.hardware_id = "synthetic-device-b"
        self.rollback("--apply", expected=1)
        self.fake.hardware_id = HARDWARE_ID
        self.fake.installed[APP] = 4
        self.rollback("--apply", expected=1)
        self.assertEqual(len(self.fake.writes), 1)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux write journal")
    def test_animation_restores_missing_setting_by_deleting(self):
        self.cli("change", "conservative", "--serial", SERIAL, "--animation", KEY,
                 "--apply", "--journal", self.journal)
        self.assertEqual(self.fake.settings[KEY], "0.5")
        self.rollback("--apply")
        self.assertNotIn(KEY, self.fake.settings)
        self.assertEqual(self.fake.writes[-1], ("settings", "delete", "global", KEY))

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux write journal")
    def test_animation_restores_original_numeric_text(self):
        self.fake.settings[KEY] = "1.0"
        self.cli("change", "conservative", "--serial", SERIAL, "--animation", KEY,
                 "--apply", "--journal", self.journal)
        self.rollback("--apply")
        self.assertEqual(self.fake.settings[KEY], "1.0")

    def test_snapshot_verification_and_tamper(self):
        snapshot = self.directory / "baseline"
        self.cli("snapshot", "--serial", SERIAL, snapshot)
        self.cli("verify-snapshot", snapshot)
        data = snapshot / "baseline.json"
        saved = json.loads(data.read_text())
        saved["installed"] = []
        data.write_text(json.dumps(saved))
        self.cli("verify-snapshot", snapshot, expected=1)
        self.assertEqual(self.fake.writes, [])

    def test_existing_snapshot_directory_refuses_overwrite(self):
        self.journal.mkdir()
        self.change("--apply", expected=1)
        self.assertEqual(self.fake.writes, [])

    def test_missing_serial_and_offline_transport(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as error:
                tv.parser().parse_args(["inventory"])
        self.assertEqual(error.exception.code, 2)
        self.fake.transport = "offline"
        self.cli("connectivity", "--serial", SERIAL, expected=1)
        self.assertFalse(self.fake.writes)

    def test_shortened_apply_flag_is_rejected(self):
        parser = tv.parser()
        for args in (
            ["change", "balanced", "--package", APP],
            ["rollback", str(self.journal)],
        ):
            with self.subTest(command=args[0]), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as error:
                    parser.parse_args([*args, "--serial", SERIAL, "--app"])
                self.assertEqual(error.exception.code, 2)
        self.assertFalse(self.fake.writes)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux write journal")
    def test_transport_replacement_does_not_redirect_write(self):
        real_sync = tv.sync_dir

        def replace_transport(path):
            real_sync(path)
            if (path / "attempted.json").exists():
                self.fake.transport_id = "8"

        with patch.object(tv, "sync_dir", side_effect=replace_transport):
            self.change("--apply", expected=1)
        self.assertFalse(self.fake.writes)
        self.assertFalse((self.journal / "applied.json").exists())

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux write journal")
    def test_backup_sync_failure_prevents_write(self):
        with patch.object(tv.os, "fsync", side_effect=OSError("simulated backup failure")):
            self.change("--apply", expected=1)
        self.assertFalse(self.fake.writes)
        self.assertFalse((self.journal / "attempted.json").exists())

    def test_hidden_system_copy_cannot_supply_active_package_state(self):
        self.fake.package_dump = (
            f"Packages:\n  Package [{APP}] (active):\n"
            "    User 0: installed=true\n"
            f"Hidden system packages:\n  Package [{APP}] (factory):\n"
            "    User 0: installed=true enabled=0\n"
        )
        _, err = self.change(expected=1)
        self.assertIn("Invalid explicit", err)
        self.assertFalse(self.fake.writes)

    def test_hidden_system_copy_does_not_hide_valid_active_state(self):
        self.fake.package_dump = (
            f"Packages:\n  Package [{APP}] (active):\n"
            "    User 0: installed=true enabled=1\n"
            f"Hidden system packages:\n  Package [{APP}] (factory):\n"
            "    User 0: installed=true enabled=0\n"
        )
        output, _ = self.change()
        self.assertIn("1 -> 3", output)
        self.assertFalse(self.fake.writes)

    def test_literal_null_animation_value_prevents_write(self):
        self.fake.settings[KEY] = "null"
        _, err = self.cli("change", "conservative", "--serial", SERIAL, "--animation", KEY,
                          "--journal", self.journal, expected=1)
        self.assertIn("setting is absent", err)
        self.assertFalse(self.fake.writes)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux write journal")
    def test_rollback_without_write_checks_effective_default_state(self):
        self.change("--apply")
        self.fake.installed[APP] = 0
        self.fake.effective_disabled.add(APP)
        self.rollback("--apply", expected=1)
        self.assertEqual(len(self.fake.writes), 1)
        self.assertFalse((self.journal / "restored.json").exists())

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux write journal")
    def test_interrupted_rollback_can_be_retried(self):
        self.change("--apply")
        real_link = tv.os.link

        def fail_restore_marker(source, path):
            if path.name == "restored.json":
                raise OSError("simulated completion marker failure")
            real_link(source, path)

        with patch.object(tv.os, "link", side_effect=fail_restore_marker):
            self.rollback("--apply", expected=1)
        self.assertEqual(self.fake.installed[APP], 0)
        self.assertFalse((self.journal / "restored.json").exists())
        self.rollback("--apply")
        self.assertEqual(len(self.fake.writes), 2)

    def test_experimental_cannot_report_verified(self):
        _, err = self.cli("verify-profile", "--serial", SERIAL, "experimental", expected=1)
        self.assertIn("no states to verify", err)
        self.assertFalse(self.fake.writes)


class ProfileTests(unittest.TestCase):
    def test_profile_name_is_checked_before_opening_files(self):
        with patch.object(tv, "load_json") as load:
            with self.assertRaisesRegex(ValueError, "Unknown profile"):
                tv.load_profile("../outside")
            load.assert_not_called()

    def test_repository_profiles(self):
        for profile in tv.PROFILES:
            tv.load_profile(profile)
        self.assertEqual(len(tv.load_profile("owner-baseline")["packages"]), 23)

    def test_profile_cannot_expand_write_targets(self):
        payload = {"mode": "selective", "packages": ["com.example.other"], "animations": {}}
        with patch.object(tv, "load_json", return_value=payload),                 patch.object(tv, "device_spec", return_value={"protected": []}):
            with self.assertRaisesRegex(ValueError, "Unreviewed selectable package"):
                tv.load_profile("balanced")


if __name__ == "__main__":
    unittest.main()
