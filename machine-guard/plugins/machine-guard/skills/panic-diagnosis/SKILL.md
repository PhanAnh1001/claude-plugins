---
name: panic-diagnosis
description: Giải thích vì sao máy Mac vừa tự khởi động lại hoặc kernel panic (watchdog timeout, "no checkins from watchdogd", "userspace watchdog timeout", máy treo rồi restart) dựa trên báo cáo panic-full trong /Library/Logs/DiagnosticReports và log kernel trước lúc panic. Chạy panic_report.py để lấy mốc thời gian, tình trạng bộ nhớ, tiến trình và nhóm ứng dụng chiếm nhiều nhất, rồi lần ra lệnh gây ra. Từ khoá - "máy restart", "kernel panic", "panic(cpu", "watchdog timeout", "máy treo", "tự khởi động lại", "giải thích lỗi restart".
---

# Chẩn đoán panic và tự khởi động lại trên macOS

**Tóm tắt:** chạy `scripts/panic_report.py` (thư mục của skill này) để tóm tắt báo cáo panic mới nhất,
chỉ kết luận "cạn bộ nhớ" khi báo cáo có dấu hiệu rõ (bộ nén `BAD`, gần hết trang trống), rồi lần từ tiến
trình lớn nhất về ứng dụng và lệnh đã chạy nó. Panic dán vào chat thường chỉ là phần đầu; file
`panic-full-*.panic` trên máy còn có danh sách tiến trình và bộ nhớ.

## 1. Đọc báo cáo

```sh
python3 <thư-mục-skill>/scripts/panic_report.py              # file panic mới nhất
python3 <thư-mục-skill>/scripts/panic_report.py --log        # thêm log kernel memorystatus 12 phút trước panic (chậm)
python3 <thư-mục-skill>/scripts/panic_report.py <file.panic> --top 25
```

Báo cáo in: panic string; mốc khởi động, ngủ, thức, panic (giờ máy); dòng `Compressor Info`; trang bộ
nhớ; tiến trình lớn nhất (số MB gồm cả phần đã nén nên có thể vượt RAM); coalition (nhóm tiến trình do
cùng một ứng dụng khởi chạy, ví dụ Paseo, Docker, Chrome); nhận định.

## 2. Lần ra nguyên nhân

1. **Có dấu hiệu cạn bộ nhớ:** lấy tiến trình lớn nhất và coalition của nó. Coalition chứa `codex`,
   `claude` (tên dạng phiên bản `2.1.x`) hay `node` của Paseo nghĩa là một agent đã chạy lệnh đó.
2. Tìm lệnh trong vài phút trước panic:
   - phiên Claude: `~/.claude/projects/<dự án>/*.jsonl` (trường `timestamp` theo UTC, tool `Bash`);
   - phiên Codex: `~/.codex/sessions/YYYY/MM/DD/rollout-*.jsonl` (lệnh nằm trong `exec_command`);
   - daemon Paseo: `~/.paseo/daemon.log` (trường `time` là epoch ms).
3. Xác nhận bằng log: `--log`, hoặc `/usr/bin/log show --start … --end … --predicate 'process == "kernel"'`.
   Trong zsh, `log` là lệnh dựng sẵn, phải gọi `/usr/bin/log`. Log thường ngừng vài phút trước panic vì
   máy đã treo.
4. Muốn đo lại lệnh nghi ngờ thì bọc bằng `mem_guard.py` của skill `safe-search` với trần thấp
   (800–1500 MB); không chạy lại lệnh đó mà không có trần.
5. **Không có dấu hiệu cạn bộ nhớ:** đừng đổ cho bộ nhớ. Xem tiến trình được nêu trong panic string
   (WindowServer, logd…), kext trong backtrace và `last started kext`, rồi báo người dùng.

## 3. Báo cáo cho người dùng

Mở bằng kết luận một câu, rồi bảng diễn biến theo giờ, bảng bộ nhớ lúc panic, cơ chế, phần chưa giải
thích được, việc nên làm. Ghi rõ con số nào đo lại được và con số nào chỉ có trong báo cáo panic.

## Social listening

- [Apple Developer Forums thread 835414](https://developer.apple.com/forums/thread/835414): kỹ sư Apple
  DTS nói watchdog panic không có một nguyên nhân chung và không nên cho là do bộ nhớ nếu không có dấu
  hiệu rất rõ, nên script chỉ kết luận khi bộ nén `BAD` hoặc gần hết trang trống.
- [Apple Community, macOS Tahoe 26.1 "no checkins from watchdogd"](https://discussions-cn-prz.apple.com/thread/256197784)
  và [iMac Ventura watchdog panic](https://discussions.apple.com/thread/256318927): nhiều báo cáo cùng thông
  điệp nhưng dòng compressor `OK`, nguyên nhân khác nhau.
- Truy cập ngày 03/12/2026.
