# Optimization profiles

[Project home](../../README.md) · [English](../en/profiles.md) · [Українська](../uk/profiles.md)

All profiles describe MiTV-MOOR2 / RTM5.220609.003.1300 / Android 11 API 30. Check the [device specification](../../devices/mitv-moor2/device.json), [protected registry](protected-packages.md) and [fresh baseline](backup-restore.md) first. The package baseline comes from one owner. R04.1 observed the three 0.5 animation scales, and R07/R08 verified their persistence. The toolkit’s write and rollback paths are tested with mocks.

| Profile | Changes and preconditions | Risk and evidence | Verification and rollback |
| --- | --- | --- | --- |
| [Conservative](../../profiles/conservative.json) | Select one of three animation keys at 0.5. Confirm known original values. | Low. Earlier values recorded, later values owner-reported. | Read back each key, navigate UI, restore original value or absence from journal. |
| [Balanced](../../profiles/balanced.json) | Conservative plus one optional streaming app at a time. Confirm you do not use the service, OEM entry points or alternate household profiles that rely on it. | Low to medium. Disabled evidence exists for all four at the later owner checkpoint. Impact on integrations is uncertain. | Verify selected package state, smoke-test required media and stock HOME, restore exact override from journal. |
| [Owner Baseline](../../profiles/owner-baseline.json) | Describes 23 disabled packages and three scales. Compare only after confirming same firmware and use cases. | Mixed, including high-risk components. All 23 IDs and the three 0.5 scales verified through one restart. | Review differences with `verify-profile`. Treat each candidate individually and restore from new per-operation evidence. |
| [Experimental](../../profiles/experimental.json) | Apps Only Mode, telemetry attribution and vendor log cost are research candidates. Establish comparable measurements and a recovery path before any test. | Unknown. No write operations. | Record method, evidence and outcome in a separate research log. Document rollback before proposing an experiment. |

`preview PROFILE` runs offline. `verify-profile --serial "$TV_SERIAL" PROFILE` checks listed states only. Experimental has no expected states to verify. The CLI accepts exactly one package or animation per operation. Only Conservative and Balanced have an executable subset. See the [debloat guide](debloat-guide.md) and [recovery checklist](factory-reset-recovery.md).
