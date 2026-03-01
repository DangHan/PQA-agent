# PQA SharePoint Agent – Xử lý và Logic Hệ thống

Tài liệu mô tả chi tiết quy trình xử lý, kiến trúc và logic của hệ thống PQA SharePoint Agent, phục vụ thuyết trình và viết tài liệu kỹ thuật.

---

## 1. Tổng quan hệ thống

### 1.1 Mục đích

PQA SharePoint Agent là AI Agent hỗ trợ **tự động kiểm tra sản phẩm release** trên SharePoint theo input chuẩn. Hệ thống:

- Duyệt thư mục Deliverables trên SharePoint
- Kiểm tra thời gian commit, DD, Source, IT/ST, User Guide, Release Note
- Gửi email cảnh báo khi có vi phạm
- Trả về báo cáo PASS/FAIL với tỷ lệ hoàn thành tiêu chí (health_score)

### 1.2 Kiến trúc tổng thể

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│   User Input    │────▶│  LangGraph       │────▶│  PQA Report     │
│   (Chat/API)    │     │  Workflow        │     │  (PASS/FAIL)    │
└─────────────────┘     └──────────────────┘     └─────────────────┘
                                 │
        ┌────────────────────────┼────────────────────────┐
        ▼                        ▼                        ▼
┌───────────────┐    ┌───────────────────┐    ┌─────────────────┐
│ LLM Parser    │    │ SharePoint/Mock    │    │ Validators      │
│ (ProjectSpec) │    │ (list files)       │    │ (6 categories)  │
└───────────────┘    └───────────────────┘    └─────────────────┘
```

---

## 2. Luồng xử lý chính (Workflow)

Workflow sử dụng **LangGraph** (StateGraph) với các node tuần tự và điều kiện rẽ nhánh.

### 2.1 Sơ đồ luồng (Flow Diagram)

```
                    ┌─────────────────┐
                    │  receive_input   │
                    └────────┬────────┘
                             │
                             ▼
                    ┌─────────────────┐
                    │ parse_input_llm │
                    └────────┬────────┘
                             │
              ┌──────────────┼──────────────┐
              │              │              │
              ▼              ▼              ▼
    ┌─────────────┐  ┌──────────────┐  ┌─────────────┐
    │request_more │  │traverse_     │  │handle_error │
    │_info (END)  │  │sharepoint    │  │→aggregate   │
    └─────────────┘  └──────┬───────┘  └─────────────┘
                            │
              ┌─────────────┼─────────────┐
              │             │             │
              ▼             ▼             │
    ┌─────────────┐  ┌──────────────┐    │
    │request_more │  │classify_files│    │
    │(project not │  └──────┬───────┘    │
    │ found)      │         │            │
    └─────────────┘         ▼            │
                    ┌──────────────┐     │
                    │run_validations│     │
                    └──────┬───────┘     │
                           │             │
                           ▼             │
                    ┌──────────────┐     │
                    │aggregate_   │◀─────┘
                    │result       │
                    └──────┬──────┘
                           │
                           ▼
                    ┌──────────────┐
                    │decision_and_ │
                    │notify (END)  │
                    └──────────────┘
```

### 2.2 Chi tiết từng bước

| Bước | Node | Mô tả |
|------|------|-------|
| 1 | `receive_input` | Chuẩn hóa input, kiểm tra rỗng |
| 2 | `parse_input_llm` | Parse văn bản tự do → ProjectSpec (LLM hoặc fallback regex) |
| 3 | `check_if_spec_complete` | Phân nhánh: thiếu thông tin → REQUEST_MORE_INFO; đủ → traverse_sharepoint; lỗi → handle_error |
| 4 | `traverse_sharepoint` | Duyệt thư mục Deliverables/{project}/Release_N, lấy danh sách file |
| 5 | `classify_files` | Phân loại file theo category (DD, Source, IT/ST, User Guide, Release Note) |
| 6 | `run_validations` | Chạy từng validator cho từng release |
| 7 | `aggregate_result` | Tổng hợp kết quả, tính health_score, tạo PQAReport |
| 8 | `decision_and_notify` | Gửi email cảnh báo (nếu có) và trả report |

---

## 3. Parse Input (LLM / Fallback)

### 3.1 Logic chọn parser

```
if not có LLM API key:
    if input ngắn (< 80 ký tự) hoặc không có "🔹":
        → Dùng fallback (regex) ngay
    else:
        → Gọi LLM
