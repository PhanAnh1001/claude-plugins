"""Narrow tests for machine-guard scripts (fake data only)."""
import json
import subprocess
import sys
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[1] / "plugins" / "machine-guard" / "skills"
MEM_GUARD = SKILLS / "safe-search" / "scripts" / "mem_guard.py"
PANIC_REPORT = SKILLS / "panic-diagnosis" / "scripts" / "panic_report.py"


def run(*args):
    return subprocess.run([sys.executable, "-I", *map(str, args)], capture_output=True, text=True, timeout=60)


def test_mem_guard_kills_tree_over_limit():
    hog = "x=bytearray(600*1024*1024); import time; time.sleep(10)"
    # The hog runs as a grandchild (sh -> python) to check the whole tree is counted.
    r = run(MEM_GUARD, "--max-mb", "200", "--", "sh", "-c", f'{sys.executable} -c "{hog}"')
    assert r.returncode == 137
    assert "KILLED" in r.stderr


def test_mem_guard_timeout_and_passthrough():
    assert run(MEM_GUARD, "--timeout", "0.5", "--", "sleep", "5").returncode == 124
    r = run(MEM_GUARD, "--", "sh", "-c", "exit 3")
    assert r.returncode == 3
    assert "ok peak" in r.stderr


def fake_panic(tmp_path, compressor):
    header = {"timestamp": "2026-12-02 21:40:00.00 +0700", "os_version": "macOS test"}
    body = {
        "product": "TestMac",
        "panicString": (
            "panic(cpu 4 caller 0x1): watchdog timeout: no checkins from watchdogd in 90 seconds\n"
            "  Calendar: 0x6b102cb7 0x00078900\n"
            f"Compressor Info: {compressor} and 32% of segments limit (OK) with 13 swapfiles\n"
        ),
        "memoryStatus": {"pageSize": 16384, "memoryPages": {"free": 904, "active": 86537}},
        "processByPid": {
            "12193": {"procname": "git", "residentMemoryBytes": 24 * 2**30, "jetsamCoalition": 920},
            "4204": {"procname": "node", "residentMemoryBytes": 450 * 2**20, "jetsamCoalition": 920},
            "490": {"procname": "Google Chrome", "residentMemoryBytes": 500 * 2**20, "jetsamCoalition": 601},
        },
    }
    path = tmp_path / "panic-full-test.panic"
    path.write_text(json.dumps(header) + "\n" + json.dumps(body))
    return path


def test_panic_report_flags_memory_exhaustion(tmp_path):
    path = fake_panic(tmp_path, "100% of compressed pages limit (BAD)")
    r = run(PANIC_REPORT, path, "--ram-bytes", str(8 * 2**30))
    assert r.returncode == 0, r.stderr
    assert "CẠN BỘ NHỚ" in r.stdout
    assert "git pid 12193" in r.stdout
    assert "coal     920" in r.stdout


def test_panic_report_no_memory_claim_without_sign(tmp_path):
    path = fake_panic(tmp_path, "13% of compressed pages limit (OK)")
    body = json.loads(path.read_text().split("\n", 1)[1])
    body["memoryStatus"]["memoryPages"]["free"] = 50000
    path.write_text(path.read_text().split("\n", 1)[0] + "\n" + json.dumps(body))
    r = run(PANIC_REPORT, path, "--ram-bytes", str(8 * 2**30))
    assert r.returncode == 0, r.stderr
    assert "CẠN BỘ NHỚ" not in r.stdout
    assert "đừng kết luận là do bộ nhớ" in r.stdout
