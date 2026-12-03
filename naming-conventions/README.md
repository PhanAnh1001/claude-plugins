# naming-conventions

## Tóm tắt

Marketplace `naming-conventions-local` chứa plugin Claude Code `naming-conventions` 0.1.0 với một skill:

- `english-names`: mọi tên máy đọc (định danh code, bảng và cột DB, khoá JSON lưu trữ, khoá trường trong
  mẫu do người dùng định nghĩa, mã, slug, tên file) là tiếng Anh; chữ tiếng Việt chỉ ở nhãn, gợi ý, thông
  báo và tài liệu. Không bao giờ sinh khoá bằng cách phiên âm nhãn tiếng Việt (`ngay_kiem_tra` sai,
  `inspection_date` đúng).

Việc cần làm: cài theo mục 1; bản Codex cùng nội dung ở repo `codex-plugins/naming-conventions`, sinh tự động
theo mục 2.

## 1. Kiểm và cài

Từ root checkout `claude-plugins`:

```sh
claude plugin validate naming-conventions
claude plugin validate naming-conventions/plugins/naming-conventions
claude plugin marketplace add ./naming-conventions
claude plugin install naming-conventions@naming-conventions-local --scope user
```

Khi sửa: tăng `version` trong `plugins/naming-conventions/.claude-plugin/plugin.json`, ghi CHANGELOG, chạy
`claude plugin marketplace update naming-conventions-local` rồi
`claude plugin update naming-conventions@naming-conventions-local`. Bên Codex tự cập nhật theo mục 2.

## 2. Nguồn chuẩn và đồng bộ sang Codex

Nguồn chuẩn là `plugins/naming-conventions/skills/` ở đây; bản Codex sinh tự động, không sửa tay. Plugin được
khai báo trong `scripts/codex-sync.json` của repo. Mỗi commit có đổi
`naming-conventions/plugins/naming-conventions/` thì hook `post-commit` chạy `scripts/codex_sync.py`: chép
skill sang `codex-plugins`, đặt version Codex bằng version Claude, chạy `codex plugin add` và kiểm cache, rồi
commit riêng các đường dẫn đó bên `codex-plugins`. Hook `pre-push` push `codex-plugins` main khi
`claude-plugins` main được push. Chi tiết ở README gốc của repo.

## Social listening

Nguồn đã đọc (03/12/2026) nằm trong mục Social listening của `skills/english-names/SKILL.md`: hướng dẫn GNU
về định danh tiếng Anh, bài viết về tên tham số API bằng tiếng mẹ đẻ, thảo luận DEV Community và CodeProject
về đặt tên bằng ngôn ngữ khác tiếng Anh.
