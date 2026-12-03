# Changelog

## 0.1.0 — 2026-12-03

Tóm tắt: bản đầu, ra đời sau panic `watchdog timeout` ngày 02/12/2026 do một `git grep` trên nhiều repo làm
cạn bộ nhớ máy 8 GB.

- Skill `safe-search` và `scripts/mem_guard.py`: chọn công cụ tìm an toàn, chạy lệnh với trần bộ nhớ cho cả
  cây tiến trình (thoát 137 khi vượt trần, 124 khi quá giờ).
- Skill `panic-diagnosis` và `scripts/panic_report.py`: tóm tắt `panic-full-*.panic` (mốc giờ, bộ nén,
  tiến trình và coalition lớn nhất, nhận định chỉ khi có dấu hiệu rõ), tuỳ chọn thêm log kernel.
- Bản Codex cùng nội dung nằm ở repo `codex-plugins/machine-guard`.
