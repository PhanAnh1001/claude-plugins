---
name: setup
description: Cài job lắng nghe tín hiệu (plugin signal-listening) cho một repo tri thức mới hoặc một chủ đề mới - tạo .claude/signal-listening.json và file truy vấn từ mẫu, khai báo nhánh tri thức, sổ quyết định có marker, sổ tín hiệu và danh mục thực thể, nối nguồn riêng của repo, nhập dữ liệu cũ, rồi kiểm và chạy thử. Từ khoá - "cài signal-listening", "thiết lập job hằng ngày", "dùng job cho chủ đề khác", "thêm chủ đề nghiên cứu", "setup daily listening", "cấu hình signal-listening".
---

# Cài job lắng nghe tín hiệu cho một repo

## Tóm tắt

- **Kết quả.** Repo có `.claude/signal-listening.json`, file truy vấn, sổ quyết định có marker, thư mục sổ tín hiệu và chạy được skill `daily-listening`.
- **Một repo, một cấu hình.** Chủ đề khác hẳn (ví dụ từ robot sang một ngành khác) nên ở repo riêng với cấu hình riêng. Hai chủ đề trong một repo: tạo file cấu hình thứ hai và chạy với `--config <file>` hoặc biến `SIGNAL_LISTENING_CONFIG`; đặt `name`, `ledger.dir`, `updates.dir` khác nhau.
- **Người dùng chốt ba thứ trước khi cài:** danh sách nhánh tri thức, danh sách quyết định dự án (D1, D2, …) và nguồn ưu tiên. Thiếu thì hỏi, không tự bịa quyết định.

`S` = `<thư mục plugin>/skills/daily-listening/scripts`, `T` = `<thư mục plugin>/skills/daily-listening/templates`.

## 1. Tạo cấu hình

1. Chép `T/signal-listening.example.json` thành `.claude/signal-listening.json`. Sửa `name` (kebab-case, dùng làm tên cache), `language`, `timezone`.
2. `knowledge`: `root` và `depth` sao cho mỗi nhánh là một thư mục có file `catalogue` (mặc định `docs/<group>/<branch>/README.md`, `depth` 2; repo phẳng dùng `depth` 1).
3. `decisions.file`: file Markdown liệt kê quyết định. Mỗi quyết định có heading `### D1 — <tên>` và khối nhật ký:
   ```markdown
   <!-- signal-listening:log:D1:begin -->
   <!-- signal-listening:log:D1:end -->
   ```
   Bảng điểm tự chèn giữa `<!-- signal-listening:scorecard:begin -->` và `…:end -->`.
4. `enums`: giữ mặc định nếu hợp; lĩnh vực khác có thể đổi `stage` và `site` (ví dụ nghiên cứu mô hình: `paper`, `benchmark`, `release`, `production`). Giá trị là tiếng Anh kebab-case.
5. `scorecard.review`: ngưỡng báo chủ dự án xem lại một quyết định.

## 2. Tạo file truy vấn

Chép `T/queries.example.json` tới đường dẫn `sources.queries`. Mỗi truy vấn gắn một nhánh và một ngôn ngữ; `events` cho sự kiện có ngày; `login_sources` cho trang cần đăng nhập (chỉ dùng khi luật repo cho phép). Bắt đầu với 2–3 truy vấn mỗi nhánh rồi chỉnh theo `source-stats` hằng tháng.

## 3. Nối nguồn riêng

Nguồn không phải Google News hay Hacker News (danh sách tài khoản mạng xã hội, RSS của hãng, API nội bộ) nối qua `sources.commands`:

```json
{"id": "x", "argv": ["python3", "-I", "tools/x_export.py", "--since", "{since}", "--out", "{out}"], "timeout_s": 3600}
```

Lệnh ghi ra `{out}` một JSON list, mỗi phần tử có `key`, `title`, `url`, `publisher`, `published`, `branch_hints` (tuỳ chọn `snippet`, `handle`, `label`, `extra`). Script nằm trong repo dùng plugin, không nằm trong plugin.

## 4. Luật riêng của repo

Đặt `instructions` trỏ tới một file Markdown của repo nếu job cần luật riêng: thứ tự ưu tiên nguồn, cách đọc trang cần đăng nhập, khi nào viết báo cáo dài, khi nào tạo nhánh mới, lệnh kiểm tài liệu. Skill `daily-listening` đọc file này trước khi chạy.

## 5. Nhập dữ liệu cũ

Repo đã có bản tin viết tay: chuyển từng tín hiệu thành JSON và `signals.py add --file …` với `date` gốc. Giữ nguyên file cũ; chỉ thêm link từ mục lục mới. Không xoá hay viết lại bản tin cũ.

## 6. Kiểm và chạy thử

```sh
python3 -I S/config.py check
python3 -I S/collect.py check
python3 -I S/collect.py collect --no-state
python3 -I S/signals.py check
```

Sau đó chạy skill `daily-listening` một lượt bằng tay và xem bản tin trước khi đặt lịch (cron, Paseo schedule hoặc tác vụ định kỳ của Claude Code). Tác tử chạy theo lịch cần quyền mạng.
