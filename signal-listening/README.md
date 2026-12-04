## Tóm tắt

`signal-listening` thu ứng viên tin theo ngày, lưu các tín hiệu đã chọn trong sổ JSONL và tổng hợp bằng chứng liên quan đến từng quyết định. Cấu hình đặt trong repo sử dụng plugin. Bộ lệnh cần Python 3.11 trở lên và dùng thư viện chuẩn.

## Cài đặt Claude Code

Từ gốc checkout `claude-plugins`:

```sh
claude plugin validate signal-listening
claude plugin validate signal-listening/plugins/signal-listening
claude plugin marketplace add ./signal-listening
claude plugin install signal-listening@signal-listening-local --scope user
```

Mã nguồn chuẩn nằm trong `plugins/signal-listening/skills/`. Registry `scripts/codex-sync.json` khai báo đồng bộ cây `skills/`, kể cả script và mẫu cấu hình, sang bản Codex.

## Skill

- `daily-listening`: chạy job hằng ngày (thu ứng viên, chọn và kiểm tín hiệu, ghi sổ, sinh bản tin và bảng điểm quyết định) và tra cứu sổ tín hiệu.
- `setup`: cài job cho một repo hoặc một chủ đề mới, kể cả lĩnh vực không phải robot.

## Cấu hình repo sử dụng plugin

Chép [mẫu cấu hình](plugins/signal-listening/skills/daily-listening/templates/signal-listening.example.json) vào `.claude/signal-listening.json` và [mẫu truy vấn](plugins/signal-listening/skills/daily-listening/templates/queries.example.json) vào `docs/sources/queries.json`. Đổi `name`, đường dẫn cache và tên nhánh trong mẫu truy vấn. Với mẫu truy vấn nguyên bản, tạo `docs/topic/overview/README.md`. Tạo `docs/decisions.md` và dùng heading như `### D1 Tên quyết định` hoặc anchor `<a id="d1"></a>`.

Lệnh ưu tiên `--config`, rồi `SIGNAL_LISTENING_CONFIG`, rồi `.claude/signal-listening.json` tính từ thư mục hiện tại. Đường dẫn trong cấu hình tính từ gốc repo, với hỗ trợ `~`. Các nhóm cấu hình được gộp với mặc định theo từng khóa. Giá trị danh sách được thay cả danh sách.

| Khóa | Mặc định và công dụng |
| --- | --- |
| `name` | Bắt buộc, dạng kebab-case, dùng để đặt tên cache. |
| `language` | `vi`. Giá trị khác dùng nhãn tiếng Anh. |
| `timezone` | `Asia/Ho_Chi_Minh`. Dùng để xác định ngày hiện tại. |
| `cache_dir` | `~/.cache/signal-listening/<name>`. Lưu dữ liệu thô, trạng thái và SQLite. |
| `knowledge` | `root=docs`, `depth=2`, `catalogue=README.md`. Bỏ qua `visual`, `sources`, `updates`, `signals`, `specs`. |
| `decisions` | `file=docs/decisions.md`, `id_pattern=^D[0-9]+$`. |
| `ledger` | `dir=docs/signals`, `entities=docs/signals/entities.json`. |
| `updates` | `dir=docs/updates`, `catalogue_days=14`. |
| `sources` | `queries=docs/sources/queries.json`, `enabled=["news","hn"]`, `commands=[]`. |
| `limits` | `max_signals_per_day=25`. Giới hạn số ID mới trong ngày. |
| `raw` | `compress_after_days=7`. Nén các thư mục ngày cũ hơn ngưỡng. |
| `scorecard` | Cửa sổ 7, 30, 90 ngày. Cờ xem lại dùng 30 ngày, ít nhất 2 story và 2 nhà xuất bản, với hướng `weakens` hoặc `new-option` và bằng chứng `independently-verified` hoặc `self-reported`. |
| `instructions` | Tuỳ chọn. Đường dẫn tới file Markdown chứa luật riêng của repo; skill `daily-listening` đọc file này trước khi chạy. |
| `enums` | Tập giá trị hợp lệ của `stage`, `site`, `evidence`, `direction`, `access`. Xem mẫu cấu hình. |

