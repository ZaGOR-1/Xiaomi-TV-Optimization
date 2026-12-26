"""Read-only Android performance probes and parsers."""

import re
import statistics
import time
from collections import Counter

from audit_report import probe, result


def cpu_counters(text):
    words = text.split()
    if words[:1] != ["cpu"] or len(words) < 9 or not all(x.isdecimal() for x in words[1:9]):
        raise ValueError("Invalid CPU counters")
    return tuple(map(int, words[1:9]))


def cpu_delta(before, after):
    delta = [end - start for start, end in zip(before, after)]
    total = sum(delta)
    if len(delta) != 8 or total <= 0 or min(delta) < 0:
        raise ValueError("CPU counter reset or invalid sample")
    return {"busy_pct": 100 * (total - delta[3] - delta[4]) / total,
            "iowait_pct": 100 * delta[4] / total}


def sample_cpu(shell, count, interval):
    windows = []
    for _ in range(count):
        first = cpu_counters(shell("head", "-n", "1", "/proc/stat"))
        time.sleep(interval)
        second = cpu_counters(shell("head", "-n", "1", "/proc/stat"))
        windows.append(cpu_delta(first, second))
    return {
        "sample_interval_seconds": interval,
        "samples": [{key: round(value, 2) for key, value in x.items()} for x in windows],
        **{
            key: {label: round(fn([x[key] for x in windows]), 2)
                  for label, fn in (("mean", statistics.mean), ("median", statistics.median),
                                    ("min", min), ("max", max))}
            for key in ("busy_pct", "iowait_pct")
        },
    }


def memory(text):
    rows = dict(re.findall(r"^(MemTotal|MemAvailable|SwapTotal|SwapFree):\s+(\d+)\s+kB$", text, re.M))
    values = {key: int(value) for key, value in rows.items()}
    if not 0 <= values["MemAvailable"] <= values["MemTotal"] or not (
        0 <= values["SwapFree"] <= values["SwapTotal"]
    ):
        raise ValueError("Invalid memory counters")
    return {"total_kib": values["MemTotal"], "available_kib": values["MemAvailable"],
            "swap_total_kib": values["SwapTotal"],
            "swap_used_kib": values["SwapTotal"] - values["SwapFree"]}


def zram(text):
    fields = text.split()
    if len(fields) < 4 or not all(value.isdecimal() for value in fields[:4]):
        raise ValueError("Invalid ZRAM counters")
    capacity, logical, compressed, physical = map(int, fields[:4])
    return {"capacity_bytes": capacity, "logical_bytes": logical, "compressed_bytes": compressed,
            "physical_bytes": physical, "compression_ratio": round(logical / compressed, 3)
            if compressed else None, "logical_to_physical_ratio": round(logical / physical, 3)
            if physical else None}


def tasks(text):
    rows = text.splitlines()
    if not rows or rows[0].split() not in (["PID", "VSZ", "STAT", "ARGS"],
                                          ["PID", "TID", "VSZ", "STAT", "ARGS"]):
        raise ValueError("Unrecognized ps columns")
    threads = "TID" in rows[0].split()
    counts = Counter()
    seen = set()
    for row in rows[1:]:
        words = row.split(maxsplit=4 if threads else 3)
        if len(words) != (5 if threads else 4):
            raise ValueError("Invalid ps row")
        ids, vsz, state = words[:-3], words[-3], words[-2]
        if not all(x.isdecimal() for x in [*ids, vsz]):
            raise ValueError("Invalid ps row")
        task = tuple(ids)
        if task in seen or not re.fullmatch(r"[RSDZTXtIWKP][\w<+NLs-]*", state):
            raise ValueError("Invalid ps state")
        seen.add(task)
        counts["total"] += 1
        if state.startswith("D"):
            counts["d_state"] += 1
            if int(vsz) > 0:
                counts["d_userspace"] += 1
            elif re.fullmatch(r"\[[^\]]+\]", words[-1]):
                counts["d_kernel_like"] += 1
            else:
                counts["d_unclassified"] += 1
    if not seen:
        raise ValueError("Empty ps table")
    return {key: counts[key] for key in ("total", "d_state", "d_userspace",
                                        "d_kernel_like", "d_unclassified")}


def thermal(text):
    status = re.search(r"(?im)^\s*(?:Current\s+)?Thermal Status\s*:\s*(\d+)\s*$", text)
    cpu = re.findall(r"Temperature\{mValue=(-?\d+(?:\.\d+)?),\s*mType=0[,}]", text)
    if status is None and not cpu:
        return None
    return {"status": int(status[1]) if status else None, "cpu_max_c": max(map(float, cpu)) if cpu else None}


def pss(text):
    totals = re.findall(r"(?m)^\s*TOTAL PSS:\s*(\d+)\b", text)
    if not totals:
        totals = re.findall(r"(?m)^\s*TOTAL\s+(\d+)\s+\d+", text)
    return [int(value) for value in totals] or None


def load(text):
    fields = text.split()
    if len(fields) < 3 or not all(re.fullmatch(r"\d+(?:\.\d+)?", x) for x in fields[:3]):
        raise ValueError("Invalid load average")
    return dict(zip(("one_minute", "five_minutes", "fifteen_minutes"), map(float, fields[:3])))


