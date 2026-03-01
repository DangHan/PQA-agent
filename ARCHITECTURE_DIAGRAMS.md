# Architecture Diagrams

## Data Flow: Input Validation

```
┌─────────────────────────────────────────────────────────────┐
│ User Input (Free-text Vietnamese)                           │
│ "Tên dự án: PROJ1\nRelease 1...\n"                          │
└──────────────────┬──────────────────────────────────────────┘
                   │
                   ▼
        ┌─────────────────────────┐
        │ LLM / Fallback Parse    │
        │ (parsers.py)            │
        └──────────────┬──────────┘
                       │
                       ▼ ProjectSpec object
        ┌──────────────────────────────────┐
        │ NEW: Validate ProjectSpec        │ ◄── NEW FEATURE
        │ (validate_project_spec)          │
        │                                  │
        │ ✓ project_name not empty         │
        │ ✓ releases not empty             │
        │ ✓ each release: name, date, deli │
        │ ✓ release_date is valid YYYY-MM-DD
        └──────────┬──────────────┬────────┘
                   │              │
           ✅ Valid│              │❌ Invalid
                   │              │
                   ▼              ▼
        ┌─────────────────┐   ┌──────────────────────┐
        │ Continue with   │   │ Return               │
        │ processing      │   │ VALIDATION_ERROR     │◄── NEW
        │ (traverse SP)   │   │ {missing_fields,     │
        │                 │   │  prompt}             │
        └─────────────────┘   └──────────────────────┘
                   │                    │
                   │                    ▼
                   │            ┌─────────────────────┐
                   │            │ API Response        │
                   │            │ status:             │
                   │            │  "VALIDATION_ERROR" │
                   │            └─────────────────────┘
                   │
                   ▼
        ┌─────────────────────────────────┐
        │ Traverse SharePoint / Mock      │
        └──────────────┬──────────────────┘
                       ▼
        ┌──────────────────────────────────┐
        │ Classify & Validate              │
        └──────────────┬──────────────────┘
                       ▼
        ┌──────────────────────────────────┐
        │ Generate Report (PASS/FAIL)      │
        └──────────────┬──────────────────┘
                       ▼
        ┌──────────────────────────────────┐
        │ API Response: PQA Report         │
        └──────────────────────────────────┘
```

---

## Data Flow: Dynamic Mock Generation

