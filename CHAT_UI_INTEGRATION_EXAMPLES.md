# Chat UI Integration Examples

This guide shows how to integrate the Chat UI with the new interactive REQUEST_MORE_INFO flow.

## Response Types

### Type 1: REQUEST_MORE_INFO Response

When user input is incomplete, the API returns:

```json
{
  "status": "REQUEST_MORE_INFO",
  "missing_fields": ["releases", "time_range"],
  "prompt": "Vui lòng cung cấp thêm thông tin về các mốc release:\n- Release Name\n- Release Date (DD/MM/YYYY)\n- Deliverables (DD, Source code, IT Report, ...)\n\nVí dụ:\nRelease 1: 02/03/2026\nDeliverables: Detail Design, DB Design, Source code",
  "partial_spec": {
    "project_name": "PROJ1",
    "releases": [],
    "time_range": null,
    "scope": null
  }
}
```

### Type 2: PQA Report Response

When user input is complete:

```json
{
  "overall_result": "PASS",
  "timestamp": "2025-01-15T10:30:00Z",
  "summary": {
    "total_checks": 10,
    "passed_checks": 10,
    "failed_checks": 0
  },
  "deliverables": [
    {
      "category": "Detail Design",
      "files": [
        {
          "name": "PROJ1_DetailDesign_v1.0.xlsx",
          "exists": true,
          "validation_status": "PASS"
        }
      ],
      "status": "PASS"
    }
  ],
  "release_notes": {
    "completeness": "PASS",
    "timestamp_accuracy": "PASS",
    "content_validation": "PASS"
  }
}
```

## Frontend Implementation Examples

### JavaScript/React Example

```javascript
// Chat component handling different response types
function handleAPIResponse(response) {
  if (response.status === "REQUEST_MORE_INFO") {
    return handleRequestMoreInfo(response);
  } else if (response.overall_result) {
    return handlePQAReport(response);
  } else if (response.error) {
    return handleError(response);
  }
}

function handleRequestMoreInfo(response) {
  // Display the prompt to guide user
  const botMessage = {
    type: "bot",
    content: response.prompt,
    status: "REQUEST_MORE_INFO",
    missingFields: response.missing_fields,
    partialSpec: response.partial_spec
  };
  
  setChatMessages([...chatMessages, botMessage]);
  
  // Store state for next message
  setInputState({
    projectName: response.partial_spec.project_name,
    missingFields: response.missing_fields,
    previousInput: chatMessages[chatMessages.length - 1].content
  });
  
  // Focus input field and highlight missing fields
  highlightMissingFields(response.missing_fields);
}

function handlePQAReport(response) {
  // Format and display PQA report
  const reportMessage = {
    type: "bot",
    content: formatPQAReport(response),
    status: "PQA_REPORT",
    data: response
  };
  
  setChatMessages([...chatMessages, reportMessage]);
  
  // Clear input state
  setInputState(null);
}

// Send message handling
function handleSendMessage(userMessage) {
  // Add user message to chat
  const newUserMessage = {
    type: "user",
    content: userMessage,
    timestamp: new Date()
  };
  setChatMessages([...chatMessages, newUserMessage]);
  
  // Prepare payload
  const payload = {
    project_name: inputState?.projectName || extractProjectName(userMessage),
    user_input: userMessage,
    // Include previous partial spec if continuing from REQUEST_MORE_INFO
    ...(inputState?.partialSpec && { partial_spec: inputState.partialSpec })
  };
  
  // Call API
  fetch("/check-release", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  })
  .then(res => res.json())
  .then(data => handleAPIResponse(data))
  .catch(err => {
    console.error("API Error:", err);
    addBotMessage(`Lỗi: ${err.message}`);
  });
}

// Format PQA report for display
function formatPQAReport(report) {
  let html = `<div class="pqa-report">`;
  html += `<h3>Kết quả kiểm tra: <span class="${report.overall_result.toLowerCase()}">${report.overall_result}</span></h3>`;
  html += `<p>Thời gian: ${new Date(report.timestamp).toLocaleString('vi-VN')}</p>`;
  
  // Summary
  html += `<div class="summary">`;
  html += `<p>Tổng cộng: ${report.summary.total_checks} kiểm tra</p>`;
  html += `<p>✅ Đạt: ${report.summary.passed_checks}</p>`;
  html += `<p>❌ Không đạt: ${report.summary.failed_checks}</p>`;
  html += `</div>`;
  
  // Deliverables
  if (report.deliverables) {
    html += `<div class="deliverables">`;
    for (const item of report.deliverables) {
      const icon = item.status === "PASS" ? "✅" : "❌";
      html += `<div class="deliverable-item">`;
      html += `<p>${icon} ${item.category}: ${item.status}</p>`;
      if (item.files) {
        html += `<ul>`;
        for (const file of item.files) {
          html += `<li>${file.name} - ${file.validation_status}</li>`;
        }
        html += `</ul>`;
      }
      html += `</div>`;
    }
    html += `</div>`;
  }
  
  // Release Notes
  if (report.release_notes) {
    html += `<div class="release-notes">`;
    html += `<p>Release Note: ${report.release_notes.completeness}</p>`;
    html += `</div>`;
  }
  
  html += `</div>`;
  return html;
}

// Extract project name from user input (simple regex)
function extractProjectName(input) {
  const match = input.match(/Dự án[:\s]+(\S+)/i);
  return match ? match[1] : "UNKNOWN";
}

// Highlight missing fields in UI
function highlightMissingFields(missingFields) {
  const fieldPlaceholders = {
    "releases": "Các mốc Release (Release 1, Release 2, ...)",
    "time_range": "Khoảng thời gian (từ - đến)",
    "scope": "Phạm vi dự án",
    "project_name": "Tên dự án"
  };
  
  const placeholderText = missingFields
    .map(f => fieldPlaceholders[f] || f)
    .join(", ");
  
  setInputPlaceholder(`Nhập thêm thông tin về: ${placeholderText}...`);
}
```

