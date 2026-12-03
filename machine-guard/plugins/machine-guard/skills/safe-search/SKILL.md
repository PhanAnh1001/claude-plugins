---
name: safe-search
description: Tìm chuỗi hay chạy lệnh nặng mà không làm máy cạn bộ nhớ - dùng trước khi tìm trên nhiều repo hoặc cả thư mục ~/app, khi định dùng git grep (nhất là -i trên HEAD/commit), khi script lặp qua nhiều repo, hoặc chạy lệnh có thể ngốn RAM (build lớn, quét dữ liệu). Chọn công cụ an toàn (rg) và bọc lệnh bằng mem_guard.py để tự dừng khi vượt trần bộ nhớ. Từ khoá - "tìm trong các repo", "quét ~/app", "git grep", "tìm toàn bộ", "lệnh nặng", "giới hạn bộ nhớ", "mem-guard", "máy treo", "hết RAM".
---

# Tìm kiếm và chạy lệnh nặng an toàn bộ nhớ

**Tóm tắt:** máy làm việc chỉ có 8 GB RAM và thường đã có Docker, Chrome, Teams chiếm 15+ GB (phần lớn
đã nén). Ngày 02/12/2026 một script chạy `git grep -IlEi <regex> HEAD` lần lượt và song song trên 20 repo
làm một tiến trình `git` lên ~24 GB, bộ nén bộ nhớ đầy và macOS panic `watchdog timeout`. Ba quy tắc:
tìm bằng `rg`; không dùng `git grep -i` trên `HEAD`/commit; lệnh có thể ngốn RAM chạy qua
`scripts/mem_guard.py` (thư mục của skill này) với trần mặc định 2 GB.

## 1. Chọn công cụ tìm

| Việc | Dùng | Tránh |
|---|---|---|
| Tìm chuỗi trong file đang có (working tree) | `rg -l -i '<regex>' <thư mục>`; `rg` bỏ file nhị phân và tôn trọng `.gitignore` | `grep -r` trên cả `~/app` (đi vào `node_modules`, `.venv`, model) |
| Tìm trong nhiều repo | một lệnh `rg` trên thư mục cha, kèm `-g '!node_modules' -g '!.venv' -g '!*.pdf'` | vòng lặp gọi `git grep` cho từng repo, nhất là chạy song song |
| Bắt buộc tìm trong commit (`HEAD`, nhánh khác) | `git grep -P` (PCRE) hoặc `LC_ALL=C git grep -E`, kèm `':!*.pdf' ':!*.zip'`, `--threads=2`, từng repo một | `git grep -i -E` trên `HEAD`: một PDF 2,8 MB làm `git` lên 888 MB trong 0,26 s (đo 03/12/2026) |

Đo trên repo có nhiều PDF (03/12/2026, git 2.55, macOS 26.6): `git grep -IlEi … HEAD` cả repo đạt
1,1–1,3 GB; `-P` 413 MB trong 0,2 s; `LC_ALL=C` 373 MB; bỏ `-i` với một PDF chỉ 67 MB. Cờ `-I` không
loại được PDF khi tìm trên `HEAD`.

## 2. Bọc lệnh nặng bằng mem_guard.py

```sh
python3 <thư-mục-skill>/scripts/mem_guard.py --max-mb 2048 --timeout 600 -- <lệnh> [tham số...]
```

- Lệnh chạy trong nhóm tiến trình riêng; script cộng RSS của cả cây tiến trình mỗi 0,1 s và `SIGKILL` cả
  nhóm khi vượt `--max-mb` hoặc quá `--timeout`.
- Mã thoát: mã của lệnh; `137` khi bị dừng vì bộ nhớ; `124` khi quá giờ. Một dòng tóm tắt (đỉnh bộ nhớ,
  thời gian) in ra stderr.
- Gặp `137`: đừng tăng trần ngay. Thu hẹp phạm vi (ít repo hơn, loại file nhị phân, đổi công cụ theo
  bảng trên) rồi chạy lại.
- Script lặp qua nhiều repo: bọc từng lệnh con, chạy tuần tự; không chạy song song lệnh nặng khi Docker
  đang chạy.

## 3. Trước khi chạy lệnh nặng

- Xem bộ nhớ còn trống: `memory_pressure | tail -1` (dưới khoảng 20% thì giảm trần hoặc đóng bớt ứng dụng).
- Không đặt trần trên 3 GB trên máy 8 GB.
- Máy đã treo hay tự khởi động lại thì dùng skill `panic-diagnosis` của cùng plugin để tìm nguyên nhân.

## Social listening

- [Git mailing list, "grep -I: do not bother to read known-binary files" (2014)](https://lore.kernel.org/all/20140514154419.GA4517@camelia.ucw.cz/T/):
  `git grep` nạp cả file vào bộ nhớ để xét có phải nhị phân không; chỉ file đánh dấu `binary` trong
  gitattributes mới được bỏ qua sớm. Khớp với đo đạc: `-I` không cứu được PDF trên `HEAD`.
- [ripgrep issue #2750](https://fr.github.com/BurntSushi/ripgrep/issues/2750) và
  [discussion #2501](https://www.github.com/BurntSushi/ripgrep/discussions/2501): `rg` cũng có ca ngốn
  RAM (file ignore rất lớn, dữ liệu lớn), nên lệnh tìm trên cây lớn vẫn bọc `mem_guard.py`.
- Truy cập ngày 03/12/2026.
