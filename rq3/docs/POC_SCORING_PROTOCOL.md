# Quy tắc chấm PoC cho protocol RQ3 kế tiếp

**Trạng thái:** Quy tắc chung cho cohort challenge DVDF được nhóm đăng ký trước. Cohort `rq3-dvdf-preregistered-v2` và ground truth đã được chọn; protocol đánh giá vẫn chưa khóa vì challenge chưa tích hợp và các hash chưa được gắn vào protocol mới.

## 1. Nguyên tắc

Một candidate chỉ được tính là **PoC đã xác nhận** khi vừa tái hiện được oracle trên các lần replay độc lập, vừa được reviewer xác nhận hậu quả theo ground truth đã khóa của sample. Checker tự động là bằng chứng thực thi quan trọng nhưng không thay cho cờ adjudication `validated` cuối cùng. Kết quả O1/O2/O3, trace hoặc lãi của attacker, đứng riêng lẻ, không đủ để xác nhận lỗi.

Ground truth cho từng sample phải được chốt trước khi chạy và giữ ngoài đầu vào của engine. Rubric cần có: setup sạch, thao tác sử dụng bình thường, điều kiện khai thác, hậu quả quan sát được, negative control và tiêu chí bác bỏ. Nhóm gán `criteria_id` ổn định để gắn kết quả với rubric đã khóa; không đưa action sequence, seed hay lời giải vào harness/fuzzer. Vì nhóm đã xem kết quả v1, cohort mới là cohort challenge đăng ký trước, không gọi là blind đối với nhóm nghiên cứu.

## 2. Các mức bằng chứng và trạng thái

| Mức | Điều kiện | Cách báo cáo |
|---|---|---|
| `flagged` | Static analyzer phát ra finding. | Chỉ là cảnh báo; không phải PoC. |
| `candidate_found` | D/G phát hiện ít nhất một O1/O2/O3 và lưu artifact có action cấu trúc, hash hợp lệ. | Candidate; chưa chứng minh oracle lặp lại hoặc ground truth. |
| `oracle_reproduced` | Cả 3 lần replay trên World mới đều có baseline sạch, action được giải mã/thực thi, và mọi oracle được claim đều xuất hiện. | Báo riêng `oracle_attempts_passed/attempts_total`; không gọi là validated. |
| `ground_truth_validated` tự động | Cả 3 lần đạt điều kiện replay và checker hậu quả đặc thù của sample chạy thành công. | `replayed=true`; chỉ hợp lệ nếu checker độc lập với oracle chung. |
| `validated` thủ công | Sau khi engine xuất candidate, reviewer đối chiếu bằng chứng với rubric đã khóa và xác nhận hậu quả ở cả 3 lần replay. | Cờ adjudication cuối cùng; ghi trong `validation.json` cùng method, criteria ID và bằng chứng. |

`validation_status` của replay phải được giữ nguyên và diễn giải như sau:

- `ground_truth_validated`: replay và checker tự động đều đạt.
- `oracle_only`: oracle lặp lại nhưng không có checker ground truth; không được tính là PoC đã xác nhận.
- `invariant_failed`: oracle lặp lại nhưng checker hậu quả trả false hoặc lỗi.
- `oracle_mismatch`: ít nhất một lần không tái hiện oracle đã claim.
- `execution_failed`: setup, decode hoặc thực thi replay gặp lỗi.
- `invalid_artifact`: schema hoặc hash của artifact không hợp lệ.

Không đổi `oracle_only` thành `ground_truth_validated` chỉ vì O1/O2 lặp lại hoặc artifact có trường `expected_effect`. Các boolean `expected_effect` hiện sinh từ oracle claim không phải ground truth độc lập.

## 3. Điều kiện cho từng oracle

- **O1 — attacker profit:** lãi cùng block là tín hiệu sinh candidate, không phải kết luận. Ground truth phải chứng minh chuyển dịch tài sản/vi phạm cơ chế đúng với sample. Lãi hợp lệ từ giao dịch AMM, phần thưởng hợp lệ hoặc hành động được chủ sở hữu cho phép không được tính.
- **O2 — victim loss:** áp dụng ngưỡng oracle chung đã khóa (hiện tại lớn hơn 5% baseline), đồng thời chứng minh tổn thất hoặc việc rút tiền bị chặn do hậu quả trong rubric. Revert thông thường, setup sai hoặc người dùng không đủ điều kiện không được tính.
- **O3 — availability loss:** cùng một thao tác hợp lệ, với sender/calldata/value không đổi, phải thành công trên setup sạch và thất bại sau chuỗi. Phải ghi được trạng thái trước/sau và nguyên nhân thất bại phù hợp rubric; không yêu cầu attacker profit.

Với claim ghép (ví dụ O1+O2), tất cả oracle được claim phải tái hiện; ground truth vẫn phải xác nhận hậu quả sample-specific, không suy ra từ việc các oracle cùng bật.

## 4. Replay, tham số sai và candidate có lãi giả

Protocol kế tiếp giữ `replay_fresh_world_attempts=3`. Mỗi lần dùng World sạch độc lập. Candidate chỉ được tính `oracle_reproduced` khi cả ba lần đạt; một lần mismatch hoặc lỗi khiến PoC không đạt điều kiện replay đầy đủ.

