# Goal Rotation cho Codex

## Tóm tắt

Plugin cung cấp skill `session-handoff` để ghi tiến độ Goal và tiếp tục ở phiên Codex khác. Cả gói (skill, version, README, CHANGELOG) là bản sinh tự động từ plugin Claude `goal-rotation` (repo `claude-plugins`), không sửa tay. Người bảo trì có thể kiểm tra gói bằng marketplace local trong thư mục Codex tạm.

## Sử dụng và kiểm tra gói

Sau khi cài plugin, chọn skill `$goal-rotation:session-handoff` trong Codex để lưu tiến độ hoặc tiếp tục Goal. Skill dùng cấu hình và resolver của dự án để tìm hồ sơ Goal. Paseo điều phối việc luân chuyển phiên.

Từ thư mục `goal-rotation/` của repo này, có thể kiểm tra marketplace, cài và liệt kê phiên bản bằng CLI với thư mục tạm, không dùng cấu hình hay thông tin đăng nhập của phiên đang dùng.

```sh
python3 - <<'PY'
import os
import subprocess
import tempfile
from pathlib import Path

package = Path.cwd()
with tempfile.TemporaryDirectory(prefix="goal-rotation-codex-") as test_home:
    codex_home = Path(test_home) / "codex"
    codex_home.mkdir()
    test_env = {
        "PATH": os.environ["PATH"],
        "HOME": test_home,
        "CODEX_HOME": str(codex_home),
    }
    commands = [
        ["plugin", "marketplace", "add", str(package), "--json"],
        ["plugin", "add", "goal-rotation@goal-rotation-local", "--json"],
        ["plugin", "list", "--json", "--marketplace", "goal-rotation-local"],
    ]
    for args in commands:
        subprocess.run(["codex", *args], cwd=test_home, env=test_env, check=True)
PY
```

## Đồng bộ skill

Cả gói này là bản sinh: skill, version, README và CHANGELOG được `scripts/codex_sync.py` của `claude-plugins` sinh từ `goal-rotation/plugins/goal-rotation/` (skill, version), `goal-rotation/README.codex.md` (README này) và `goal-rotation/plugins/goal-rotation/CHANGELOG.md`. Không sửa tay ở đây; sửa ở các file nguồn đó rồi commit. Hook `post-commit` của `claude-plugins` tự chép kèm dòng chú thích nguồn, đặt version, chạy `codex plugin add`, kiểm cache và commit ở repo này; `pre-push` push `main` của repo này. Kiểm lệch từ checkout `claude-plugins`: `python3 scripts/codex_sync.py goal-rotation --check`.

## Social listening

Phạm vi đóng gói theo yêu cầu trực tiếp của chủ dự án ngày 30/11/2026 về việc dùng chung skill bàn giao Goal trên Claude và Codex.
