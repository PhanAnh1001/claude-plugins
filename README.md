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
- **Việc cần làm khi sửa plugin:** tăng `version` trong `plugin.json`, chạy `claude plugin validate`
  rồi commit. Hook `post-commit` chạy `scripts/claude_refresh.py`: mọi bản cài Claude của plugin vừa đổi
  (scope user, project, local ở mọi repo; hồ sơ `~/.claude` và `~/.claude-hand`) được
  `claude plugin marketplace update` và `claude plugin update` lên version nguồn; bản cài ở thư mục không
  còn thì bỏ qua và đếm. Phiên đang mở nạp code mới bằng `/reload-plugins` hoặc mở lại.
- **Đồng bộ sang Codex:** plugin khai báo trong `scripts/codex-sync.json` được hook `post-commit` đưa sang checkout
  `../codex-plugins`, cài lại trong Codex và commit bên đó. `goal-rotation`, `machine-guard`, `naming-conventions` chép nguyên
  (dòng chú thích "bản sinh tự động, sửa ở nguồn"); `dev-workflow`, `summary-first-docs` ở chế độ port: gộp ba chiều từ mốc
  `.codex-sync-base` để giữ phần riêng cho Codex (`$skill`, `DEV_WORKFLOW_ROOT`, `.codex/dev-workflow.toml`), xung đột thì báo
  lỗi, không ghi; port tay xong chạy `python3 scripts/codex_sync.py <plugin> --set-base HEAD`. `pre-push`
  push `codex-plugins` main cùng lúc. Clone mới bật hook một lần: `git -C <thư-mục-repo> config core.hooksPath .githooks`.
  Với plugin chép nguyên, README và CHANGELOG bên Codex cũng sinh tự động, từ `<plugin>/README.codex.md` và
  `<plugin>/plugins/<plugin>/CHANGELOG.md`. Kiểm lệch tay: `python3 scripts/codex_sync.py --check`;
  xem trước bản cài Claude cần cập nhật: `python3 scripts/claude_refresh.py --dry-run`.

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
git -C <thư-mục-repo> commit ...   # hook cập nhật mọi bản cài Claude và bản Codex
```

Claude Code đọc plugin của marketplace kiểu thư mục thẳng từ thư mục nguồn (`readFromFolder` trong
`claude plugin list --json`), nên sửa nội dung chỉ cần `/reload-plugins` hoặc mở lại phiên; tăng `version`
để sổ cài đặt và bản Codex (Codex chép vào cache theo version) cùng cập nhật. Chạy tay khi cần:
`python3 scripts/claude_refresh.py [plugin ...]` (không tên = mọi plugin).
