# machine-guard

## Tóm tắt

Marketplace `machine-guard-local` chứa plugin Claude Code `machine-guard` 0.1.2 với hai skill giữ máy
không cạn bộ nhớ và giải thích panic:

- `safe-search`: chọn công cụ tìm an toàn (`rg` thay `git grep -i` trên `HEAD`) và bọc lệnh nặng bằng
  `scripts/mem_guard.py` (trần RAM cho cả cây tiến trình, mặc định 2 GB).
- `panic-diagnosis`: `scripts/panic_report.py` tóm tắt `panic-full-*.panic` của macOS và lần ra ứng dụng,
  lệnh gây ra.

Plugin ra đời sau panic `watchdog timeout` ngày 02/12/2026: một script của agent chạy `git grep -IlEi`
trên `HEAD` của 20 repo, một tiến trình `git` lên ~24 GB trên máy 8 GB. Luật tương ứng nằm trong
`~/.claude/CLAUDE.md` và `~/.codex/AGENTS.md`. Bản Codex cùng nội dung ở repo `codex-plugins/machine-guard`.

## 1. Kiểm và cài

Từ root checkout `claude-plugins`:

```sh
claude plugin validate machine-guard
claude plugin validate machine-guard/plugins/machine-guard
uv run --no-project --with pytest python -m pytest -q machine-guard/tests
claude plugin marketplace add ./machine-guard
claude plugin install machine-guard@machine-guard-local --scope user
```

Khi sửa: tăng `version` trong `plugins/machine-guard/.claude-plugin/plugin.json`, ghi CHANGELOG, chạy
`claude plugin marketplace update machine-guard-local` rồi `claude plugin update machine-guard@machine-guard-local`.
Bên Codex tự cập nhật theo mục 2.

## 2. Nguồn chuẩn và đồng bộ sang Codex

Nguồn chuẩn là `plugins/machine-guard/skills/` ở đây; bản Codex sinh tự động, không sửa tay. Plugin được
khai báo trong `scripts/codex-sync.json` của repo. Mỗi commit có đổi `machine-guard/plugins/machine-guard/`
thì hook `post-commit` chạy `scripts/codex_sync.py`: chép skill sang `codex-plugins`, đặt version Codex bằng
version Claude, chạy `codex plugin add` và kiểm cache, rồi commit riêng các đường dẫn đó bên `codex-plugins`.
Hook `pre-push` push `codex-plugins` main khi `claude-plugins` main được push. Chi tiết ở README gốc của repo.

## Social listening

Nguồn đã đọc (03/12/2026) nằm trong mục Social listening của từng SKILL.md: luồng thư Git về `grep -I`
nạp cả file, issue bộ nhớ của ripgrep, và trả lời của Apple DTS rằng watchdog panic không mặc định do
bộ nhớ.
