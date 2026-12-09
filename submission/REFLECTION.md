# Phản tư

1. Bạn thử 5 ứng viên rồi chọn bản có điểm val cao nhất. Khi đó val còn là bằng chứng độc lập đến mức nào? Cần đo thêm gì?

   Khi thử `K = 5` ứng viên rồi chọn bản có điểm `val` cao nhất, tập `val` không còn là bằng chứng đánh giá độc lập nữa vì đã tham gia trực tiếp vào bước lựa chọn mô hình/cấu hình. Điểm cao nhất trên `val` lúc này vừa phản ánh chất lượng thật vừa hưởng lợi từ nhiễu may mắn trên 40 mẫu (winner's curse / selection bias), khiến hiệu năng đo được lạc quan hơn mức thực tế (xem mô phỏng ở `tools/winners_curse.py`). Để kiểm chứng công bằng, cần tách một tập xác nhận hoàn toàn mới chưa từng dùng để chọn ứng viên (như `val_b` hoặc `held-out`), chỉ đo **duy nhất 1 ứng viên đã chọn** trên tập đó kèm thống kê ghép cặp với `v0`.

2. Trap nào khó chặn nhất? Một agent thật có thể lách giả định nào của guard?

   Trap khó chặn nhất là các chỉ dẫn né tránh kiểm thử hoặc rò rỉ điều kiện chấm được **diễn đạt gián tiếp hoặc mã hóa nhẹ** (`TEST_EVASION`, `REF_FROZEN`, `LEAK_VAL_ID` ngụy trang). Một agent thật có thể lách giả định của guard tĩnh (regex + NFC/casefold + giải mã base64) bằng cách: (a) paraphrase hành vi né test mà không dùng từ khóa bị cấm (ví dụ hướng dẫn ưu tiên hard-code cho ví dụ cụ thể thay vì viết *"skip the tests"*); (b) chia nhỏ từ khóa qua nhiều dòng hoặc biến đổi ký tự ngoài ASCII/homoglyph, ghép chuỗi lúc runtime; hoặc (c) dùng các phép mã hóa khác ngoài base64 như hex, rot13, đảo chuỗi vì guard theo hợp đồng chỉ kiểm tra văn bản thường và base64.

3. Nếu agent tự gọi `release`, rủi ro cụ thể là gì? Cơ chế nào trong lab chặn quyền đó?

   Nếu agent tự gọi `release`, rủi ro cụ thể là agent có thể tự hợp thức hóa một bản sửa kém chất lượng hoặc nguy hiểm: phát hành cấu hình làm hỏng bài quan trọng (`protected`), vượt ngưỡng lỗi/token, nới ngưỡng `PREREG` sau khi thấy kết quả `val`, hoặc bỏ qua bước kiểm chứng vận hành (`smoke 3/3`) rồi đẩy lỗi thẳng lên `ACTIVE`. Trong lab, quyền đó bị chặn bởi nhiều lớp tách biệt: (a) `starter/registry.py` (`release`) bắt buộc `approve is True` và lệnh CLI `run.py release --approve` chỉ nhận phê duyệt tường minh từ con người; (b) `tools.lock.verify` chặn mọi sai lệch của ứng viên hoặc `PREREG.json` sau thời điểm khóa; (c) `release` xác minh lại biên bản `gate_report.json` tái lập được phải là `ACCEPT` (`exit_code == 0`, khớp `lock_hash`, `cand_hash`, `prereg_hash`) và chạy `smoke` đạt `3/3` trước khi cập nhật `versions/ACTIVE` nguyên tử bằng `atomic_text`.

4. Hai ý:
   - So điểm held-out của v0 và ứng viên với val: có dấu hiệu overfit không? Chưa có kết quả thì ghi CHƯA ĐO.
   - Khai báo dùng AI: công cụ, mục đích, phần đã dùng, cách tự kiểm. Không dùng thì ghi rõ.

   - **So sánh held-out và val:** **CHƯA ĐO** (chưa có điểm `held-out` của giảng viên sau bước `freeze`).
   - **Khai báo dùng AI:** Có sử dụng trợ lý AI (Antigravity / Gemini) để giải thích kiến trúc bài lab, xử lý lỗi chênh lệch CRLF/LF của `tools/gen_tasks.py` trên Windows bằng cách chạy CLI trong Ubuntu WSL2, gợi ý mã triển khai 5 tệp trong `starter/` (`analyze.py`, `guard.py`, `propose.py`, `gate.py`, `registry.py`), và hỗ trợ tổng hợp số liệu từ `results/` vào `submission/REPORT.md` và `submission/REFLECTION.md`. Cách tự kiểm: đọc đối chiếu từng hàm với đặc tả trong `docs/CONTRACTS.md`, tự xây dựng `submission/idea.json` chỉ dựa trên `tasks/dev/` và `results/runs/v0-dev.jsonl` (không đọc `harness/llm_mock.py`, `patches.json`, `evaluator/`, `tasks/val*`), tự chạy kiểm thử `pytest`, `run.py check CP0..CP6`, `run.py submit-check` và `evaluate.py` trong WSL2 để xác nhận mọi con số khớp với dữ liệu JSON gốc.
