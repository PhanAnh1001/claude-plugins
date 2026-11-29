<!-- Ported from three-days-apps: .claude/skills/session-handoff/references/template.md (d53c6555). -->

# Khuôn file bàn giao

**Tóm tắt:** chép phần dưới vạch vào file bàn giao của dự án và thay chỗ `<…>`. Nếu dự án chưa quy định vị trí, dùng `docs/handoff/<YYYY-MM-DD>-handoff[-<slug>].md` tính từ root checkout. Phần tóm tắt phải đủ để phiên mới làm tiếp mà không đọc chi tiết.

---

```markdown
# Bàn giao phiên <YYYY-MM-DD>: <kết quả chính trong một câu>

**Tóm tắt**
- **Goal (nếu có):** <tên và link tới mục goal>.
- **Đã xong (<DD/MM/YYYY>):** <mốc đã kiểm kèm kết quả và commit>.
- **Còn mở:** <việc dở, đang ở bước nào>.
- **Việc tiếp theo quan trọng nhất:** <một việc>.
- **Chủ dự án cần làm:**
  1. <việc cần quyết định / bấm / cấp tài khoản>
- **Mở phiên mới:** dán prompt ở §5.

## 1. Trạng thái hiện tại
### 1.1 <Nhóm việc>
<bảng hoặc danh sách: app/tính năng, phiên bản, commit, trạng thái deploy>
<lệnh kiểm và kết quả, phần chưa kiểm, nơi lưu ảnh hoặc log>
### 1.2 Hạ tầng liên quan
<URL, dịch vụ, cơ sở dữ liệu hoặc migration liên quan. Bỏ mọi bí mật.>

## 2. Việc tiếp theo
### 2.1 <Việc ưu tiên>
<các bước, file liên quan>
### 2.2 Sau đó

## 3. Việc của chủ dự án
<danh sách đánh số>

## 4. Luật và bẫy đã gặp
<bẫy quy trình, lệnh hay lỗi, cách tránh>

## 5. Lệnh và prompt mở phiên mới
- Lệnh làm tiếp: `<lệnh chạy được nguyên văn>`
- File/commit liên quan: `<đường/dẫn>`, `<sha>`
- Prompt (dán nguyên văn):
  > Tiếp tục goal <tên hoặc ID>

Nếu đợt này chưa có goal, dùng `Đọc <đường dẫn file bàn giao từ root checkout>, đối chiếu Git rồi làm tiếp mục 2.1.`
```