Mỗi phần tử trong `sources.commands` có `id`, mảng `argv` và `timeout_s` (mặc định 3600). Lệnh chạy từ gốc repo. Truyền ngày bắt đầu qua `{since}`, ngày thu qua `{date}` và đường dẫn đầu ra qua `{out}`. Đầu ra là mảng JSON. Mỗi mục có `key`, `title`, `url`, `publisher`, `published`, `branch_hints` và có thể thêm `snippet`, `handle`, `label`, `extra`. Bộ thu giữ nguyên JSON nguồn đã ghi và đưa lỗi nguồn vào kết quả lượt thu.

## Lệnh

Chạy từ gốc repo sử dụng plugin. Đặt `SL_SCRIPTS` là đường dẫn tuyệt đối đến thư mục [scripts](plugins/signal-listening/skills/daily-listening/scripts) trong bản cài hoặc checkout. Ví dụ `python3 -I "$SL_SCRIPTS/config.py" check`.

| Script | Lệnh và cờ |
| --- | --- |
| `config.py` | `show`, `check` |
| `collect.py` | `collect [--date D] [--since D] [--sources news,hn] [--branch B ...] [--out-dir DIR] [--no-state]` |
| `collect.py` | `check`, `status`, `mark-seen --date D [--out-dir DIR]`, `archive-raw [--before-days N] [--out-dir DIR]` |
| `signals.py` | `add --file F|- [--force]`, `check`, `index` |
| `signals.py` | `entities add --id ID --name N --type T [--alias A ...]`, `entities list` |
| `signals.py` | `query [--decision D1] [--branch B] [--entity E] [--story S] [--since D] [--until D] [--text TEXT] [--format json\|md] [--limit N]` |
| `signals.py` | `scorecard [--date D] [--format json\|md] [--write]` |
| `signals.py` | `render daily --date D`, `render weekly --date D`, `render monthly --month YYYY-MM`, `render catalogue` |
| `signals.py` | `source-stats [--since D] [--until D] [--format json\|md]` |

Ngày `D` dùng dạng `YYYY-MM-DD`. Bộ thu in thư mục lượt chạy và trả mã 0 khi có ít nhất một nguồn thành công, 1 khi cấu hình hoặc lưu trữ lỗi, 2 khi mọi nguồn đã chọn đều thất bại. Dùng `mark-seen` sau khi xử lý ứng viên. `--no-state` bỏ qua trạng thái khi thu.

Lệnh `add` nhận một object hoặc một mảng. Gửi `id` đã có để tạo revision mới và giữ ngày cấp ID. Truy vấn, scorecard và bản tin dùng revision cao nhất. Tìm văn bản khớp tất cả từ tìm kiếm trong tiêu đề, nội dung, story, mã thực thể hoặc nhà xuất bản. Thống kê nguồn gộp ID ứng viên trùng trong từng cặp nguồn và truy vấn, rồi nối với tín hiệu theo `candidate_ids`. Bộ lọc ngày của thống kê áp dụng theo ngày thu ứng viên.

Dùng `scorecard --write` để cập nhật khối scorecard và nhật ký có marker `<!-- signal-listening:log:D1:begin -->` / `<!-- signal-listening:log:D1:end -->`. Các bản tin có khối notes cho nhận định của người viết và khối signals do lệnh render cập nhật.

## Giữ dữ liệu

Mỗi lượt thu lại cùng ngày được lưu riêng. ID đã thấy được giữ lâu dài. Mỗi revision được thêm thành một dòng JSONL và SQLite được dựng lại từ sổ. Chỉ `archive-raw` có thể thay file thô bằng gzip, sau khi đọc lại và đối chiếu nội dung. Lệnh giữ nguyên `done.json`. `mark-seen` và `source-stats` đọc được cả dữ liệu thô và gzip.
