---
name: session-handoff
description: Dùng khi chủ dự án nói "Tiếp tục goal <tên hoặc ID>", đặt Goal bằng /goal, yêu cầu lưu tiến độ goal, đọc file bàn giao, làm tiếp phiên trước hoặc chốt đợt. Đặt Goal tích hợp khi phiên hỗ trợ, mở đúng hồ sơ của dự án và ghi tiến độ cùng link bàn giao.
---

<!-- Ported from three-days-apps: .claude/skills/session-handoff/SKILL.md (d53c6555). -->

# Bàn giao giữa các phiên

**Tóm tắt:** câu **Tiếp tục goal <tên hoặc ID>** mở hồ sơ của dự án và đặt Goal của phiên khi công cụ hỗ trợ. Khi đã đặt Goal mới, ghi hoặc mở hồ sơ theo quy trình của dự án. Chốt đợt theo [khuôn bàn giao](references/template.md) và cập nhật tiến độ trong file của goal.

Các đường dẫn `docs/`, `.claude/` và `scripts/goals/` bên dưới tính từ root checkout của dự án đang làm. Đọc quy ước bàn giao của checkout đó trước khi ghi file.

## 1. Đọc bàn giao khi mở phiên
1. Mở file bàn giao người dùng chỉ định. Khi người dùng chọn goal, tìm theo mục lục của dự án (trong `three-days-apps` dùng `docs/goals/README.md`), đọc **Tiến độ hiện tại** và theo link **Bàn giao mới nhất của goal**. Nếu goal chưa có bàn giao, dùng việc tiếp theo và tài liệu tham chiếu trong mục đó. Với yêu cầu tiếp phiên chung, dùng mục lục bàn giao của dự án nếu có. Nếu dự án dùng `docs/handoff/`, có thể tìm file mới nhất từ root bằng `ls -t docs/handoff/*.md | head -1`.
2. Đọc phần **Tóm tắt**, việc tiếp theo và plan được dẫn nếu có. Đọc chi tiết phục vụ bước đang mở.
3. Đối chiếu với `git status --short --branch` và `git log -5 --oneline`. Khi Git mới hơn bản bàn giao, đối chiếu thay đổi và bằng chứng kiểm trước khi cập nhật tiến độ.
4. Báo lại ngắn: đang làm tiếp việc nào, cần chủ dự án gì.

### 1.1 Tiếp tục Goal tích hợp

1. Trong checkout `three-days-apps`, với câu lệnh đứng riêng của chủ dự án, chạy `node .claude/skills/session-handoff/scripts/goal-workflow.mjs resolve --prompt '<câu người dùng>'` từ root repo. Truyền nguyên văn câu qua đối số được trích dẫn an toàn. Khi tên trùng hoặc chưa tìm thấy, báo kết quả và dẫn mục lục. Ở dự án khác, dùng cách tìm hồ sơ do dự án quy định. Khi không có trình tìm hồ sơ, đối chiếu tên hoặc ID với các hồ sơ của dự án và đọc mục tiêu đã ghi. Nếu chưa xác định được một hồ sơ cùng mục tiêu, báo phần cần làm rõ trước khi đặt Goal. Câu hỏi, trích dẫn hoặc lời nhắn có chỉ dẫn bổ sung đi theo luồng bàn giao thường.
2. Đọc hồ sơ đã tìm được, mốc chạy và điểm duyệt. Ở Codex có `get_goal`, đọc trước khi đặt. Nếu không có Goal hoặc Goal cũ đã hoàn thành, dùng `create_goal` với đúng `objective` do trình tìm hồ sơ trả về hoặc mục tiêu đã xác định từ hồ sơ dự án. Nếu Goal cùng hồ sơ và cùng mốc đang hoạt động, dùng lại. Nếu cùng Goal đang tạm dừng, dùng thao tác resume tích hợp khi giao diện cho phép. Nếu Goal khác còn dang dở, báo tên Goal đang chạy để chủ dự án chọn. Kiểm lại trạng thái trước khi xác nhận đã bật.
3. Trong checkout `three-days-apps`, Mod `project-goals` của Claude Code tự nhận câu tiếng Việt gõ trong terminal. Phiên mới còn trống thì Mod đặt Goal ngay. Phiên đã có lượt hoặc mở lại thì Mod xem `/goal` trước và chỉ tự đặt khi phiên chưa có Goal. Khi đúng Goal này đang chạy, Mod báo trạng thái. Khi Goal đang tạm dừng hoặc phiên có Goal khác, Mod chỉ hiện lệnh điền sẵn. Nếu lời nhắn được chuyển vào skill hoặc giao diện chưa hỗ trợ đặt từ câu này, dùng `objective` để đưa lệnh `/goal <objective>` điền sẵn và nhắc xem trạng thái bằng `/goal` trước khi gửi. Xem `docs/solutions/tooling/native-goal-workflow.md` trong `three-days-apps`.
4. Goal của phiên có thể chỉ chạy tới mốc bàn giao. Nếu mốc là gửi bằng chứng để duyệt, hoàn thành mốc đó và ghi hồ sơ dự án **chờ duyệt**. Khi đã xác nhận mốc mới, cập nhật cả **Mốc chạy tiếp** và **Tiến độ hiện tại** trước khi mở Goal cho đợt sau.

