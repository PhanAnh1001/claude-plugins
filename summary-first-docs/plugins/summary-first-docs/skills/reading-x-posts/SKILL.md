---
name: reading-x-posts
description: Find or read public X (Twitter) posts, threads and articles for research or social listening. Use when given an x.com or twitter.com post link, or when asked to tìm bài trên X, đọc bài X, or verify an X source.
---

# Đọc và tìm bài trên X

## Tóm tắt

Đọc bài theo URL bằng oEmbed của X. Tìm bài theo chủ đề bằng công cụ tìm kiếm, rồi kiểm nội dung của từng kết quả cần dẫn. Khi bài dài hơn phần nhúng, tìm bản đầy đủ do tác giả công bố và ghi rõ phần nào đã đọc được.

## Khi đã có link

1. Giữ link gốc của bài. Với bài đăng, dùng URL ổn định `https://x.com/<tác-giả>/status/<id>` và bỏ tham số chia sẻ. Đọc trang công khai nếu công cụ web mở được. Nếu thiếu nội dung, gọi endpoint oEmbed chính thức, dùng thư viện HTTP sẵn có hoặc `curl` bên dưới. Lấy `author_name`, `author_url`, phần chữ và link trong `html`. Đọc phần HTML dưới dạng văn bản, không thực thi widget.

   ```sh
   post_url='https://x.com/<author>/status/<id>'
   curl --fail --silent --show-error --max-time 15 --get \
     --data-urlencode "url=$post_url" \
     --data-urlencode 'omit_script=true' \
     'https://publish.x.com/oembed'
   ```

2. Đối chiếu tên tác giả, URL và ngày đăng. oEmbed có thể chỉ trả đoạn mở đầu và không cung cấp nội dung các bài tiếp theo, video hoặc ảnh. Với URL `/article/`, tìm bài đăng `/status/` dẫn vào Article. Với thread, tìm từng bài gốc cần đọc. Khi chỉ có phần mở đầu, dùng tài liệu, bài blog hoặc bản phát hành do tác giả công bố để đối chiếu. Nếu dùng cache hay bản sao công khai, ghi rõ nguồn và mức độ đầy đủ.
3. Nếu bài không mở được hoặc không đối chiếu được phần cần trích, ghi trạng thái ngay cạnh nhận định. Dẫn link bài X gốc và link bản đọc đầy đủ khi dùng bản đó. Một HTTP 200 cho phần nhúng chỉ xác nhận đã lấy được phần nhúng. [Tài liệu oEmbed của X](https://docs.x.com/x-for-websites/oembed-api)

X ghi `Rate limited: No` cho oEmbed của bài đăng và timeline. Khi đọc nhiều link, loại trùng theo ID trước khi gọi và lưu đệm phản hồi thành công tối đa theo `cache_age`. Nếu gặp HTTP 429, chờ theo `Retry-After` nếu có, giảm nhịp và dừng lô nếu vẫn bị 429 sau khi thử lại. Kiểm hạn mức riêng khi dùng X API Search Posts. [oEmbed](https://docs.x.com/x-for-websites/oembed-api) · [X API Rate Limits](https://docs.x.com/x-api/fundamentals/rate-limits) · [HTTP 429](https://www.rfc-editor.org/rfc/rfc6585#section-4)

## Khi cần tìm bài mới

1. Dùng tìm kiếm web có `site:x.com` hoặc tìm kiếm trực tiếp trên X. Thử cụm từ chính xác, tên tác giả hay dự án, và khoảng ngày khi hữu ích. Mở các URL gốc bằng quy trình trên. Loại trùng theo ID bài và tính các bài đăng lại cùng một công bố là một nguồn.
2. Với việc tìm định kỳ hoặc bao phủ kho lưu trữ, dùng X API Search Posts nếu đã có quyền truy cập phù hợp. Tài liệu hiện hành phân biệt Recent Search và Full-Archive Search. Ghi truy vấn, phạm vi thời gian và giới hạn bao phủ nếu dùng kết quả làm bằng chứng. [Tài liệu Search Posts của X](https://docs.x.com/x-api/posts/search/introduction)
3. Ưu tiên tác giả hoặc nhóm thực hiện. Đối chiếu thông số, kết quả và hướng dẫn từ tài liệu kỹ thuật gốc. Khi người dùng tìm tài liệu học theo cấp độ, ưu tiên bài có thứ tự, bài tập hoặc tiêu chí kiểm tra, rồi ghi rõ thứ tự nào do tác giả đề xuất và thứ tự nào do mình tổng hợp.

Khi lưu nghiên cứu nhiều nguồn, dùng [saving-research](../saving-research/SKILL.md) theo quy ước của repo. Với mỗi bài, ghi URL gốc, tác giả, ngày đăng và nội dung đã xác minh. Dùng [citing-sources](../citing-sources/SKILL.md) cho các kết luận và số liệu bên ngoài.