def storage(text):
    rows = text.splitlines()
    if len(rows) != 2 or "Available" not in rows[0]:
        raise ValueError("Unrecognized df output")
    _, total, used, available, *_ = rows[1].split()
    return {"total_kib": int(total), "used_kib": int(used), "available_kib": int(available)}


def number(text):
    return int(text) if text.isdecimal() else None


def frequency(shell):
    online = shell("cat", "/sys/devices/system/cpu/online")
    if not re.fullmatch(r"\d+(?:-\d+)?(?:,\d+(?:-\d+)?)*", online):
        raise ValueError("Unrecognized online CPU list")
    cores = set()
    for item in online.split(","):
        bounds = list(map(int, item.split("-")))
        if not 0 <= bounds[0] <= bounds[-1] < 256:
            raise ValueError("Invalid CPU range")
        cores.update(range(bounds[0], bounds[-1] + 1))
    values = {"online_count": len(cores)}
    for key in ("cpuinfo_max_freq", "scaling_cur_freq", "scaling_governor"):
        path = f"/sys/devices/system/cpu/cpu0/cpufreq/{key}"
        values[key] = probe(path, lambda: cpu_policy(shell("cat", path), key))
    return values


def cpu_policy(text, key):
    if key != "scaling_governor":
        return number(text)
    return text if text in {"ondemand", "interactive", "performance", "powersave", "conservative",
                            "schedutil", "userspace"} else None


def pressure(text):
    values = {}
    for name, some, medium, long, total in re.findall(
        r"(?m)^(some|full) avg10=(\d+(?:\.\d+)?) avg60=(\d+(?:\.\d+)?) "
        r"avg300=(\d+(?:\.\d+)?) total=(\d+)$", text
    ):
        values[name] = {"avg10": float(some), "avg60": float(medium), "avg300": float(long),
                        "total_us": int(total)}
    if text and len(values) != len(text.splitlines()):
        raise ValueError("Unrecognized or duplicate pressure rows")
    return values or None


def swap_devices(text):
    lines = text.splitlines()
    if not lines or lines[0].split() != ["Filename", "Type", "Size", "Used", "Priority"]:
        return None
    rows = [line.split() for line in lines[1:]]
    if any(len(row) != 5 or not (row[2].isdecimal() and row[3].isdecimal()) for row in rows):
        raise ValueError("Unrecognized swap counters")
    return {"devices": len(rows), "total_kib": sum(int(row[2]) for row in rows),
            "used_kib": sum(int(row[3]) for row in rows)}


def collect(shell, count, interval):
    checks = {
        "cpu": probe("/proc/stat", lambda: sample_cpu(shell, count, interval)),
        "cpu_policy": probe("CPU sysfs, CPU0 policy", lambda: frequency(shell)),

        "swap_devices": probe("/proc/swaps", lambda: swap_devices(shell("cat", "/proc/swaps"))),
        "load": probe("/proc/loadavg", lambda: load(shell("cat", "/proc/loadavg"))),
        "memory": probe("/proc/meminfo", lambda: memory(shell("cat", "/proc/meminfo"))),
        "zram": probe("zram0 sysfs", lambda: zram(shell("cat", "/sys/block/zram0/disksize",
                                                     "/sys/block/zram0/mm_stat"))),
        "zram_algorithm": probe("zram0 comp_algorithm", lambda: zram_algorithm(shell(
            "cat", "/sys/block/zram0/comp_algorithm"))),
        "storage": probe("df /data", lambda: storage(shell("df", "-k", "/data"))),
        "thermal": probe("dumpsys thermalservice", lambda: thermal(shell("dumpsys", "thermalservice"))),
        "processes": probe("ps", lambda: tasks(shell("ps", "-A", "-o", "PID,VSZ,STAT,ARGS"))),
        "threads": probe("ps -T", lambda: tasks(shell("ps", "-AT", "-o", "PID,TID,VSZ,STAT,ARGS"))),
    }
    for resource in ("cpu", "memory", "io"):
        path = f"/proc/pressure/{resource}"
        checks[f"{resource}_pressure"] = probe(path, lambda: pressure(shell("cat", path)))
    checks["pss"] = result("PASS", "dumpsys meminfo (KiB)", {
        package: probe("dumpsys meminfo", lambda: pss(shell("dumpsys", "meminfo", package)))
        for package in ("com.google.android.apps.tv.launcherx", "com.google.android.gms")
    })
    for name in ("cpu_policy", "pss"):
        row = checks[name]
        if row["status"] == "PASS" and any(isinstance(value, dict) and value["status"] != "PASS"
                                          for value in row["data"].values()):
            row["status"] = "WARN"
    return checks


def zram_algorithm(text):
    names = re.findall(r"\[(mzc_hybrid|lzo|lzo-rle|lz4|lz4hc|zstd|deflate|842)\]", text)
    if len(names) == 1:
        return names[0]
    if text in {"mzc_hybrid", "lzo", "lzo-rle", "lz4", "lz4hc", "zstd", "deflate", "842"}:
        return text
    return None
