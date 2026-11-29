# goal-rotation

## Tóm tắt

Marketplace `goal-rotation-local` chứa plugin Claude Code `goal-rotation` 0.1.0 với skill `session-handoff`. Skill hướng dẫn mở hồ sơ Goal, đọc bàn giao và ghi tiến độ để phiên sau làm tiếp. Bản này đóng gói skill và khuôn bàn giao. Việc đăng ký hook, trình xử lý tự đổi phiên và cấu hình Paseo vẫn thuộc đợt triển khai riêng.

## 1. Kiểm và cài

Từ root checkout `claude-plugins`, chạy:

```sh
claude plugin validate goal-rotation
claude plugin validate goal-rotation/plugins/goal-rotation
```

Để cài vào tài khoản Claude Code đang dùng, chạy từ cùng thư mục:

```sh
claude plugin marketplace add ./goal-rotation
claude plugin install goal-rotation@goal-rotation-local --scope user
```

Mở lại Claude Code trong checkout dự án và chạy `/goal-rotation:session-handoff`. Khuôn và hướng dẫn giải quyết hồ sơ dùng đường dẫn từ root checkout dự án. Trong `three-days-apps`, skill gọi trình ghi và tìm hồ sơ có sẵn trong repo. Với dự án khác, skill dùng quy ước bàn giao của dự án và đối chiếu trạng thái Goal bằng công cụ của phiên nếu có.

## 2. Nguồn chuẩn và đồng bộ

Sửa nội dung skill và khuôn tại [nguồn chuẩn Claude Code](plugins/goal-rotation/skills/session-handoff/SKILL.md). Hai bản sinh ra từ nguồn này nằm tại `goal-rotation/plugins/goal-rotation/skills/session-handoff/` bên Codex và tại `.claude/skills/session-handoff/` bên `three-days-apps`. Các script và hồ sơ hiện có thuộc checkout dự án.

Từ thư mục `goal-rotation/`, truyền root của hai checkout bằng đường dẫn tuyệt đối:

```sh
node scripts/sync-session-handoff.mjs --codex-root /path/to/codex-plugins --project-root /path/to/three-days-apps
node scripts/sync-session-handoff.mjs --codex-root /path/to/codex-plugins --project-root /path/to/three-days-apps --check
```

Lệnh thứ nhất cập nhật hai bản sinh. Lệnh thứ hai kiểm độ khớp để dùng trước khi phát hành. [Lịch sử phiên bản](plugins/goal-rotation/CHANGELOG.md).

## 3. Nguồn và Social listening

Ngày 30/11/2026, chủ dự án yêu cầu phát hành skill qua hai marketplace. Skill được chuyển từ `three-days-apps` tại commit `d53c6555`. Báo cáo so sánh và ghi nhận trường hợp công cụ chọn nhầm việc khi mở lại nằm ở `docs/research/2026-11-29-goal-progress-handoff/report.md` trong checkout đó.
