---
name: daily-listening
description: Chạy job lắng nghe tín hiệu hằng ngày cho một repo tri thức bất kỳ (robot, mô hình AI, ngành khác) theo cấu hình .claude/signal-listening.json - thu ứng viên từ Google News RSS, Hacker News và nguồn riêng của repo, chọn và kiểm tín hiệu, ghi vào sổ tín hiệu JSONL chỉ thêm, sinh bản tin ngày/tuần/tháng và bảng điểm quyết định, kiểm, commit, push. Cũng dùng để tra cứu sổ tín hiệu theo quyết định, nhánh, thực thể. Không bao giờ xoá dữ liệu cũ. Từ khoá - "/daily", "job hằng ngày", "bản tin hằng ngày", "daily listening", "social listening hằng ngày", "sổ tín hiệu", "bảng điểm quyết định", "tra tín hiệu", "tổng hợp tuần", "tổng hợp tháng".
---

# Job lắng nghe tín hiệu hằng ngày

## Tóm tắt

- **Mục đích.** Mỗi ngày gom tin mới cho các nhánh tri thức của repo, giữ tín hiệu đã kiểm nguồn, và ghi rõ tín hiệu **củng cố, làm yếu hay mở phương án mới** cho quyết định nào của dự án.
- **Dùng lại cho mọi lĩnh vực.** Mọi thứ riêng của repo nằm ở `.claude/signal-listening.json` (đường dẫn, nhánh, quyết định, nguồn, ngưỡng) và file truy vấn nó trỏ tới. Repo chưa có cấu hình thì dùng skill `setup` trước.
- **Ba tầng dữ liệu, không tầng nào bị xoá.**
  1. *Ứng viên thô* ở ngoài git (`<cache_dir>/daily/<ngày>/`), nén gzip sau 7 ngày, giữ mãi.
  2. *Sổ tín hiệu* trong git (`<ledger.dir>/<năm>/<năm-tháng>.jsonl`), chỉ thêm dòng; sửa một tín hiệu là thêm dòng `rev` mới. Đây là nguồn sự thật.
  3. *Bản tin* ngày, tuần, tháng và *bảng điểm quyết định* sinh từ sổ; phần nhận định do agent viết trong khối `notes`.
- **Việc của agent.** Chọn, mở nguồn gốc, gắn nhãn, viết JSON tín hiệu và phần nhận định. Việc đếm, gộp, sinh bảng do script làm.
- **Luật của repo thắng.** Đọc AGENTS.md / CLAUDE.md của repo và file `instructions` trong cấu hình (nếu có) trước khi chạy; chúng quy định nguồn riêng, trang cần đăng nhập, khi nào viết báo cáo hay tạo nhánh.

Trong file này `S` = `<thư-mục-skill>/scripts`. Mọi lệnh chạy từ gốc repo bằng `python3 -I`.

## 1. Mở đầu lượt chạy

1. `git pull --rebase origin <nhánh chính>` khi cây làm việc sạch. Có thay đổi của người khác thì không reset, không stash; chỉ stage file của job.
2. `python3 -I S/config.py check` và `python3 -I S/collect.py check` phải in `OK`.
3. `D` = hôm nay theo `timezone` của cấu hình. `python3 -I S/collect.py status` cho biết lượt gần nhất và sự kiện đang mở. Thư mục ngày đã có `done.json` thì dừng: lượt của ngày đã xong.
4. Máy ít RAM: không chạy song song hai lệnh đọc mạng.

## 2. Thu ứng viên

```sh
python3 -I S/collect.py collect
```

- Nguồn mặc định là `sources.enabled` (`news`, `hn`) cộng mọi lệnh trong `sources.commands` (nguồn riêng của repo, ví dụ script đọc tài khoản X). `since` tự lấy từ lượt thành công gần nhất nên ngày bị lỡ vẫn được quét.
- Lệnh in một dòng JSON có `output` là thư mục của lượt này; đọc `candidates.json` và `candidates.md` ở đó. Lượt đầu của ngày ghi vào `<cache_dir>/daily/<D>/`, lượt thu lại cùng ngày ghi vào `<D>/run-*` và không ghi đè lượt trước. Thoát 2 (mọi nguồn lỗi): ghi bản tin ngắn nêu lỗi, không `mark-seen`, commit và dừng. Thoát 0 kèm `errors`: ghi nguồn lỗi vào phần nhận định.
- `login_tasks` là việc đọc trang cần đăng nhập. Chỉ làm khi luật của repo cho phép và nêu cách làm (ví dụ hand trình duyệt chỉ đọc). Không lưu cookie, token hay nội dung cần đăng nhập vào repo.

## 3. Chọn và kiểm tín hiệu

1. Đọc `candidates.md`. Bỏ quảng cáo, tin lặp, tin không giúp quyết định nào. Các bản đăng lại của một công bố là **một** nguồn.
2. Gắn nhánh theo câu hỏi "tin này dùng để quyết định gì"; `branch_hints` chỉ là gợi ý.
3. **Mở nguồn gốc** của từng tín hiệu giữ lại (link Google News là link chuyển hướng: tìm bài của nhà xuất bản hoặc thông cáo gốc). Số liệu không thấy trong nguồn thì bỏ hoặc gắn `unverified`.
4. Tra trước khi ghi: `python3 -I S/signals.py query --text "<tên hãng hoặc chủ đề>" --since <D-30>`. Tin cùng một câu chuyện dùng lại đúng `story` cũ; tin chỉ lặp lại điều đã ghi thì không thêm.
5. Thực thể mới (hãng, sản phẩm, mô hình, sự kiện): `python3 -I S/signals.py entities add --id <kebab-case> --name "<tên>" --type <loại>`.