else:
    → Luôn thử LLM trước
    → Nếu LLM lỗi: fallback
```

### 3.2 Output: ProjectSpec

```python
ProjectSpec:
  - project_name: str       # Tên dự án, ví dụ "DEMOPROJ"
  - time_range: str | None  # Thời gian thực hiện
  - scope: str | None       # Scope: DD, Coding, UT, IT, ST
  - releases: List[ReleaseSpec]

ReleaseSpec:
  - name: str               # Tên release, ví dụ "Release 1 – DD"
  - release_date: date      # Ngày release (YYYY-MM-DD)
  - deliverables: List[str]  # Sản phẩm bàn giao: Detail Design (DD), Source code, IT report, ...
```

### 3.3 Validate ProjectSpec

Trước khi tiếp tục, hệ thống kiểm tra:

- `project_name` không rỗng hoặc "unknown"
- Có ít nhất 1 release
- Mỗi release có: `name`, `release_date`, `deliverables` (không rỗng)

Nếu thiếu → trả `REQUEST_MORE_INFO` với prompt yêu cầu bổ sung.

---

## 4. Traverse SharePoint

### 4.1 Chế độ Mock vs SharePoint thật

| Điều kiện | Chế độ |
|-----------|--------|
| Không có `AZURE_CLIENT_ID` hoặc `SHAREPOINT_DRIVE_ID` | Mock |
| `USE_MOCK_GRAPH=true` | Mock |
| Có đủ Azure config | SharePoint thật |

### 4.2 Cấu trúc thư mục

```
Deliverables/
  └── {project_name}/
        ├── Release_1/
        ├── Release_2/
        └── Release_3/
```

### 4.3 Ánh xạ tên release → thư mục

Hệ thống dùng **tên release** để xác định thư mục, không dùng thứ tự trong danh sách:

- Hàm `_release_folder_from_name(rel_name, index)` tách số từ tên (regex: `Release[\s_]*(\d+)`)
- Ví dụ: "Release 2 – Trước UAT" → `Release_2`, "Release 1 – DD" → `Release_1`
- Nếu không match → fallback `Release_{index+1}` (theo thứ tự)

**Lý do**: Khi user chỉ nhập "Release 2 – Trước UAT" (1 release), hệ thống phải tìm file trong `Release_2`, không phải `Release_1`.

### 4.4 Kiểm tra dự án tồn tại

- **Mock**: So sánh `project_name` với danh sách dự án từ mock uploads hoặc `VALID_PROJECTS` trong env.
- **SharePoint thật**: Gọi API list projects trong Deliverables.

Nếu không tìm thấy dự án → `project_not_found` → `REQUEST_MORE_INFO` với prompt gợi ý tên dự án hợp lệ.

### 4.5 Output

```
release_files: List[List[FileMetadata]]
  - Mỗi phần tử là danh sách file của 1 release
  - FileMetadata: id, name, path, size, last_modified_datetime, download_url, ...
```

---

## 5. Phân loại file (Classifier)

### 5.1 Quy tắc phân loại

| Category | Điều kiện nhận diện |
|----------|---------------------|
| **Release Note** | Tên chứa "release note", "release_note" |
| **DD** | Tên chứa "dd" + "design" (hoặc "detaildesign", "dbdesign", "apidesign") |
| **Source** | Đuôi `.zip` |
| **IT/ST** | Tên chứa "it" + "report", "st report", "test evidence", ... |
| **User Guide** | Tên chứa "user guide", "huong dan", "tài liệu hướng dẫn" |

### 5.2 Thứ tự ưu tiên

Một file có thể match nhiều category; hệ thống gán **match đầu tiên** theo thứ tự: Release Note → DD → Source → IT/ST → User Guide.

### 5.3 Output

```python
release_classified: List[Dict[Category, List[FileMetadata]]]
  # Mỗi release: { "DD": [...], "Source": [...], "IT/ST": [...], ... }