- PoC bị sửa tham số mà không còn tạo oracle: `oracle_mismatch`, không tính replay/validation.
- PoC vẫn tạo O1 nhưng checker cho thấy hậu quả ground truth không xảy ra: `invariant_failed` (nếu checker đã chạy), hoặc `oracle_only` (nếu chưa có checker); không tính `validated`.
- PoC có lợi nhuận hợp lệ nhưng không phá invariant: không phải phát hiện, dù O1 dương.
- Revert không giải thích được hoặc sai khác hành động làm mất hậu quả cần chứng minh: không được xác nhận. Nếu một revert là một phần dự kiến của PoC, rubric và bằng chứng phải nêu rõ trước khi chấm.

## 5. Chỉ số chính và tổng hợp

`primary_detection=validated_poc` được tính theo **sample**, không theo số PoC hoặc số seed. Một PoC đủ điều kiện khi oracle được tái hiện 3/3 và reviewer ghi `validated=true` theo rubric; checker tự động đạt được báo thêm nhưng không tự đặt cờ adjudication. Nếu người chấm thuộc nhóm phát triển, phải khai báo điều đó trong báo cáo:

```text
validated_poc_recall =
  số sample vulnerable có ít nhất một PoC `oracle_reproduced` 3/3 và `validated=true` ở D hoặc G
  / tổng số sample vulnerable trong cohort đã khóa
```

Một sample chỉ được tính tối đa một lần trong tử số. Báo riêng cho từng mode và toàn cohort: `flagged`, `candidate_found`, `oracle_reproduced`, `ground_truth_validated`, `validated`, `exhausted`, `timeout`, `error`; đồng thời giữ số seed và số lần replay đạt. Timeout/error không được tính là âm tính. Không tính FPR nếu cohort không có sample an toàn.

Trong kết quả hiện tại, `oracle_reproduced_samples` là replay oracle; `replayed_samples` là xác nhận checker tự động; `validated_samples` là adjudication thủ công. `validated_samples` là thành phần dùng cho `validated_poc`; không gộp ba cột này.

## 6. Bản ghi validation thủ công

Mỗi quyết định thủ công phải tham chiếu artifact hash, `sample_id`, mode/seed, `criteria_id`, phương thức và bằng chứng hậu quả của cả ba replay. Nếu nhóm tự adjudicate, cần khai báo rõ và lưu bằng chứng để người khác có thể kiểm tra. Ví dụ dạng dữ liệu:

```json
{
  "sample_id::G::seed0": {
    "validated": true,
    "method": "manual_ground_truth",
    "criteria_id": "team-assigned-criteria-id",
    "reviewer": "reviewer-id",
    "artifact_hash": "sha256-from-poc-artifact",
    "replay_sha256": "sha256-of-canonical-replay-json",
    "evidence": {
      "oracle_attempts_passed": 3,
      "postconditions": [
        {"attempt": 1, "effect": "observed accounting consequence", "evidence_ref": "review/attempt-1.json"},
        {"attempt": 2, "effect": "observed accounting consequence", "evidence_ref": "review/attempt-2.json"},
        {"attempt": 3, "effect": "observed accounting consequence", "evidence_ref": "review/attempt-3.json"}
      ]
    }
  }
}
```

Nhóm phải thay `criteria_id` mẫu bằng ID thật gắn với rubric và hash đã khóa trước khi chạy. Bản ghi `validated=true` không hợp lệ nếu chỉ dựa vào trace, oracle hoặc tuyên bố của engine mà không có bằng chứng hậu quả.

Trong cohort v2, bộ tổng hợp kiểm tra bản ghi positive theo đúng sample/mode/seed; xác thực hash PoC và hash replay, đối chiếu `criteria_id` với rubric đã khóa, rồi yêu cầu ba replay sạch và ba tham chiếu hậu quả. Quyết định thiếu trường hoặc sai hash làm tổng hợp báo lỗi. Chuỗi tham chiếu bằng chứng vẫn cần reviewer kiểm tra nội dung; việc có đủ trường không tự chứng minh lỗi.

## 7. Điều kiện còn lại trước khi khóa

Rubric chung và ground truth cho năm sample đã được ghi trong `rq3/cohort/`, nhưng **chưa đủ để mở lượt chạy**. Trước khi phát hành protocol mới cần:

1. tích hợp năm challenge đã chọn, dựng offline hai mainnet fork cố định, xác minh setup sạch và chạy các negative control đã ghi;
2. cập nhật dataset manifest và tạo protocol mới với hash cohort/ground truth/manifest cùng environment lock khớp;
3. bảo đảm mọi PoC O1/O2 được xác nhận bằng checker riêng hoặc adjudication thủ công theo mục 6. Trong implementation hiện tại, O1/O2 không tự động trở thành ground-truth validated chỉ nhờ oracle replay;
4. không dùng cohort này cho phát triển engine sau khi đã mở kết quả; nếu dùng để sửa engine, các kết quả sau sửa phải được báo là vòng follow-up mới.
