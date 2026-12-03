# Changelog

## 0.1.2 — 2026-12-03

Tóm tắt: bản Codex được đồng bộ tự động khi commit; bỏ bước chép skill sang `three-days-apps`.

- Plugin khai báo trong `scripts/codex-sync.json`: hook `post-commit` chép skill sang `codex-plugins`, đặt
  version, cài lại trong Codex và commit bên đó; `pre-push` push `codex-plugins` main.
- Xoá `scripts/sync-session-handoff.mjs`. Bản `.claude/skills/session-handoff/` của `three-days-apps` không
  còn nhận nội dung từ plugin này.
- Chú thích bản sinh trong file Codex đổi thành dòng chung của `codex_sync.py`, ghi đường dẫn nguồn từng file.

## 0.1.1 — 2026-11-30

Tóm tắt: skill mô tả đúng Mod `project-goals` 0.1.4 của `three-days-apps`, tự đặt Goal cả trong phiên đã có lượt khi phiên chưa có Goal.

- Cập nhật bước 3 mục 1.1: phiên mới đặt ngay; phiên đã có lượt xem `/goal` trước; Goal đang tạm dừng hoặc Goal khác chỉ nhận lệnh điền sẵn.

## 0.1.0 — 2026-11-30

Tóm tắt bản đầu trên Claude Marketplace gồm skill `session-handoff` và khuôn bàn giao.

- Chuyển hướng dẫn từ `three-days-apps` tại commit `d53c6555`. Bổ sung cách xử lý ở dự án khác và chỉ rõ nơi chạy các lệnh theo repo.
- Giữ phần đồng bộ bản skill cho Codex và `three-days-apps` tại root marketplace. Hook và bộ xử lý tự đổi phiên thuộc đợt triển khai riêng.