```

---

## 6. Validation (Release-based)

### 6.1 Scope theo release

Mỗi release chỉ validate **những hạng mục có trong deliverables** của release đó. Hàm `get_expected_deliverables(release)` parse chuỗi deliverables để xác định:

| Key | Điều kiện nhận diện |
|-----|---------------------|
| `dd` | "detail design", "dd" + "design" |
| `db_design` | "db design", "database design" |
| `api_design` | "api design" |
| `source` | "source" + ("code" hoặc "zip") |
| `it_report` | "it" + "report" |
| `st_report` | "st" + "report" |
| `test_evidence` | "test" + "evidence" |
| `user_guide` | "user guide", "huong dan", "tài liệu hướng dẫn" |
| `release_note` | "release note" |

### 6.2 Thứ tự chạy validator

Với mỗi release:

1. **Overview** (luôn chạy): `validate_commit_time`
2. **DD** (nếu có trong scope): `validate_dd`
3. **Source** (nếu có): `validate_source`
4. **IT/ST** (nếu có): `validate_it_st`
5. **User Guide** (nếu có): `validate_user_guide`
6. **Release Note** (nếu có): `validate_release_note`

### 6.3 Chi tiết từng validator

#### 6.3.1 Overview (validate_commit_time)

- **Mục đích**: Kiểm tra sản phẩm được commit trước ngày release ≥ 1 ngày.
- **Logic**:
  - Nếu release có deliverables nhưng không có file → `NO_DELIVERABLES` (Critical)
  - Với mỗi file: `last_modified_datetime < release_date` (chỉ so sánh date)
  - Nếu `last_modified_datetime` là None → `COMMIT_LATE`

#### 6.3.2 DD (validate_dd)

- **Mục đích**: Kiểm tra file DD/DB Design/API Design đúng format, naming, Record of Change, A1.
- **Logic**:
  - Nếu không có DD trong scope → PASS (không thêm vào results)
  - Kiểm tra file có đúng quy ước tên: `{PROJECT}_{Feature}_{Version}.xlsx`
  - Kiểm tra có sheet Record of Change và nội dung bắt đầu A1
  - Nếu thiếu file bắt buộc → `MISSING_FILE`

#### 6.3.3 Source (validate_source)

- **Mục đích**: Có zip source code và zip phải có mật khẩu.
- **Logic**:
  - Không có zip → `MISSING_FILE`
  - Zip không có mật khẩu → `ZIP_NOT_PASSWORD_PROTECTED`

#### 6.3.4 IT/ST (validate_it_st)

- **Mục đích**: Kiểm tra IT report, ST report, Test evidence, Record of Change, A1, test case Pass.
- **Logic**:
  - Thiếu IT report → `MISSING_IT_REPORT`
  - Thiếu ST report → `MISSING_ST_REPORT`
  - Thiếu Test evidence → `MISSING_TEST_EVIDENCE`
  - Excel thiếu Record of Change → `NO_RECORD_OF_CHANGE`
  - Test case Fail hoặc Not Tested → `TEST_CASE_FAIL_OR_NOT_TESTED`

#### 6.3.5 User Guide (validate_user_guide)

- **Mục đích**: Có file User Guide.
- **Logic**: Thiếu file → `MISSING_FILE`

#### 6.3.6 Release Note (validate_release_note)

- **Mục đích**: Có Release Note và nội dung liệt kê đủ sản phẩm bàn giao.
- **Logic**: Thiếu file hoặc thiếu sản phẩm trong nội dung → `MISSING_FILE`, `MISSING_IN_RELEASE_NOTE`

### 6.4 Severity và Status

| Severity | Ví dụ code |
|----------|------------|
| Critical | MISSING_FILE, NO_DELIVERABLES, COMMIT_LATE, ZIP_NOT_PASSWORD_PROTECTED, ... |
| Major | NO_RECORD_OF_CHANGE, BAD_NAMING, MISSING_IN_RELEASE_NOTE |
| Minor | CONTENT_NOT_A1, READ_ERROR |

**Status release**: Critical → FAIL; Major only → WARNING; Minor only → PASS.

### 6.5 Tính total_checks, failed_checks, health_score (mỗi release)

```python
# Chỉ đếm Overview khi nó có violations (fail); khi pass thì loại khỏi total
total_checks = len([r for r in results if r.category != OVERVIEW or r.violations])
if total_checks == 0:
    total_checks = len(results)

failed_checks = len([r for r in results if not r.passed])

# health_score per release (chỉ dùng cho hiển thị từng release)
health_score = int((passed_count / len(results)) * 100) if results else 100
```

---

## 7. Aggregate Result

### 7.1 Tính validation_summary (project-level)

```python
total = sum(r["total_checks"] for r in releases)
passed = sum(r["total_checks"] - r["failed_checks"] for r in releases)
failed = sum(r["failed_checks"] for r in releases)
health_score = int((passed / total) * 100) if total else 0
```

### 7.2 Overall status

```python
if fail_count > 0:
    overall = "FAIL"
