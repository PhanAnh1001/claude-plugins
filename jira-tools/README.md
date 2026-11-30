# jira-tools

Marketplace Claude Code tự host (`jira-tools-local`) chứa plugin **jira-tools**: CLI Jira Server
(REST v2, xác thực PAT Bearer) dùng chung cho nhiều dự án trên cùng một host. Chỉ dùng thư viện
chuẩn Python, chạy bằng mọi `python3` ≥ 3.9.

Từ bản 1.2.0 có lệnh `jira-cli report` (thu việc đã làm / sẽ làm trong tuần từ Jira và git;
`--json` in dữ liệu, `--input FILE` chỉ render báo cáo đã soạn) và skill `weekly-report`
(gõ `/jira-tools:weekly-report [done|plan|all] [YYYY-MM-DD]` hoặc chat "báo cáo tuần") tạo 4 báo cáo tuần: chi tiết và tóm tắt đã làm, chi tiết và tóm tắt sẽ làm.

## Thay đổi

- **1.4.0** (2026-11-30): lệnh `jira-cli version update --name TÊN` đổi tên, ngày, mô tả
  hoặc đánh dấu `--released`/`--unreleased` cho version tìm theo tên; chỉ gửi field được truyền,
  không thấy version thì thoát 2; `--dry-run` in `PUT .../version/<id>` mà không tra id.
- **1.3.0** (2026-11-30): lệnh `jira-cli version list|create` (version/fixVersion của dự án;
  `create` không tạo trùng tên) và cờ `--fix-version NAME` (lặp được) cho `create` và `update`
  (`update` chỉ thêm version, không gỡ version đang có).

## Bố cục

```
.claude-plugin/marketplace.json
plugins/jira-tools/
  .claude-plugin/plugin.json
  bin/jira-cli                 điểm vào CLI
  lib/jira_tools/              mã nguồn
  config/jira.example.json     mẫu hư cấu; bản thật config/jira.json bị gitignore
  config/secrets.example.json  mẫu PAT; bản thật config/secrets.json bị gitignore
  certs/                       CA bundle (*.pem bị gitignore)
  scripts/build-ca-bundle.sh   dựng lại CA bundle
  scripts/session-start.sh     SessionStart hook
  hooks/hooks.json
  skills/jira/SKILL.md         hướng dẫn dùng CLI cho Claude
  skills/weekly-report/        skill soạn 4 báo cáo tuần từ `jira-cli report`
tests/                         pytest
```

## Cài đặt

```sh
claude plugin marketplace add <đường-dẫn-repo>/jira-tools
claude plugin install jira-tools@jira-tools-local
```

Với marketplace kiểu thư mục, `claude plugin list` báo plugin được đọc thẳng từ thư mục
`plugins/jira-tools` của repo này: sửa `config/jira.json` ở repo có hiệu lực từ phiên kế tiếp
(hoặc `/reload-plugins`), không cần cài lại. Lúc cài, Claude Code vẫn chép một bản vào
`~/.claude/plugins/cache/jira-tools-local/jira-tools/<version>`.

## Cấu hình

- `config/jira.json` (bị gitignore, vì chứa host, mã dự án, tên repo và id customfield của tổ
  chức): `profiles` (host), `default_profile`, `projects` (mỗi dự án có `profile`, `repos`,
  `create_defaults`, `fields`, tuỳ chọn `report.title` là tên in ở đầu báo cáo tuần). Tạo từ mẫu hư cấu rồi sửa giá trị:

  ```sh
  cp plugins/jira-tools/config/jira.example.json plugins/jira-tools/config/jira.json
  ```

  Thiếu file này thì CLI thoát 2 kèm hướng dẫn trên; SessionStart hook chỉ in một dòng nhắc,
  không chặn phiên. Muốn để config ngoài plugin: đặt `JIRA_TOOLS_CONFIG_DIR` trỏ tới thư mục chứa
  `jira.json` (và `secrets.json` nếu dùng). Chi tiết và thứ tự ưu tiên env: `skills/jira/SKILL.md`.
- PAT: `JIRA_PAT` > `config/secrets.json` > macOS Keychain (`keychain_service` của profile).
- CA: nếu host Jira chỉ gửi leaf cert (thiếu CA trung gian), dựng bundle riêng bằng
  `plugins/jira-tools/scripts/build-ca-bundle.sh [URL_CA_TRUNG_GIAN]` (hoặc biến
  `JIRA_CA_INTERMEDIATE_URL`; mặc định GlobalSign AlphaSSL CA 2025). Script lấy certifi qua
  `python3 -m certifi`, `uv` hoặc `pip --user`. Không bao giờ tắt verify.

## File bị gitignore

`config/jira.json`, `config/secrets.json` và `certs/*.pem` không vào Git, nhưng **vẫn được
chép** vào bản cache khi cài từ marketplace kiểu thư mục (đã kiểm: bước cài không áp
`.gitignore`). Một máy mới clone repo sẽ không có các file này: tạo `config/jira.json` từ mẫu,
chạy `scripts/build-ca-bundle.sh` nếu cần và lưu PAT vào Keychain trước khi dùng; sau đó tăng
`version` và `claude plugin update` để bản cache nhận file.

## Kiểm thử

```sh
uvx pytest -q tests
uvx ruff check .
```
