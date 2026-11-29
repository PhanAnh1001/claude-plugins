---
description: Xem hoặc đổi profile vai của repo (claude-mono v1/v2, gpt-mono (GPT v1.0), gpt-mono-v1.1, hybrid)
argument-hint: "[claude-mono [v1|v2]|claude-mono-v2|gpt-mono|gpt-mono-v1.1|hybrid|set] [--json]"
allowed-tools: Bash, AskUserQuestion
---

**Tóm tắt:** xem hoặc chọn profile theo lệnh dưới đây; GPT v1.0 giữ khoá `gpt-mono` (bí danh `gpt-mono-v1.0`), GPT v1.1 dùng `gpt-mono-v1.1`, cùng tài khoản GPT v1.

Không đối số thì chỉ xem profile và bảng vai hiệu lực. Có tên profile thì đặt profile đó cho repo hiện tại. `set` không kèm tên thì hỏi chọn từ danh sách rồi đặt. Chạy bằng tool Bash tại cwd repo hiện tại theo đúng một trong ba luồng dưới đây. Lệnh chỉ ghi khoá `profile` trong `.claude/hybrid-hands.json` của repo; không sửa cấu hình global, credential hay settings.

Đây là profile cấu hình của repo: áp dụng cho mọi phiên mở sau. Muốn chỉ đổi cho phiên đang chạy thì dùng [`/hybrid-hands:profile-session`](profile-session.md).

## 1. Không đối số hoặc chỉ `--json`: chỉ xem

```sh
"${CLAUDE_PLUGIN_ROOT}/bin/hand-ext" profile $ARGUMENTS
```

In kết quả (profile, nguồn `[plugin|global|repo]`, ô từng vai). Không hỏi và không ghi cấu hình. Lệnh báo thiếu profile thì in thông báo và gợi ý `/hybrid-hands:profile set`.

## 2. Có tên profile: đặt ngay

Khi `$ARGUMENTS` là đúng một trong `claude-mono`, `claude-mono v1`, `claude-mono v2`, `claude-mono-v1`, `claude-mono-v2`, `gpt-mono`, `gpt-mono-v1.0`, `gpt-mono-v1.1`, `hybrid` (có thể kèm `--json`; `claude-mono v2` được ghi thành `claude-mono-v2`, `claude-mono v1` là `claude-mono`), coi đó là xác nhận của người dùng và chạy:

```sh
"${CLAUDE_PLUGIN_ROOT}/bin/hand-ext" profile set $ARGUMENTS
```

Sau đó chạy `"${CLAUDE_PLUGIN_ROOT}/bin/hand-ext" profile` để in bảng vai mới, rồi chuyển sang bước nhắc ở mục 4.

## 3. Chỉ có `set`: chọn từ danh sách

1. Chạy `"${CLAUDE_PLUGIN_ROOT}/bin/hand-ext" profile --json` để biết profile hiện tại; lỗi thiếu profile thì coi như chưa có, không dừng.
2. Gọi AskUserQuestion một câu, header `Profile`, `multiSelect: false`, hỏi “Đặt profile nào cho repo này?”. Bốn lựa chọn ở bước đầu, thêm hậu tố “(đang dùng)” vào nhãn của profile hiện tại:
   - `claude-mono v1`: “Chỉ Claude v1: brain Opus high, code Opus low, thu thập/Chrome Sonnet low/medium.”
   - `claude-mono v2`: “Như claude-mono nhưng mọi vai dùng Claude tài khoản v2.”
   - `GPT`: “Chọn GPT v1.0 hoặc GPT v1.1 ở bước tiếp theo; cùng tài khoản GPT v1.”
   - `hybrid`: “Như gpt-mono, thêm super brain Claude v2 Opus high ở phiên chính.”
   Mô tả là bảng mặc định của plugin; ô ghi đè `profiles.<tên>.<vai>` hiện ra ở bảng in sau khi đặt.
3. Nếu chọn `GPT`, gọi AskUserQuestion riêng (header `GPT`, `multiSelect: false`) với hai lựa chọn: `GPT v1.0` → `gpt-mono` (brain Sol 6.1 high, code Sol 6.1 low), `GPT v1.1` → `gpt-mono-v1.1` (brain Sol 6.2 high, code Sol 6.2 medium). Collect Terra 6.1 low và Chrome Claude v2 giữ nguyên. Mỗi câu tối đa bốn lựa chọn. Hủy, không chọn, chọn đúng profile đang dùng hoặc Other ngoài danh sách thì báo “Không đổi profile” rồi dừng, không ghi.
4. Chạy đúng một lệnh `"${CLAUDE_PLUGIN_ROOT}/bin/hand-ext" profile set <tên đã chọn>` (bỏ hậu tố hiển thị; `claude-mono v1` → `claude-mono`, `claude-mono v2` → `claude-mono-v2`), rồi chạy `"${CLAUDE_PLUGIN_ROOT}/bin/hand-ext" profile` để in bảng vai mới. Lựa chọn là xác nhận để ghi, không hỏi lại.

## 4. Sau khi đặt

- Nhắc: “Profile mới áp dụng cho phiên mở sau; mở phiên mới từ bàn giao, không đổi model giữa phiên.” Phiên đang chạy giữ vai và model cũ.
- Nếu cwd là worktree (`git rev-parse --git-dir` khác `--git-common-dir`), nhắc thêm: file cấu hình vừa ghi chỉ thuộc worktree này; muốn mọi worktree dùng chung thì đặt ở checkout chính và commit `.claude/hybrid-hands.json`.
- Lệnh nào báo lỗi thì in thông báo lỗi rồi dừng; không tự sửa file cấu hình hay chạy lại.