elif warning_count > 0:
    overall = "WARNING"
else:
    overall = "PASS"
```

### 7.3 Category status (PASS/FAIL/N/A)

- **N/A**: Hạng mục không nằm trong scope của bất kỳ release nào.
- **FAIL**: Có ít nhất 1 violation thuộc hạng mục đó.
- **PASS**: Trong scope và không có violation.

### 7.4 PQAReport structure

```python
{
  "overall_status": "PASS" | "WARNING" | "FAIL",
  "project_name": str,
  "evaluation_date": str,
  "releases": [...],           # Chi tiết từng release
  "project_summary": {...},   # pass_count, fail_count, warning_count
  "violations": [...],
  "DD": "PASS" | "FAIL" | "N/A",
  "Source": "PASS" | "FAIL" | "N/A",
  "IT/ST": "PASS" | "FAIL" | "N/A",
  "User_Guide": "PASS" | "FAIL" | "N/A",
  "Release_Note": "PASS" | "FAIL" | "N/A",
  "Overview": "PASS" | "FAIL" | "N/A",
  "validation_summary": {
    "total_checks": int,
    "passed_checks": int,
    "failed_checks": int,
    "health_score": int,      # 0-100
    "release_readiness_status": str
  },
  "grouped_violations": [...],  # Nhóm lỗi theo category cho UI
  "enterprise_report": str,    # Báo cáo văn bản chuẩn doanh nghiệp
  "lang": "vi" | "en"
}
```

---

## 8. Decision and Notify

### 8.1 Gửi email cảnh báo

- Điều kiện: Có violations và `PM_EMAIL` được cấu hình trong `.env`
- Nội dung: Báo cáo PQA, danh sách vi phạm, hướng dẫn khắc phục

### 8.2 Audit log

- Mỗi lần chạy kiểm tra được ghi vào audit log (project_name, release_name, status, health_score, executed_by, timestamp).
- API: `GET /api/governance/history`, `GET /api/governance/dashboard`

---

## 9. API và giao diện

### 9.1 Endpoints chính

| Method | Path | Mô tả |
|--------|------|-------|
| POST | `/check-release` | Gửi input_text, nhận PQA report |
| GET | `/chat` | Trang chat UI |
| GET | `/mock-sharepoint` | Giao diện mock SharePoint |
| GET | `/health` | Health check |
| GET | `/api/governance/history` | Lịch sử kiểm tra |
| GET | `/api/governance/dashboard` | Dashboard tổng quan |
| GET | `/api/governance/statistics` | Thống kê toàn dự án (global) |

### 9.2 Request body (check-release)

```json
{
  "input_text": "Tên dự án: DEMOPROJ\n...",
  "lang": "vi",
  "context_project": "DEMOPROJ",
  "executed_by": "chat-ui",
  "partial_spec": { ... },
  "previous_input": "..."
}
```

- `context_project`: Khi dùng mock UI, chỉ cho phép kiểm tra dự án của thư mục hiện tại.
- `partial_spec`, `previous_input`: Khi nhập dần (REQUEST_MORE_INFO), merge với input mới để giữ ngữ cảnh release trước đó.

---

## 10. Cấu trúc thư mục code

```
src/agent/
├── api/
│   └── server.py              # FastAPI, endpoints
├── config.py                  # Cấu hình từ .env
├── graph/
│   ├── workflow.py            # LangGraph workflow
│   └── classifier.py          # Phân loại file
├── llm/
│   └── parsers.py             # Parse input (LLM + fallback)
├── sharepoint/
│   ├── client.py              # Microsoft Graph (thật)
│   ├── mock_client.py         # Mock SharePoint
│   └── models.py              # FileMetadata
├── validation/
│   ├── common.py              # ProjectSpec, Category, Violation, get_expected_deliverables
│   ├── release_validator.py   # validate_release, validate_project
│   ├── overview.py            # validate_commit_time
│   ├── dd.py                  # validate_dd
│   ├── source.py              # validate_source
│   ├── it_st.py               # validate_it_st
│   ├── user_guide.py          # validate_user_guide
│   └── release_note.py        # validate_release_note
├── parsing/
│   ├── excel_reader.py        # Record of Change, A1, test status
│   └── zip_checker.py         # Kiểm tra zip có mật khẩu
├── reporting/
│   ├── models.py              # PQAReport, CategoryStatus
│   ├── formatter.py           # format_release_output, format_summary
│   ├── export.py              # Export Word, Excel
│   └── email.py               # Gửi email cảnh báo
├── governance/
│   └── audit_log.py           # Lịch sử, dashboard
└── i18n/
    └── strings.py             # Chuỗi đa ngôn ngữ (vi/en)
