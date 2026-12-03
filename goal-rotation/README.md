# goal-rotation

## Tóm tắt

Marketplace `goal-rotation-local` chứa plugin Claude Code `goal-rotation` 0.1.2 với skill `session-handoff`. Skill hướng dẫn mở hồ sơ Goal, đọc bàn giao và ghi tiến độ để phiên sau làm tiếp. Bản này đóng gói skill và khuôn bàn giao. Việc đăng ký hook, trình xử lý tự đổi phiên và cấu hình Paseo vẫn thuộc đợt triển khai riêng.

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

Sửa skill và khuôn tại [nguồn chuẩn Claude Code](plugins/goal-rotation/skills/session-handoff/SKILL.md). Bản Codex tại `codex-plugins/goal-rotation/plugins/goal-rotation/skills/` là bản sinh: hook `post-commit` của repo này chạy `scripts/codex_sync.py` (khai báo trong `scripts/codex-sync.json`) để chép skill kèm dòng chú thích nguồn, đặt version Codex bằng version Claude, cài lại trong Codex và commit bên `codex-plugins`; `pre-push` push `codex-plugins` main. Không sửa tay bản Codex.

Kiểm lệch từ root checkout `claude-plugins`: `python3 scripts/codex_sync.py goal-rotation --check`. Từ 0.1.2 plugin không còn chép skill sang `three-days-apps`; bản `.claude/skills/session-handoff/` của dự án đó do dự án tự giữ. [Lịch sử phiên bản](plugins/goal-rotation/CHANGELOG.md).

## 3. Nguồn và Social listening

Ngày 30/11/2026, chủ dự án yêu cầu phát hành skill qua hai marketplace. Skill được chuyển từ `three-days-apps` tại commit `d53c6555`. Báo cáo so sánh và ghi nhận trường hợp công cụ chọn nhầm việc khi mở lại nằm ở `docs/research/2026-11-29-goal-progress-handoff/report.md` trong checkout đó.
