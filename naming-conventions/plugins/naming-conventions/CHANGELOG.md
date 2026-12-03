# Changelog

## 0.2.0 — 2026-12-03

Tóm tắt: luật chọn ngôn ngữ theo người đọc. Máy và developer đọc (code, khoá, mã, file và thư mục của repo) dùng
tiếng Anh; người dùng sản phẩm (chữ trên giao diện, thông báo, tên file tải xuống) theo ngôn ngữ cấu hình của người
dùng; báo cáo, tài liệu và câu mô tả test theo ngôn ngữ đặt trong `AGENTS.md`.

## 0.1.1 — 2026-12-03

Tóm tắt: `SKILL.md` trong bản Codex có dòng chú thích "bản sinh tự động, sửa ở nguồn"; nội dung skill không đổi.

## 0.1.0 — 2026-12-03

Tóm tắt: bản đầu, skill `english-names` ghi luật mọi tên máy đọc là tiếng Anh.

- Skill `english-names`: phạm vi tên máy đọc (định danh code, bảng/cột DB, khoá JSON lưu trữ, khoá trong
  schema do người dùng định nghĩa, mã, slug, tên file), chữ cho người đọc theo ngôn ngữ dự án, cấm phiên âm
  nhãn tiếng Việt làm khoá, cách sinh khoá từ model hoặc nhãn, đổi tên khoá đã có dữ liệu là migration,
  lệnh `rg` gợi ý khi review.
- Khai báo trong `scripts/codex-sync.json`; bản Codex ở repo `codex-plugins/naming-conventions`.