```

---

## 11. Điểm cần lưu ý khi thuyết trình

1. **Luồng end-to-end**: Input → Parse → Traverse → Classify → Validate → Aggregate → Report.
2. **Release-based**: Mỗi release validate độc lập theo scope riêng.
3. **Scope động**: Chỉ validate những hạng mục có trong "Sản phẩm bàn giao" của từng release.
4. **Health score**: `passed_checks / total_checks * 100`; khi tất cả fail → 0%.
5. **Mock mode**: Chạy demo không cần Azure/SharePoint thật.
6. **Đa ngôn ngữ**: Hỗ trợ vi/en cho toàn bộ chuỗi hiển thị; lịch sử kiểm tra và context (Project/Folder) cập nhật theo ngôn ngữ khi chuyển VI/EN.
7. **Ánh xạ release → folder**: Tên release ("Release 2 – Trước UAT") map trực tiếp tới thư mục `Release_2`, không phụ thuộc thứ tự trong danh sách.

---

## 12. LangGraph Flow và tương thích nghiệp vụ

### 12.1 Sơ đồ LangGraph (StateGraph)

```
                         ┌──────────────────┐
                         │   receive_input  │  ◀── Entry point
                         └────────┬─────────┘
                                  │
                                  ▼
                         ┌──────────────────┐
                         │ parse_input_llm   │
                         └────────┬─────────┘
                                  │
                    check_if_spec_complete
                                  │
         ┌────────────────────────┼────────────────────────┐
         │                        │                        │
         ▼                        ▼                        ▼
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│request_more_info │    │traverse_sharepoint│    │  handle_error   │
│      (END)      │    └────────┬─────────┘    │  → aggregate     │
└─────────────────┘             │              └────────┬────────┘
                                │                       │
                   after_traverse_route                  │
                                │                       │
              ┌─────────────────┼─────────────────┐     │
              │                 │                 │     │
              ▼                 ▼                 │     │
┌─────────────────┐    ┌──────────────────┐       │     │
│request_more_info│    │  classify_files  │       │     │
│(project not     │    └────────┬─────────┘       │     │
│ found) (END)   │             │                 │     │
└─────────────────┘             ▼                 │     │
                       ┌──────────────────┐      │     │
                       │ run_validations  │      │     │
                       └────────┬─────────┘      │     │
                                │                │     │
                                ▼                │     │
                       ┌──────────────────┐     │     │
                       │ aggregate_result │◀────┴─────┘
                       └────────┬─────────┘
                                │
                                ▼
                       ┌──────────────────┐
                       │decision_and_notify│
                       │      (END)       │
                       └──────────────────┘
