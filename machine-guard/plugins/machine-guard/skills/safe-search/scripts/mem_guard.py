#!/usr/bin/env python3
"""Run a command with a memory ceiling on its whole process tree.

Usage: mem_guard.py [--max-mb 2048] [--timeout SEC] [--interval 0.1] -- <command> [args...]

The command starts in its own process group. Every interval the guard sums the
resident memory (RSS) of the group's processes; when the sum exceeds --max-mb,
or --timeout passes, it sends SIGKILL to the whole group.

Exit codes: the command's own code; 137 when killed for memory; 124 on timeout;
2 on a usage error. A one-line summary goes to stderr.

Origin: written after a macOS watchdog panic on 2026-12-02, where a cross-repo
`git grep -IlEi ... HEAD` grew past the 8 GB of RAM within a minute.
"""
from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
import time

EXIT_MEMORY = 137
EXIT_TIMEOUT = 124


def tree_rss_kb(root_pid: int) -> int:
    """Sum RSS (KB) of root_pid and all its descendants using one `ps` call."""
    out = subprocess.run(
        ["ps", "-Ao", "pid=,ppid=,rss="], capture_output=True, text=True, check=False
    ).stdout
    children: dict[int, list[int]] = {}
    rss: dict[int, int] = {}
    for line in out.splitlines():
        parts = line.split()
        if len(parts) != 3:
            continue
        try:
            pid, ppid, kb = (int(p) for p in parts)
        except ValueError:
            continue
        children.setdefault(ppid, []).append(pid)
        rss[pid] = kb
    total, stack, seen = 0, [root_pid], set()
    while stack:
        pid = stack.pop()
        if pid in seen:
            continue
        seen.add(pid)
        total += rss.get(pid, 0)
        stack.extend(children.get(pid, []))
    return total


def kill_group(proc: subprocess.Popen) -> None:
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="mem_guard.py",
        description="Run a command and kill its process tree above a memory ceiling.",
    )
    parser.add_argument("--max-mb", type=int, default=2048, help="ceiling in MB (default 2048)")
    parser.add_argument("--timeout", type=float, default=0, help="seconds, 0 = none (default)")
    parser.add_argument("--interval", type=float, default=0.1, help="poll seconds (default 0.1)")
    parser.add_argument("command", nargs=argparse.REMAINDER, help="-- command [args...]")
    args = parser.parse_args(argv)
    if args.command and args.command[0] == "--":
        args.command = args.command[1:]
    if not args.command:
        parser.error("missing command after --")
    if args.max_mb <= 0 or args.interval <= 0 or args.timeout < 0:
        parser.error("--max-mb and --interval must be > 0, --timeout >= 0")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    limit_kb = args.max_mb * 1024
    start = time.monotonic()
    try:
        proc = subprocess.Popen(args.command, start_new_session=True)
    except OSError as exc:
        print(f"mem-guard: cannot start {args.command[0]}: {exc}", file=sys.stderr)
        return 127
    peak_kb, reason = 0, ""
    try:
        while proc.poll() is None:
            peak_kb = max(peak_kb, tree_rss_kb(proc.pid))
            if peak_kb > limit_kb:
                reason = "memory"
                kill_group(proc)
                break
            if args.timeout and time.monotonic() - start > args.timeout:
                reason = "timeout"
                kill_group(proc)
                break
            time.sleep(args.interval)
    except KeyboardInterrupt:
        kill_group(proc)
        proc.wait()
        return 130
    code = proc.wait()
    elapsed = time.monotonic() - start
    peak_mb = peak_kb // 1024
    if reason == "memory":
        print(
            f"mem-guard: KILLED {args.command[0]}: peak {peak_mb} MB > {args.max_mb} MB "
            f"after {elapsed:.1f}s",
            file=sys.stderr,
        )
        return EXIT_MEMORY
    if reason == "timeout":
        print(
            f"mem-guard: KILLED {args.command[0]}: timeout {args.timeout:g}s, peak {peak_mb} MB",
            file=sys.stderr,
        )
        return EXIT_TIMEOUT
    print(f"mem-guard: ok peak {peak_mb} MB, {elapsed:.1f}s, exit {code}", file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