```
┌──────────────────────────────────────┐
│ Project Name from Input              │
│ e.g., "PROJECT_ALPHA"               │
└─────────────┬────────────────────────┘
              │
              ▼
   ┌─────────────────────────┐
   │ Hash Project Name       │◄── NEW FEATURE
   │ MD5(name) % 100 = seed  │
   │ e.g., seed = 23         │
   └─────────────┬───────────┘
                 │
                 ▼
   ┌────────────────────────────────────┐
   │ Generate Tree Variations (cached)  │
   │                                    │
   │ has_dd_in_r1 = seed % 10 != 7      │
   │  └─ 90% probability: True          │
   │                                    │
   │ has_db_design = seed % 10 != 5     │
   │  └─ 90% probability: True          │
   │                                    │
   │ has_api_design = seed % 10 != 3    │
   │  └─ 90% probability: True          │
   │                                    │
   │ zip_is_protected = seed % 10 != 2  │
   │  └─ 90% probability: True          │
   │                                    │
   │ has_all_tests_pass = seed % 5 != 0 │
   │  └─ 80% probability: True          │
   │                                    │
   │ rn_is_complete = seed % 8 != 0     │
   │  └─ 87% probability: True          │
   └─────────────┬────────────────────┘
                 │
                 ▼
   ┌────────────────────────────────────┐
   │ _MOCK_TREE_CACHE                   │
   │                                    │
   │ "PROJECT_ALPHA" → Tree_A (seed=23) │
   │ "PROJECT_BETA"  → Tree_B (seed=78) │
   │                                    │
   │ Same project → same tree (fast!)   │
   └─────────────┬────────────────────┘
                 │
                 ▼
   ┌────────────────────────────────────┐
   │ Generate File Metadata             │
   │ with variation flags from tree     │
   │                                    │
   │ Example file:                      │
   │  {                                 │
   │    "id": "mock-dd-r1",            │
   │    "name": "PROJECT_ALPHA_...",   │
   │    "size": 15000 + seed*100,      │
   │    "raw": {                        │
   │      "password_protected": True,   │
   │      "has_test_status": True,     │
   │      "all_tests_pass": False      │
   │    }                               │
   │  }                                 │
   └─────────────┬────────────────────┘
                 │
                 ▼
   ┌────────────────────────────────────┐
   │ Download / Read Functions          │
   │                                    │
   │ When validator needs file content: │
   │  1. Read meta.raw flags            │
   │  2. Generate appropriate temp file │
   │  3. Cache in _MOCK_FILE_CACHE     │
   │                                    │
   │ Examples:                          │
   │  • Excel with/without Record Change
   │  • Zip with/without password       │
   │  • Release Note complete/incomplete│
   │  • Tests all-pass or some-fail    │
   └─────────────┬────────────────────┘
                 │
                 ▼
   ┌────────────────────────────────────┐
   │ Validator Checks File Content      │
   │                                    │
   │ "PROJECT_ALPHA" (seed=23):        │
   │  ✅ Has DD file                    │
   │  ✅ Zip is protected               │
   │  ✅ Tests all pass                 │
   │                                    │
   │ "PROJECT_BETA" (seed=78):         │
   │  ❌ Missing API Design             │
   │  ❌ Zip unprotected                │
   │  ❌ Test failures exist            │
   └────────────────────────────────────┘
```

---

## State Machine: Workflow with Validation

```
START
  │
  ▼
┌──────────────────────┐
│ receive_input        │ Input: text
└──────────────┬───────┘
               │
               ▼
┌──────────────────────────┐
│ parse_input_llm          │ Output: ProjectSpec or parse error
└──────────────┬───────────┘
               │
               ▼
         ┌─────────────────┐ ◄── NEW VALIDATION NODE
         │ Validate Spec   │
         └────┬────────┬───┘
        ✅ OK │        │ ❌ Invalid
             ▼        ▼
    ┌────────────┐  ┌──────────────────┐
    │ Continue   │  │ Set error field  │
    │ processing │  │ state and skip   │
    └─────┬──────┘  │ to aggregation   │
          │         └────────┬─────────┘
          │                  │
          ▼                  │
    ┌──────────────────┐    │
    │ traverse_        │    │
    │ sharepoint       │    │
    └────┬─────────────┘    │
         │                  │
         ▼                  │
    ┌──────────────────┐    │
    │ classify_files   │    │
    └────┬─────────────┘    │
         │                  │
         ▼                  │
    ┌──────────────────┐    │
    │ run_validations  │    │
    └────┬─────────────┘    │
         │                  │
         ▼                  │
    ┌──────────────────────┐│
    │ aggregate_result     ││
    └────┬─────────────────┘
         │◄─────────────────┘
         │
         ▼
    ┌──────────────────────┐
    │ decision_and_notify  │
    └────┬─────────────────┘
         │
         ▼
       END
    
Returns:
  • VALIDATION_ERROR if invalid input
  • PQA Report (PASS/FAIL) if valid
```

---

## Variation Distribution

