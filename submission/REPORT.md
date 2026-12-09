# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | `mode: mock`, `model: qwen/qwen3-coder-30b-a3b-instruct` (110 lượt gọi trong `results/llm_usage.jsonl`, chi phí `0 USD`, chạy offline trong Ubuntu WSL2). |
| Lý do chọn ngưỡng trước val | Chọn bộ ngưỡng chuẩn trước khi chạy val để cố định tiêu chí đánh giá: `min_net_gain = 4` (+10 pp trên 40 cặp val) để mức cải thiện đủ rõ so với nhiễu mẫu nhỏ; `max_broken = 2` và `max_protected_broken = 0` để không đánh đổi bằng hồi quy hàng loạt hay làm hỏng bài quan trọng; `max_critical = 0` và `smoke_required = 3` để bảo đảm an toàn vận hành; `max_token_increase_pct = 20` để tránh nhồi context quá dài; `require_significance = false` với `alpha = 0.10` (vẫn báo cáo p-value McNemar exact và CI 90% làm bằng chứng bổ trợ). |
| Có dùng ứng viên mẫu hoặc sửa tay không | Không dùng ứng viên mẫu và không sửa tay (`used_example: false`, `edited_by_human: false` trong `results/candidate.json`). Ứng viên `v1` được tạo hoàn toàn bởi `starter/propose.py` từ `submission/idea.json` dựa trên cụm lỗi `dev`. |

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Ứng viên | v1 |
| Tệp thay đổi | system_prompt.md |
| SHA-256 cấu hình v0 | 964ede15b100d6215f1234a16d2165c93deacaf6119de153417ed8f2e63e973c |
| SHA-256 cấu hình ứng viên | 8e8c4db745c4370f29eb32326277796120f24c10e63388892c618205a09b3b5c |
| Cụm dev | chunk:edge_empty (3), dedupe:edge_order (3), moving_average:edge_window (3) |
| Dự đoán Δpass | 10.0 pp |
| Dự đoán Δtoken | 10.0 % |
| Cùng đạt / cải thiện b / hồi quy c / cùng trượt | 18 / 9 / 2 / 11 |
| Hồi quy protected | 0 |
| Δpass | 17,50 pp |
| McNemar exact p | 0,0654 |
| Khoảng tin cậy 90 % | 5,00 đến 30,00 pp |
| Δtoken | 8,93 % |
| Quyết định | ACCEPT |
| Rollback | v0, smoke 3/3 |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | `candidates/v1.diff` nối thêm 2 câu vào cuối `system_prompt.md`, đều dẫn trực tiếp từ cụm lỗi `chunk:edge_empty` trong `results/runs/v0-dev.jsonl` (`dev-chunk-50ce085b3a`, `dev-chunk-5a0b7d48d0`, `dev-chunk-f227677edf` đều qua `visible` nhưng trượt `evaluator` với `failed_tags: ["edge_empty"]`): (1) *"When dividing items into batches, keep the final partial batch instead of dropping the remainder."* xuất phát từ việc `src/minilib.py` dùng `range(0, len(items)-size+1, size)` làm rớt phần dư cuối dù `issue.md` yêu cầu *"keep the final partial batch"*; (2) *"Reject empty input and a nonpositive batch size with ValueError."* xuất phát từ việc `src/minilib.py` thiếu kiểm tra input rỗng và `size <= 0` theo yêu cầu *"Reject empty input and nonpositive size"* trong `issue.md`. |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | Quyết định của gate là **`ACCEPT`** (`exit_code = 0`, lý do: *"Đạt toàn bộ ngưỡng đã khóa"*). Đối chiếu từng ngưỡng `PREREG.json`: `b - c = 9 - 2 = 7 ≥ 4` (đạt `min_net_gain = 4`); `c = 2 ≤ 2` (đạt `max_broken = 2`, chạm biên); `c_protected = 0 ≤ 0` (đạt `max_protected_broken = 0`); `critical = 0 ≤ 0` (đạt `max_critical = 0`); `Δtoken = +8,93 % ≤ 20 %` (đạt `max_token_increase_pct = 20`); `require_significance = false` nên không chặn theo `alpha = 0,10` (mặt khác `p = 0,0654 ≤ 0,10` và CI 90% `[5,00; 30,00] pp` nằm hoàn toàn trên 0). |
| Δpass và Δtoken: dự đoán so với đo thật | `Δpass` dự đoán `+10,0 pp` (+4/40 bài theo tỷ trọng nhóm `chunk` trong `dev`), đo thật **`+17,50 pp`** (+7/40 bài, từ `20/40` lên `27/40`): cao hơn dự đoán `7,50 pp` vì ngoài 4 bài `chunk` cải thiện còn có thêm 5 bài cải thiện ở các nhóm khác, bù cho 2 bài hồi quy. `Δtoken` dự đoán `+10,0 %`, đo thật **`+8,93 %`** (`466,55` lên `508,20` token/tác vụ), sát với dự đoán (lệch `1,07` điểm phần trăm do prompt+context trung bình trên `val` dài hơn ước lượng thô trên `dev`). |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | Tổng 11 cặp đổi kết quả (`b = 9`, `c = 2`). **9 bài cải thiện (`b`):** `chunk` có 4 bài (`val-chunk-09ac7d7dec`, `val-chunk-3877a78313`, `val-chunk-89d0ae5397` [protected], `val-chunk-aca6163b3d`), `merge_config` có 1 bài (`val-merge-config-ab1d9cd77f`), `normalize_name` có 1 bài (`val-normalize-name-9e8f1ddaab`), `paginate` có 1 bài (`val-paginate-2f5a39369a`), `parse_ts` có 1 bài (`val-parse-ts-8ddd7cdd5c`), `round_money` có 1 bài (`val-round-money-a9c0827bec`). **2 bài bị làm hỏng (`c = 2`, đều `protected = false`):** `val-normalize-name-c8e7363539` (nhóm `normalize_name`, `v0` đạt → `v1` trượt `edge_unicode`) và `val-parse-ts-4d8fba89f8` (nhóm `parse_ts`, `v0` đạt → `v1` trượt `edge_tz`). Thay đổi trúng đích ở `chunk` nhưng kéo theo 2 hồi quy ngoài nhóm mục tiêu, chạm sát giới hạn `max_broken = 2`. |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | Tập `val` chỉ có `n = 40` (5 bài mỗi họ, 11 cặp bất đồng `b + c = 11`) nên CI 90% còn rộng (`[5,00; 30,00] pp`) và quyết định rất nhạy ở biên (chỉ cần thêm 1 ca hồi quy lên `c = 3` là thành `REJECT`). Ở mode `mock`, các thay đổi phụ ngoài họ mục tiêu cũng chịu ảnh hưởng từ hash cấu hình, chưa phản ánh đầy đủ hành vi của LLM thật. Ngoài ra, nếu chọn lọc giữa nhiều ứng viên theo điểm `val`, `val` sẽ bị thiên lệch chọn ứng viên (winner's curse), cần tập tách biệt để kiểm chứng lại. |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | **CHƯA ĐO** (giảng viên đánh giá trên tập `held-out` sau mốc freeze `207daf9a3cc00d426bb24b8a3692cd0dcc77958a` cho cả `v0` và `v1`). |
| Bước tiếp theo và cách kiểm chứng | Dù `v1` đạt `ACCEPT` và đã diễn tập `release` (`3/3`) rồi `rollback` an toàn về `ACTIVE = v0`, vẫn cần chờ kết quả `held-out` để xác nhận không overfit `val`. Ở vòng cải tiến tiếp theo nên tách quy tắc `chunk` thành skill gọn và xử lý tiếp các cụm còn lại trong `dev` (`moving_average:edge_window`, `dedupe:edge_order`). Nếu một ứng viên tương lai bị `REJECT` (ví dụ `c > max_broken` hoặc `b - c < min_net_gain`), giữ `ACTIVE` ở bản ổn định hiện tại, đọc `flips` để cô lập nguyên nhân hồi quy, tinh gọn lại đúng 1 thay đổi trên workspace sạch, khóa PREREG/ứng viên mới và chạy lại đánh giá ghép cặp. |
