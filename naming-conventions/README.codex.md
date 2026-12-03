# naming-conventions (Codex)

## Tóm tắt

Marketplace `naming-conventions-local` chứa plugin Codex `naming-conventions`, bản sinh tự động của plugin
Claude cùng tên. Một skill: `$naming-conventions:english-names` — mọi tên máy đọc (định danh code, bảng và
cột DB, khoá JSON lưu trữ, khoá trường trong mẫu, mã, slug, tên file) là tiếng Anh; chữ tiếng Việt chỉ ở
nhãn, gợi ý, thông báo, tài liệu; không phiên âm nhãn tiếng Việt làm khoá.

## 1. Cài hoặc làm mới

Từ root checkout `codex-plugins`:

```sh
codex plugin marketplace add ./naming-conventions --json
codex plugin add naming-conventions@naming-conventions-local --json
codex plugin list --marketplace naming-conventions-local --json
```

## 2. Nguồn chuẩn

Cả gói này là bản sinh: skill, version, README và CHANGELOG được `scripts/codex_sync.py` của `claude-plugins` sinh từ `naming-conventions/plugins/naming-conventions/` (skill, version), `naming-conventions/README.codex.md` (README này) và `naming-conventions/plugins/naming-conventions/CHANGELOG.md`. Không sửa tay ở đây; sửa ở các file nguồn đó rồi commit. Hook `post-commit` của `claude-plugins` tự chép kèm dòng chú thích nguồn, đặt version, chạy `codex plugin add`, kiểm cache và commit ở repo này; `pre-push` push `main` của repo này. Kiểm lệch từ checkout `claude-plugins`: `python3 scripts/codex_sync.py naming-conventions --check`.
