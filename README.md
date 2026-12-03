# claude-plugins

## Tóm tắt

- **Mục đích:** nơi chứa các plugin Claude Code cá nhân. Mỗi plugin là **một marketplace tự host
  riêng**, nằm trong một thư mục con cùng tên, có README riêng.
- **Git:** cả thư mục này là **một git repo duy nhất** (remote
  `https://github.com/PhanAnh1001/claude-plugins.git`) chứa mọi plugin; các thư mục plugin không
  có git repo riêng. `parallel-subagents` trước đây là repo riêng `brain-hand-plugins`, `dev-workflow` cũng từng là
  repo riêng, nay đều gộp vào đây; lịch sử git cũ của chúng (và của `jira-tools`) không được giữ.
- **Plugin hiện có (8):** `dev-workflow`, `hybrid-hands`, `jira-tools`, `machine-guard`, `naming-conventions`, `parallel-subagents`,
  `statusline`, `summary-first-docs`. `hybrid-hands` và `parallel-subagents` thay thế nhau, bật
  theo từng dự án (scope project).
- **Cài đặt:** clone repo này, rồi mỗi plugin hai lệnh
  `claude plugin marketplace add <thư-mục-repo>/<plugin>` rồi
  `claude plugin install <plugin>@<plugin>-local --scope user`; chi tiết trong README của
  từng thư mục con.
- **Việc cần làm khi sửa plugin:** tăng `version` trong `plugin.json`, chạy
  `claude plugin validate`, rồi `claude plugin marketplace update` và `claude plugin update`.
- **Đồng bộ sang Codex:** plugin khai báo trong `scripts/codex-sync.json` (hiện `goal-rotation`, `machine-guard`, `naming-conventions`) được hook
  `post-commit` tự chép sang checkout `../codex-plugins` (mỗi file có dòng chú thích "bản sinh tự động, sửa ở nguồn"), cài lại trong Codex và commit bên đó; `pre-push`
  push `codex-plugins` main cùng lúc. Clone mới bật hook một lần: `git -C <thư-mục-repo> config core.hooksPath .githooks`.
  Kiểm lệch tay: `python3 scripts/codex_sync.py --check`.

## Danh sách plugin

| Thư mục | Marketplace | Plugin | Nội dung |
|---|---|---|---|
| `dev-workflow/` | `dev-workflow-local` | `dev-workflow` | quy trình phát triển có AI: 13 skill (khởi tạo dự án, phân làn L0–L3, spec/plan, điều tra bug, truy vết, chốt phiên, Jira), wrapper `dw`, hook SessionStart và PreToolUse(Skill) |
| `hybrid-hands/` | `hybrid-hands-local` | `hybrid-hands` | brain/hand lai: agent `hand`, lệnh `hand-ext` (hand ngoài trên gói subscription thứ hai: Codex gói ChatGPT, Claude tài khoản thứ hai, OpenCode Go; không API key, theo dõi hạn mức), lệnh `side-session` (phiên phụ), skill `ext-hand`, `side-session`, hook bơm policy; cài scope project thay cho `parallel-subagents` |
| `jira-tools/` | `jira-tools-local` | `jira-tools` | CLI Jira Server (REST v2, PAT Bearer), skill `jira`, SessionStart hook |
| `machine-guard/` | `machine-guard-local` | `machine-guard` | giữ máy không cạn bộ nhớ: skill `safe-search` (tìm an toàn, `mem_guard.py` trần RAM cho lệnh nặng) và `panic-diagnosis` (`panic_report.py` tóm tắt panic macOS) |
| `naming-conventions/` | `naming-conventions-local` | `naming-conventions` | skill `english-names`: mọi tên máy đọc (khoá, cột, mã, tên file, định danh) bằng tiếng Anh, chữ tiếng Việt chỉ ở nhãn, thông báo, tài liệu |
| `parallel-subagents/` | `parallel-subagents-local` | `parallel-subagents` | điều phối brain/hand: agent `hand`, hook bơm policy |
| `statusline/` | `statusline-local` | `statusline` | thanh trạng thái 3 dòng (thư mục/nhánh git; model, tokens, ctx, skill gần nhất; rate limit), skill `setup` |
| `summary-first-docs/` | `summary-first-docs-local` | `summary-first-docs` | sáu skill tài liệu và nghiên cứu dùng chung mọi dự án |

### summary-first-docs

Sáu skill dùng đường dẫn và ngôn ngữ theo `AGENTS.md` / `CLAUDE.md` của từng dự án.

- `structuring-documents`: mọi tài liệu mở bằng tóm tắt (mục đích, kết luận/quyết định, con số
  chính, việc người đọc cần làm), trình bày top-down nhóm -> nhánh.
- `citing-sources`: mỗi số liệu, sự kiện, kết luận có link `http(s)` nguồn mới nhất kèm ngày dữ
  liệu; nhãn chưa xác minh, vendor tự công bố, suy luận, đã bị thay, chưa có nguồn internet.
- `documenting-solutions`: mỗi giải pháp đang hiệu lực một file
  `docs/solutions/<group>/<branch>/<solution>.md`, mục lục `docs/solutions/README.md`.
- `documenting-features`: danh sách tính năng cho người dùng cuối (mặc định
  `docs/guides/features.md`, đường dẫn theo luật dự án), mỗi tính năng có trạng thái Đã có /
  Đang làm / Dự kiến; lập khi bắt đầu dự án, đọc đầu task, cập nhật cuối task.
- `saving-research`: nghiên cứu nhiều nguồn lưu ở `docs/research/<YYYY-MM-DD>-<slug>/`
  (`report.md`, `notes/<topic>.md`) và mục lục `docs/research/README.md`.
- `reading-x-posts` đọc bài công khai theo URL, tìm theo chủ đề và ghi phần nội dung đã kiểm.

## Cài đặt

Thay `<thư-mục-repo>` bằng nơi clone repo này:

```sh
git clone https://github.com/PhanAnh1001/claude-plugins.git <thư-mục-repo>
claude plugin marketplace add <thư-mục-repo>/summary-first-docs
claude plugin install summary-first-docs@summary-first-docs-local --scope user
claude plugin list
```

Các plugin còn lại cài tương tự với thư mục và tên marketplace trong bảng trên; `statusline`
cần thêm một bước setup (skill `statusline:setup`), xem `statusline/README.md`.

## Cập nhật

```sh
claude plugin validate <thư-mục-repo>/<thư-mục-con>
claude plugin validate <thư-mục-repo>/<thư-mục-con>/plugins/<plugin>
claude plugin marketplace update <plugin>-local
claude plugin update <plugin>@<plugin>-local
```

Marketplace kiểu thư mục chép plugin vào cache lúc cài; luôn tăng `version` trước khi cập nhật
để bản cache được làm mới.