```

### 12.2 Ánh xạ Flow ↔ Nghiệp vụ PQA

| LangGraph Node / Điều kiện | Nghiệp vụ tương ứng | Giải thích |
|----------------------------|----------------------|------------|
| **receive_input** | Thu thập yêu cầu kiểm tra | Bước đầu tiên: chuẩn hóa input từ PM/QA |
| **parse_input_llm** | Phân tích yêu cầu (Tên dự án, Mốc release, Sản phẩm bàn giao) | Chuyển văn bản tự do → cấu trúc ProjectSpec |
| **check_if_spec_complete** | Kiểm tra thông tin đủ để chạy kiểm tra | Thiếu thông tin → yêu cầu bổ sung (không chạy kiểm tra) |
| **request_more_info** | Thông báo thiếu thông tin → PM bổ sung | Tương ứng quy trình "Request more info" trong PQA |
| **traverse_sharepoint** | Duyệt thư mục Deliverables trên SharePoint | Thực hiện bước "Lấy danh sách file" theo cấu trúc release |
| **project_not_found** | Dự án không tồn tại trong Deliverables | Thông báo PM kiểm tra tên dự án hoặc tạo thư mục |
| **classify_files** | Phân loại tài liệu theo hạng mục | DD, Source, IT/ST, User Guide, Release Note |
| **run_validations** | Kiểm tra từng tiêu chí release | Thực thi 6 validator theo scope từng release |
| **aggregate_result** | Tổng hợp kết quả, tính health_score | Tạo báo cáo đánh giá sẵn sàng phát hành |
| **decision_and_notify** | Gửi cảnh báo, ghi audit | Thông báo PM khi có vi phạm; lưu lịch sử kiểm tra |

### 12.3 Tại sao Flow tương thích nghiệp vụ

1. **Phân nhánh có điều kiện phản ánh quy trình thật**:
   - Thiếu thông tin → dừng, yêu cầu bổ sung (không chạy kiểm tra vô nghĩa).
   - Dự án không tồn tại → dừng, gợi ý tên dự án hợp lệ.
   - Có lỗi → vẫn aggregate để trả báo cáo lỗi (không crash).

2. **Luồng tuần tự phản ánh thứ tự nghiệp vụ**:
   - Parse → Traverse → Classify → Validate → Aggregate → Notify: đúng thứ tự thực tế của PQA (thu thập → lấy file → phân loại → kiểm tra → báo cáo).

3. **State chứa toàn bộ ngữ cảnh**:
   - `project_spec`, `release_files`, `release_classified`, `violations`, `report` đều được truyền qua state, phù hợp với việc mỗi bước dựa trên kết quả bước trước.

---

## 13. Câu hỏi năng lực triển khai & tính khả thi

### 13.1 Có thể scale thêm tính năng không?

**Có.** Hệ thống được thiết kế để dễ mở rộng:

| Hướng mở rộng | Cách triển khai | Độ phức tạp |
|---------------|-----------------|-------------|
| **Thêm validator mới** | Thêm module trong `validation/`, đăng ký trong `release_validator.py` (theo logic `if exp.get("xxx")`), cập nhật `get_expected_deliverables` | Thấp |
| **Thêm node mới trong workflow** | `workflow.add_node()`, `add_edge()` hoặc `add_conditional_edges()` | Thấp |
| **Thêm nguồn dữ liệu (Git, Jira, …)** | Thêm client tương tự `sharepoint/client.py`, node mới `traverse_git` / `traverse_jira` | Trung bình |
| **Thêm ngôn ngữ** | Mở rộng `i18n/strings.py` | Thấp |
| **Thêm loại báo cáo (PDF, Excel)** | Mở rộng `reporting/export.py` | Thấp |
| **Thêm quy tắc kiểm tra phức tạp** | Thêm rule engine hoặc sub-workflow trong LangGraph | Trung bình |

**Kiến trúc hỗ trợ scale:**
- Validator tách biệt theo category (dễ thêm/bớt).
- Workflow dạng graph, có thể thêm nhánh mới.
- State dạng dict mở rộng, dễ thêm field mới.
- API REST, dễ tích hợp với hệ thống khác.

### 13.2 Có thể phát triển thành dự án độc lập không?

**Có.** Hệ thống đã có đủ nền tảng để phát triển độc lập:

| Tiêu chí | Hiện trạng |
|----------|------------|
| **Độc lập về runtime** | Chạy qua FastAPI, có thể deploy lên Azure Web App, Docker, AWS |
| **Độc lập về dữ liệu** | Hỗ trợ Mock (không cần SharePoint thật); có thể thay thế bằng storage khác |
| **Độc lập về LLM** | Có fallback khi không có LLM; dễ đổi provider (OpenAI, Azure OpenAI, local model) |
| **Tích hợp** | API REST, giao diện chat, giao diện mock SharePoint; có thể nhúng vào SharePoint, Teams, portal nội bộ |
| **Quản lý** | Audit log, dashboard, history; có thể mở rộng RBAC, multi-tenant |
| **Bảo trì** | Cấu trúc code rõ ràng, validation tách biệt, dễ test và refactor |

**Để triển khai thành dự án độc lập:**
1. Tách biệt config (env, secrets) theo môi trường.
2. Thêm CI/CD (build, test, deploy).
3. Mở rộng monitoring (logging, metrics, alerting).
4. Bổ sung test (unit, integration, E2E).
5. Cập nhật tài liệu vận hành và API.

---

*Tài liệu được tạo từ phân tích codebase PQA SharePoint Agent. Cập nhật: 2026.*