### HTML/CSS Example

```html
<div class="chat-container">
  <div class="chat-messages" id="chatMessages">
    <!-- Messages will be inserted here -->
  </div>
  
  <div class="chat-input-area">
    <textarea 
      id="userInput" 
      placeholder="Nhập dữ liệu dự án..."
      rows="4"
    ></textarea>
    <button onclick="sendMessage()">Gửi</button>
    
    <!-- Missing fields indicator -->
    <div id="missingFieldsIndicator" class="missing-fields" style="display:none;">
      <strong>⚠️ Thông tin cần thiết:</strong>
      <ul id="missingFieldsList"></ul>
    </div>
  </div>
</div>

<style>
.chat-container {
  display: flex;
  flex-direction: column;
  height: 100vh;
  max-width: 800px;
  margin: 0 auto;
  border: 1px solid #ddd;
  border-radius: 8px;
  overflow: hidden;
}

.chat-messages {
  flex: 1;
  overflow-y: auto;
  padding: 20px;
  background-color: #f9f9f9;
}

.message {
  margin-bottom: 15px;
  animation: slideIn 0.3s ease-in-out;
}

.message.bot {
  background-color: #e3f2fd;
  padding: 12px 16px;
  border-radius: 8px;
  border-left: 4px solid #2196f3;
}

.message.bot.request-more-info {
  background-color: #fff3cd;
  border-left-color: #ffc107;
}

.message.bot.pqa-report {
  background-color: #e8f5e9;
  border-left-color: #4caf50;
}

.message.user {
  background-color: #fff;
  padding: 12px 16px;
  border-radius: 8px;
  border-right: 4px solid #4caf50;
  margin-left: 40px;
  text-align: right;
}

.pqa-report {
  background: white;
  border: 1px solid #ddd;
  border-radius: 6px;
  padding: 12px;
  margin-top: 10px;
}

.pqa-report h3 {
  margin: 0 0 10px 0;
  font-size: 16px;
}

.pqa-report .PASS {
  color: #4caf50;
  font-weight: bold;
}

.pqa-report .FAIL {
  color: #f44336;
  font-weight: bold;
}

.summary {
  background-color: #f5f5f5;
  padding: 10px;
  border-radius: 4px;
  margin: 10px 0;
  font-size: 14px;
}

.deliverables {
  margin-top: 10px;
}

.deliverable-item {
  margin-bottom: 8px;
  padding: 8px;
  border-left: 3px solid #2196f3;
}

.deliverable-item p {
  margin: 4px 0;
  font-weight: 500;
}

.deliverable-item ul {
  list-style: none;
  padding-left: 20px;
  margin: 4px 0;
}

.deliverable-item li {
  font-size: 13px;
  color: #666;
}

.missing-fields {
  background-color: #fff3cd;
  border: 1px solid #ffc107;
  padding: 10px 12px;
  border-radius: 4px;
  margin-top: 10px;
  font-size: 13px;
}

.missing-fields ul {
  list-style: disc;
  padding-left: 20px;
  margin: 5px 0 0 0;
}

.chat-input-area {
  padding: 15px;
  background-color: #fff;
  border-top: 1px solid #ddd;
}

textarea {
  width: 100%;
  padding: 10px;
  border: 1px solid #ddd;
  border-radius: 4px;
  font-family: Arial, sans-serif;
  resize: none;
}

button {
  width: 100%;
  padding: 10px;
  margin-top: 10px;
  background-color: #2196f3;
  color: white;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  font-weight: bold;
}

button:hover {
  background-color: #0b7dda;
}

@keyframes slideIn {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}
</style>
```

