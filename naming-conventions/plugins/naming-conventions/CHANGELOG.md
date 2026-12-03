# Changelog

## 0.1.1 — 2026-12-03

Tóm tắt: `SKILL.md` trong bản Codex có dòng chú thích "bản sinh tự động, sửa ở nguồn"; nội dung skill không đổi.

## 0.1.0 — 2026-12-03

Tóm tắt: bản đầu, skill `english-names` ghi luật mọi tên máy đọc là tiếng Anh.

- Skill `english-names`: phạm vi tên máy đọc (định danh code, bảng/cột DB, khoá JSON lưu trữ, khoá trong
  schema do người dùng định nghĩa, mã, slug, tên file), chữ cho người đọc theo ngôn ngữ dự án, cấm phiên âm
  nhãn tiếng Việt làm khoá, cách sinh khoá từ model hoặc nhãn, đổi tên khoá đã có dữ liệu là migration,
  lệnh `rg` gợi ý khi review.
- Khai báo trong `scripts/codex-sync.json`; bản Codex ở repo `codex-plugins/naming-conventions`.