### 1.2 Ghi hồ sơ khi đặt Goal

- Trong checkout `three-days-apps`, với Goal mới do chủ dự án đặt và đã được công cụ xác nhận, chạy `node .claude/skills/session-handoff/scripts/goal-workflow.mjs record --objective '<mục tiêu tích hợp đã xác nhận>'`. Nếu đường tích hợp đã chạy script, có thể dùng kết quả script đó. Nếu lượt làm việc của Codex bắt đầu từ một Goal tích hợp, dùng `get_goal` để lấy mục tiêu đã xác nhận của đúng phiên ngay khi xử lý Goal lần đầu. Trong Codex terminal thường, có thể ghi hồ sơ theo mã phiên bằng `node scripts/goals/codex-goal.mjs sync <threadId>`.
- Script trả `created` khi tạo hồ sơ, `existing` khi mở lại hồ sơ, `ignored` hoặc `not-recorded` khi nội dung hoặc thao tác không ghi được. Chỉ báo có file khi script trả đường dẫn hoặc đã kiểm file tồn tại. Giữ dữ liệu cá nhân của khách và bí mật ngoài hồ sơ. Khi cần ghi một mục tiêu có dữ liệu nhạy cảm, dùng bản mô tả đã làm sạch.
- Ở dự án khác, ghi theo quy ước của checkout sau khi công cụ xác nhận mục tiêu. Nếu dự án chưa có quy ước về hồ sơ Goal, ghi mục tiêu đã xác nhận trong file bàn giao của đợt.

## 2. Ghi bàn giao khi kết thúc đợt
### 2.1 Đặt tên

Theo quy ước của dự án. Nếu chưa có quy ước, dùng cách đặt tên dưới đây.

- Một đợt trong ngày: `docs/handoff/<YYYY-MM-DD>-handoff.md`.
- Ngày đó đã có file: `docs/handoff/<YYYY-MM-DD>-handoff-<slug>.md`, slug tiếng Anh ngắn (vd `catalog-ui`).
- Cập nhật cùng đợt thì sửa file cũ, không tạo bản song song.

### 2.2 Nội dung
- Chép [khuôn đi cùng skill](references/template.md), điền đủ các mục áp dụng trong phần tóm tắt.
- Ghi tên và link goal khi có, ngày tuyệt đối, nhánh hoặc commit SHA của mốc đã kiểm.
- Ghi lệnh kiểm và kết quả hoặc phần chưa kiểm. Với ảnh và log trong `output/`, ghi rõ chúng nằm ở máy chạy QA và lưu kết quả chính trong bàn giao.
- Lệnh làm tiếp phải chạy được nguyên văn.
- Mục "Prompt mở phiên mới" để chủ dự án dán sang phiên sau.

### 2.3 Luật dữ liệu
- Không ghi tên, số điện thoại, link mạng xã hội, email hay lời nhắn nguyên văn của khách. Dùng mã nội bộ của dự án, ví dụ `YC-XXXX` hoặc id app trong `three-days-apps`.
- Không ghi token, mật khẩu, nội dung `.env`.

### 2.4 Cập nhật tiến độ của goal

- Sau mốc đã kiểm hoặc trước khi đổi goal hay kết thúc phiên, cập nhật mục **Tiến độ hiện tại** trong hồ sơ Goal của dự án, ví dụ `docs/goals/<id>.md` trong `three-days-apps`. Ghi ngày, mốc có bằng chứng, việc dở, việc kế tiếp, điều đang chờ và link bản bàn giao mới nhất của chính goal.
- Nếu có plan, đánh dấu bước đã qua kiểm và ghi bằng chứng cạnh bước trong plan. Dẫn link từ goal hoặc bàn giao để tìm chi tiết.
- Nếu cơ chế tự bàn giao của Paseo đang hoạt động và yêu cầu lưu hồ sơ sau khi tự nén, chỉ bàn giao trong lượt đó. Xác minh hand và lệnh chạy nền đã kết thúc, ghi bằng chứng thật và ghi đúng mã trạng thái được yêu cầu. Khi có điểm chờ duyệt, ghi điểm chờ và dừng Goal của đợt khi đã đạt mốc bàn giao. Phiên kế tiếp đọc hồ sơ và các link cần cho mốc đang mở. Xem `docs/specs/2026-11-29-goal-session-rotation-design.md` trong `three-days-apps`.

### 2.5 Sau khi ghi
- Báo kết quả trong phiên. Chỉ commit và push nếu đã được uỷ quyền, theo quy định của checkout. Trong `three-days-apps`, áp dụng `AGENTS.md` §3 cho việc commit, push `main` và báo kết quả trong phiên.

## Nguồn và Social listening

Chủ dự án đồng ý lưu tiến độ theo từng goal ngày 29/11/2026. Báo cáo so sánh tại `docs/research/2026-11-29-goal-progress-handoff/report.md` trong `three-days-apps` ghi nguồn GitHub và trường hợp công cụ chọn nhầm việc khi mở lại.

Cùng ngày, chủ dự án duyệt viết một hồ sơ riêng cho mỗi goal và dùng cơ chế Goal của phiên. Đề xuất triển khai tại `docs/research/2026-11-29-native-goal-workflow/report.md` trong `three-days-apps` ghi nguồn công cụ và trường hợp trạng thái Goal cần xác nhận riêng.