### Example Conversation Flow

```
User: "Dự án: PROJ1"
↓
Bot (REQUEST_MORE_INFO):
"⚠️ Vui lòng cung cấp thêm thông tin:
- Khoảng thời gian thực hiện
- Các mốc Release
- Deliverables cho mỗi mốc
..."
[Input highlights: time_range, releases]
↓
User: "Thời gian: 01/01 - 30/06/2026
Release 1: 02/03/2026
Deliverables: Detail Design, DB Design, Source code
Release 2: 30/06/2026
Deliverables: IT Report, Test Evidence"
↓
Bot (PQA_REPORT):
✅ Kết quả: PASS
- Detail Design: PASS (PROJ1_DetailDesign_v1.0.xlsx)
- DB Design: PASS (PROJ1_DBDesign_v1.0.xlsx)
- Source code: PASS (PROJ1_SourceCode_v1.0.zip)
- IT Report: PASS (PROJ1_IT_Report_v1.0.xlsx)
- Test Evidence: PASS (PROJ1_TestEvidence_v1.0.xlsx)
- Release Note: PASS
```

## API Endpoint Details

### POST /check-release

**Request:**
```bash
curl -X POST http://localhost:8000/check-release \
  -H "Content-Type: application/json" \
  -d '{
    "project_name": "PROJ1",
    "user_input": "Dự án: PROJ1...",
    "partial_spec": {  // Optional: from previous REQUEST_MORE_INFO
      "project_name": "PROJ1",
      "releases": []
    }
  }'
```

**Response (REQUEST_MORE_INFO):**
```json
{
  "status": "REQUEST_MORE_INFO",
  "missing_fields": ["releases"],
  "prompt": "...",
  "partial_spec": {...}
}
```

**Response (PQA_REPORT):**
```json
{
  "overall_result": "PASS",
  "timestamp": "...",
  "summary": {...},
  "deliverables": [...],
  "release_notes": {...}
}
```

## State Management Tips

1. **Store partial_spec when REQUEST_MORE_INFO is received**
   - Use for next message (provides context)
   - Pre-populate known fields
   
2. **Preserve user input across turns**
   - Save userMessage in state
   - Show history of provided info
   
3. **Track missing fields**
   - Highlight them in UI
   - Provide hints/examples
   
4. **Clear state on PQA_REPORT**
   - Reset after successful completion
   - Ready for new project

## Testing the Integration

```javascript
// Test incomplete input
const testIncomplete = async () => {
  const response = await fetch("/check-release", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      project_name: "TEST1",
      user_input: "Dự án: TEST1"
    })
  });
  const data = await response.json();
  console.assert(data.status === "REQUEST_MORE_INFO", "Should request more info");
};

// Test complete input
const testComplete = async () => {
  const response = await fetch("/check-release", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      project_name: "TEST2",
      user_input: `Dự án: TEST2
Thời gian: 01/01 - 30/06/2026
Release 1 (02/03/2026): DD, Source code`
    })
  });
  const data = await response.json();
  console.assert(data.overall_result, "Should have PQA report");
};
```

---

This guide provides all the information needed to integrate the Chat UI with the new interactive REQUEST_MORE_INFO flow.