## 4. Ghi sổ tín hiệu

Viết `<cache_dir>/daily/<D>/signals.json` là một list, rồi `python3 -I S/signals.py add --file <đường dẫn>`. Một tín hiệu:

```json
{
  "date": "2026-12-05", "data_date": "2026-12-03",
  "branch": "<group>/<branch>", "story": "acme-factory-pilot", "entities": ["acme"],
  "title": "Tiêu đề ngắn", "claim": "Ai làm gì, trong điều kiện nào, mức người hỗ trợ.",
  "stage": "trial", "site": "customer-site", "metric": "120 lượt, 96% đạt", "evidence": "self-reported",
  "sources": [{"url": "https://…", "publisher": "…", "date": "2026-12-03", "access": "public"}],
  "decisions": [{"id": "D2", "direction": "supports", "note": "Một câu vì sao."}],
  "candidate_ids": ["…"]
}
```

- Giá trị `stage`, `site`, `evidence`, `direction`, `access` lấy từ `enums` của cấu hình (`config.py show`). Thiếu số đo ghi `"metric": "unknown"`. Tín hiệu không chạm quyết định nào để `"decisions": []`.
- `add` từ chối cả lô khi có lỗi; sửa JSON rồi chạy lại. Sửa một tín hiệu đã ghi: gửi lại object có `id` cũ, script thêm dòng `rev` mới. **Không sửa hay xoá dòng trong file `.jsonl`.**
- Vượt `limits.max_signals_per_day` thì giữ tín hiệu chạm quyết định trước.

## 5. Sinh bản tin và bảng điểm

```sh
python3 -I S/signals.py render daily --date <D>
python3 -I S/signals.py scorecard --write
python3 -I S/signals.py render catalogue
```

1. Mở file bản tin vừa sinh, viết phần nhận định **bên trong khối `notes`**: khoảng tin và số ứng viên → số tín hiệu, 3–5 tín hiệu chính, ảnh hưởng tới từng quyết định, thảo luận công khai làm đổi cách hiểu, nguồn lỗi, điều còn chưa xác minh. Không sửa khối `signals`; chạy lại `render` sẽ ghi đè khối đó và giữ nguyên `notes`.
2. `scorecard` in `review_needed` cho từng quyết định. Khi một quyết định bật cờ này: **không tự sửa hiện trạng quyết định**; ghi mục "Cần chủ dự án xem lại" ở đầu khối `notes`, liệt kê các câu chuyện gây ra, và nêu trong báo cáo cuối lượt. Chỉ chủ dự án đổi hiện trạng một quyết định.
3. Tổng hợp kỳ trước, chỉ khi trang của kỳ đó chưa có và sổ có tín hiệu trong kỳ (`signals.py query --since <đầu kỳ> --until <cuối kỳ>` khác rỗng): tuần ISO trước → `render weekly --date <một ngày của tuần trước>`; tháng trước → `render monthly --month <YYYY-MM>` rồi đọc bảng `source-stats`; truy vấn nhiều ứng viên mà 30 ngày không ra tín hiệu nào thì đề xuất sửa trong phần nhận định (không tự xoá truy vấn). Kỳ đang chạy dở không render.

## 6. Kiểm, commit, đóng lượt

1. `python3 -I S/signals.py check` in `OK`; chạy thêm lệnh kiểm tài liệu của repo nếu có.
2. Rà lại: mọi số trong phần nhận định đã mở nguồn gốc; ngày nằm trong khoảng tin hoặc ghi rõ là ngoài khoảng.
3. Stage đúng file của lượt (sổ tín hiệu, entities, bản tin, mục lục, file quyết định), commit `docs: add daily update <D>`, push theo luật của repo.
4. Sau khi push: `python3 -I S/collect.py mark-seen --date <D>`, ghi `done.json` (`{"date", "commit", "signals", "login"}`) vào thư mục ngày, rồi `python3 -I S/collect.py archive-raw`.
5. Báo: số ứng viên → số tín hiệu, tín hiệu chính, quyết định bị chạm và quyết định cần xem lại, commit.

## 7. Tra cứu

| Câu hỏi | Lệnh |
|---|---|
| Bằng chứng của một quyết định | `signals.py query --decision D2 --since 2026-09-01 --format md` |
| Mọi tin về một hãng hay sản phẩm | `signals.py query --entity <id>` hoặc `--text "<từ khoá>"` |
| Diễn biến một câu chuyện | `signals.py query --story <story>` |
| Nguồn nào đáng giữ | `signals.py source-stats --since <ngày>` |
| Cán cân bằng chứng hiện tại | `signals.py scorecard --format md` |

Chỉ mục SQLite ở `<cache_dir>/signals.db` là bản dựng lại được từ JSONL (`signals.py index`); mất thì dựng lại, không commit.

## 8. Luật dữ liệu

- Không lệnh nào xoá ứng viên thô, dòng sổ tín hiệu hay id đã thấy. `archive-raw` chỉ nén. Muốn rút một tín hiệu sai: thêm `rev` mới với `evidence` = `unverified` và ghi lý do trong `claim`.
- Không đưa token, cookie, nội dung cần đăng nhập, dữ liệu khách hàng hay ghi chú phỏng vấn nhận diện được vào sổ tín hiệu hoặc bản tin.
- Dung lượng: một tín hiệu khoảng 1 KB; 25 tín hiệu mỗi ngày là dưới 10 MB mỗi năm trong git. Dữ liệu thô đã nén khoảng vài chục MB mỗi năm ngoài git.
