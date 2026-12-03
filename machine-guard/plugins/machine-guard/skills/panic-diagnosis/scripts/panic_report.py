#!/usr/bin/env python3
"""Summarise a macOS kernel panic report (panic-full-*.panic) to find its cause.

Usage: panic_report.py [PANIC_FILE] [--top 15] [--log] [--log-minutes 12]

Without PANIC_FILE the newest /Library/Logs/DiagnosticReports/panic-full-*.panic
is used. The report prints: panic string, boot/sleep/wake/panic times, the
compressor and swap line, the memory pages from the stackshot, the processes and
the coalitions (process groups launched by one app) using the most memory, and a
verdict. --log adds kernel memorystatus messages from the minutes before the
panic (slow: `log show` scans the unified log).

The verdict only says "memory exhaustion" when the report shows a clear sign of
it (compressor at its limit, or almost no free pages). Apple DTS warns against
assuming memory for every watchdog panic.

Origin: the 2026-12-02 watchdogd panic, caused by a cross-repo `git grep` that
filled the memory compressor of an 8 GB Mac.
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import json
import os
import re
import subprocess
import sys
from collections import defaultdict

DEFAULT_DIR = "/Library/Logs/DiagnosticReports"
EPOCH_RE = re.compile(r"^\s*(Boot|Sleep|Wake|Calendar)\s*:\s*(0x[0-9a-fA-F]+)", re.M)
COMPRESSOR_RE = re.compile(r"^Compressor Info:.*$", re.M)
LOG_PATTERNS = ("unhealthy", "compressor", "killing", "pcontrol", "no victim", "swap")


def newest_panic(directory: str = DEFAULT_DIR) -> str | None:
    files = glob.glob(os.path.join(directory, "panic-full-*.panic"))
    return max(files, key=os.path.getmtime) if files else None


def load_report(path: str) -> tuple[dict, dict]:
    """Return (header, body). The file is one JSON header line then a JSON body."""
    with open(path, encoding="utf-8", errors="replace") as fh:
        raw = fh.read()
    first, _, rest = raw.partition("\n")
    try:
        header = json.loads(first)
    except json.JSONDecodeError:
        header = {}
    try:
        body = json.loads(rest) if rest.strip() else {}
    except json.JSONDecodeError:
        body = {"panicString": raw}
    return header, body


def epochs(panic_string: str) -> dict[str, dt.datetime]:
    out = {}
    for name, value in EPOCH_RE.findall(panic_string):
        seconds = int(value, 16)
        if seconds:
            out[name] = dt.datetime.fromtimestamp(seconds)
    return out


def process_rows(body: dict) -> list[dict]:
    rows = []
    for pid, proc in (body.get("processByPid") or {}).items():
        rows.append(
            {
                "pid": str(pid),
                "name": proc.get("procname") or "?",
                "mb": (proc.get("residentMemoryBytes") or 0) / 2**20,
                "coalition": proc.get("jetsamCoalition"),
                "threads": len(proc.get("threadById") or {}),
                "cpu_s": (proc.get("userTimeTask") or 0) + (proc.get("systemTimeTask") or 0),
            }
        )
    rows.sort(key=lambda r: r["mb"], reverse=True)
    return rows


def coalitions(rows: list[dict]) -> list[tuple[float, object, list[dict]]]:
    groups: dict[object, list[dict]] = defaultdict(list)
    for row in rows:
        groups[row["coalition"]].append(row)
    ranked = [(sum(r["mb"] for r in members), key, members) for key, members in groups.items()]
    ranked.sort(key=lambda item: item[0], reverse=True)
    return ranked


def verdict(panic_string: str, body: dict, ram_bytes: int | None) -> list[str]:
    notes = []
    comp = COMPRESSOR_RE.search(panic_string)
    comp_bad = bool(comp and "(BAD)" in comp.group(0))
    pages = (body.get("memoryStatus") or {}).get("memoryPages") or {}
    page_size = (body.get("memoryStatus") or {}).get("pageSize") or 16384
    free_mb = (pages.get("free", 0) * page_size) / 2**20 if pages else None
    low_free = free_mb is not None and free_mb < 64
    if "watchdog timeout" in panic_string:
        notes.append("Loại panic: watchdog timeout (một tiến trình hệ thống không báo sống đúng hạn).")
    if comp_bad or low_free:
        why = []
        if comp_bad:
            why.append("bộ nén bộ nhớ ở mức BAD")
        if low_free:
            why.append(f"chỉ còn {free_mb:.0f} MB trang trống")
        notes.append("Dấu hiệu rõ của CẠN BỘ NHỚ: " + ", ".join(why) + ".")
        rows = process_rows(body)
        if rows:
            top = rows[0]
            share = ""
            if ram_bytes:
                share = f" ({top['mb'] * 2**20 / ram_bytes:.1f} lần RAM máy)"
            notes.append(
                f"Tiến trình lớn nhất: {top['name']} pid {top['pid']} ~{top['mb']:.0f} MB{share}; "
                f"xem nhóm coalition {top['coalition']} để biết ứng dụng đã chạy nó."
            )
    else:
        notes.append(
            "Không thấy dấu hiệu rõ của cạn bộ nhớ; đừng kết luận là do bộ nhớ. "
            "Xem backtrace, kext trong backtrace và tiến trình bị nêu tên trong panic string."
        )
    return notes


def kernel_log(panic_time: dt.datetime, minutes: int) -> list[str]:
    start = panic_time - dt.timedelta(minutes=minutes)
    cmd = [
        "/usr/bin/log", "show", "--style", "compact",
        "--start", start.strftime("%Y-%m-%d %H:%M:%S"),
        "--end", panic_time.strftime("%Y-%m-%d %H:%M:%S"),
        "--predicate", 'process == "kernel" AND eventMessage CONTAINS "memorystatus"',
    ]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=600).stdout
    except (OSError, subprocess.TimeoutExpired) as exc:
        return [f"(không đọc được log: {exc})"]
    keep = [
        line for line in out.splitlines()
        if any(p in line.lower() for p in LOG_PATTERNS) and "skipping idle" not in line
    ]
    return keep


def ram_size() -> int | None:
    try:
        return int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True,
                                  text=True, check=True).stdout.strip())
    except (OSError, ValueError, subprocess.CalledProcessError):
        return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Summarise a macOS panic-full report.")
    parser.add_argument("panic_file", nargs="?", help="panic-full-*.panic (default: newest)")
    parser.add_argument("--top", type=int, default=15, help="processes to list (default 15)")
    parser.add_argument("--log", action="store_true", help="add kernel memorystatus log lines")
    parser.add_argument("--log-minutes", type=int, default=12, help="minutes before panic")
    parser.add_argument("--ram-bytes", type=int, default=None, help=argparse.SUPPRESS)
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)

    path = args.panic_file or newest_panic()
    if not path or not os.path.exists(path):
        print("Không tìm thấy file panic-full-*.panic.", file=sys.stderr)
        return 1
    header, body = load_report(path)
    panic_string = body.get("panicString", "")
    ram = args.ram_bytes if args.ram_bytes is not None else ram_size()

    print(f"# Báo cáo panic: {path}")
    ram_text = f"{ram / 2**30:.0f} GB" if ram else "?"
    print(f"Ghi file: {header.get('timestamp', '?')}  OS: {header.get('os_version', '?')}  "
          f"máy: {body.get('product', '?')}  RAM: {ram_text}")
    print("\n## Panic string")
    print(panic_string.splitlines()[0] if panic_string else "?")

    times = epochs(panic_string)
    if times:
        print("\n## Mốc thời gian (giờ máy)")
        labels = {"Boot": "khởi động", "Sleep": "ngủ", "Wake": "thức", "Calendar": "panic"}
        for name in ("Boot", "Sleep", "Wake", "Calendar"):
            if name in times:
                print(f"- {labels[name]}: {times[name]:%Y-%m-%d %H:%M:%S}")

    print("\n## Bộ nhớ")
    comp = COMPRESSOR_RE.search(panic_string)
    print(comp.group(0) if comp else "Compressor Info: (không có)")
    status = body.get("memoryStatus") or {}
    pages = status.get("memoryPages") or {}
    page_size = status.get("pageSize") or 16384
    if pages:
        print("Trang (MB): " + ", ".join(
            f"{k}={v * page_size / 2**20:.0f}" for k, v in sorted(pages.items())))

    rows = process_rows(body)
    if rows:
        print(f"\n## {args.top} tiến trình chiếm nhiều bộ nhớ nhất (gồm phần đã nén)")
        for r in rows[: args.top]:
            print(f"{r['mb']:9.0f} MB  pid {r['pid']:>6}  coal {r['coalition']!s:>7}  "
                  f"cpu {r['cpu_s']:7.0f}s  thr {r['threads']:>3}  {r['name']}")
        print("\n## Coalition lớn nhất (nhóm tiến trình cùng một ứng dụng khởi chạy)")
        for total, key, members in coalitions(rows)[:6]:
            names = ", ".join(f"{m['name']}({m['mb']:.0f})" for m in members[:8])
            print(f"{total:9.0f} MB  coal {key!s:>7}  {len(members):>3} tiến trình: {names}")

    print("\n## Nhận định")
    for note in verdict(panic_string, body, ram):
        print(f"- {note}")

    if args.log:
        print(f"\n## Log kernel memorystatus {args.log_minutes} phút trước panic")
        if "Calendar" in times:
            for line in kernel_log(times["Calendar"], args.log_minutes)[-60:]:
                print(line[:240])
        else:
            print("(không có mốc Calendar trong panic string)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