```
PROJECT WITH HASH % 100 = X

File Presence Variations:
┌─────────────────────────┬────────────┐
│ Variable                │ Probability│
├─────────────────────────┼────────────┤
│ has_dd_in_r1 (X%10 ≠ 7) │    90%     │ ✅ or ❌
│ has_db_design (X%10 ≠ 5)│    90%     │ ✅ or ❌
│ has_api_design(X%10 ≠ 3)│    90%     │ ✅ or ❌
└─────────────────────────┴────────────┘

Security Variations:
┌─────────────────────────────┬────────────┐
│ zip_is_protected (X%10 ≠ 2) │    90%     │ secure or vulnerable
└─────────────────────────────┴────────────┘

Quality Variations:
┌──────────────────────────────┬────────────┐
│ has_all_tests_pass (X%5 ≠ 0) │    80%     │ all-pass or failures
│ rn_is_complete (X%8 ≠ 0)     │    87%     │ complete or incomplete
└──────────────────────────────┴────────────┘

Example Outcome Scenarios:

PROJECT_A (X=23):
  23 % 10 = 3  → has_dd = YES (3≠7)
  23 % 10 = 3  → has_db = NO  (3=5? no)
  23 % 10 = 3  → has_api = NO (3=3)
  23 % 10 = 3  → protected = YES
  23 % 5 = 3   → tests = YES
  Result: ⚠️ FAIL (missing APIs)

PROJECT_B (X=78):
  78 % 10 = 8  → has_dd = YES
  78 % 10 = 8  → has_db = YES
  78 % 10 = 8  → has_api = YES
  78 % 10 = 8  → protected = YES
  78 % 5 = 3   → tests = YES
  Result: ✅ PASS (everything OK)
```

---

## Cache Strategy

```
Session Lifecycle:

┌─────────────────────────────────────────┐
│ USER SESSION START                      │
│ _mock_tree_cache = {}                  │
│ _mock_file_cache = {}                  │
└──────────────────────┬──────────────────┘
                       │
        ┌──────────────┴──────────────┐
        │ Call 1: PROJECT_A           │
        │                             │
        ▼                             ▼
    Generate Tree            Generate Files
    Cache [A] → Tree_A      Cache [file_id] → Path
        │                             │
        └──────────────┬──────────────┘
                       │
        ┌──────────────┴──────────────┐
        │ Call 2: PROJECT_A (AGAIN)   │
        │                             │
        ▼                             ▼
    Use Cached Tree          Use Cached Files
    (Fast!)                  (Fast!)
        │                             │
        └──────────────┬──────────────┘
                       │
        ┌──────────────┴──────────────┐
        │ Call 3: PROJECT_B (NEW)     │
        │                             │
        ▼                             ▼
    Generate Tree            Generate Files
    Cache [B] → Tree_B      Cache [new_ids] → Paths
        │                             │
        └──────────────┬──────────────┘
                       │
                       ▼
                ┌──────────────────┐
                │ SESSION END      │
                │ Caches cleared   │
                └──────────────────┘
```

---

## Validation vs. Non-Validation Response

```
╔════════════════════════════════════════════════════════════╗
║ VALIDATION ERROR RESPONSE                                  ║
╠════════════════════════════════════════════════════════════╣
║ {                                                          ║
║   "status": "VALIDATION_ERROR",                           ║
║   "missing_fields": [                                     ║
║     "project_name (Tên dự án)",                           ║
║     "releases (Danh sách Release)"                        ║
║   ],                                                       ║
║   "prompt": "❌ Input chưa đủ thông tin...",              ║
║ }                                                          ║
║                                                            ║
║ → Workflow STOPS here                                      ║
║ → User must fix input and retry                           ║
╚════════════════════════════════════════════════════════════╝

╔════════════════════════════════════════════════════════════╗
║ PQA REPORT RESPONSE (Valid Input)                         ║
╠════════════════════════════════════════════════════════════╣
║ {                                                          ║
║   "overall_status": "PASS",  ✅ or "FAIL" ❌             ║
║   "category_results": [                                   ║
║     {                                                      ║
║       "category": "Overview",                             ║
║       "status": "PASS",                                   ║
║       "violations": []                                    ║
║     },                                                     ║
║     ...                                                    ║
║   ],                                                       ║
║   "violations": []                                        ║
║ }                                                          ║
║                                                            ║
║ → Full validation completed                              ║
║ → Results include all category checks                    ║
╚════════════════════════════════════════════════════════════╝
```

---

*For more details, see the implementation files in src/agent/*
