# Chat UI Integration Guide

Quick reference for updating the chat UI to handle new validation errors.

## API Response Types

### Type 1: Validation Error (Incomplete Input)
```json
{
  "status": "VALIDATION_ERROR",
  "missing_fields": ["releases (Danh sách Release)", "releases[0].release_date"],
  "prompt": "❌ Input chưa đủ thông tin. Vui lòng cung cấp:\n  • releases (Danh sách Release)\n  • releases[0].release_date (Ngày release cho Release 1)\n\n📝 Định dạng chuẩn:\nTên dự án: [tên dự án]..."
}
```

**How to Handle**:
```javascript
// Check response type
if (response.status === "VALIDATION_ERROR") {
  // Show friendly error with prompt
  displayError(response.prompt);
  
  // Optional: highlight missing fields
  response.missing_fields.forEach(field => {
    console.log("Missing:", field);
  });
  
  // Clear input, show template
  clearInput();
  showTemplate();  // Suggest proper format
} else if (response.overall_status) {
  // Regular PQA report - existing logic
  displayReport(response);
}
```

### Type 2: PQA Report (Success or Violations)
```json
{
  "overall_status": "PASS",
  "category_results": [
    {
      "category": "Overview",
      "status": "PASS",
      "violations": []
    },
    ...
  ],
  "violations": []
}
```

or

```json
{
  "overall_status": "FAIL",
  "category_results": [...],
  "violations": [
    {
      "category": "IT/ST",
      "code": "MISSING_FILE",
      "message": "Missing IT report",
      "file_paths": []
    }
  ]
}
```

**How to Handle**: Same as before (existing logic).

---

## UI Flow Examples

### Scenario 1: User Submits Incomplete Input
```
User Input:
  Tên dự án: MYPROJECT
  [nothing else]

API Response:
  {
    "status": "VALIDATION_ERROR",
    "prompt": "❌ Input chưa đủ thông tin..."
  }

UI Action:
  1. Display error message (red box)
  2. Show the 'prompt' text to user
  3. Show input template suggestion
  4. Keep input in textbox (don't clear) - user can edit
  5. Focus on textbox for quick retry
```

### Scenario 2: User Submits Complete Input
```
User Input:
  Tên dự án: MYPROJECT
  Thời gian thực hiện: 01/01/2026 – 12/06/2026
  MỐC RELEASE
  🔹 Release 1 – DD
  Ngày release: 02/03/2026
  Sản phẩm bàn giao: Detail Design (DD)

API Response:
  {
    "overall_status": "PASS",
    "category_results": [...],
    "violations": []
  }

UI Action:
  1. Clear input textbox
  2. Display report (existing logic)
  3. Show "✅ Kiểm tra hoàn tất!"
```

### Scenario 3: Retry After Fixing Input
```
First submission (incomplete):
  -> VALIDATION_ERROR: "releases (Danh sách Release)"

User fixes and resubmits with complete info:
  -> PASS/FAIL Report

UI shows report (no more validation error)
```

---

## HTML/JavaScript Template

```html
<!-- Message Display Container -->
<div id="messages" class="chat-messages">
  <!-- Message items appended here -->
</div>

<!-- For Validation Error -->
<div class="message bot-message error-message">
  <div class="validation-error">
    <h3>⚠️ Lỗi đầu vào</h3>
    <p class="prompt-text">[response.prompt]</p>
    <details>
      <summary>Các trường thiếu</summary>
      <ul>
        [response.missing_fields.map(f => `<li>${f}</li>`)]
      </ul>
    </details>
  </div>
</div>

<!-- For PQA Report -->
<div class="message bot-message report-message">
  <div class="report">
    <h2>Kết quả kiểm tra: [response.overall_status]</h2>
    [existing report rendering]
  </div>
</div>
```

---

## JavaScript Logic (Pseudocode)

```javascript
async function submitInput(inputText) {
  try {
    const response = await fetch('/check-release', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ input_text: inputText })
    });
    
    const data = await response.json();
    
    // NEW: Check for validation error
    if (data.status === "VALIDATION_ERROR") {
      displayValidationError(data.prompt, data.missing_fields);
      // Keep input for user to edit
      keepInputInTextbox(inputText);
    } 
    // EXISTING: Handle PQA report
    else if (data.overall_status) {
      displayReport(data);
      clearInputTextbox();
    } 
    // Error
    else {
      displayError("Unknown response format");
    }
  } catch (error) {
    displayError(`Lỗi: ${error.message}`);
  }
}

function displayValidationError(prompt, missingFields) {
  const msgDiv = document.createElement('div');
  msgDiv.className = 'message bot-message error-message';
  msgDiv.innerHTML = `
    <div class="validation-error">
      <p>${prompt}</p>
      <small>Những trường thiếu: ${missingFields.join(', ')}</small>
    </div>
  `;
  document.getElementById('messages').appendChild(msgDiv);
  scrollToBottom();
}
```

---

## CSS Suggestions

```css
.validation-error {
  background-color: #fff3cd;  /* Light yellow */
  border-left: 4px solid #ff6b6b;  /* Red border */
  padding: 12px;
  border-radius: 4px;
  font-size: 14px;
  line-height: 1.5;
}

.validation-error h3 {
  color: #ff6b6b;
  margin: 0 0 8px 0;
}

.validation-error p {
  color: #333;
  white-space: pre-wrap;  /* Preserve formatting */
  margin: 0 0 8px 0;
}

.validation-error details {
  margin-top: 8px;
}

.validation-error summary {
  cursor: pointer;
  color: #ff6b6b;
  font-weight: bold;
}

.validation-error ul {
  margin: 8px 0 0 20px;
  padding: 0;
}
```

---

## Testing Checklist

- [ ] Submit incomplete input → see validation error message
- [ ] Missing fields list shown correctly
- [ ] Prompt text displayed in Vietnamese
- [ ] Input textbox preserves user text (don't clear)
- [ ] User can edit and resubmit
- [ ] Complete input → normal report (no validation error)
- [ ] Different project names produce different results
- [ ] Error styling is visible and clear
- [ ] Mobile responsive (if applicable)

---

## Backward Compatibility

✅ **Fully backward compatible**. The changes:
- Only add new response type (`status: "VALIDATION_ERROR"`)
- Don't modify existing report structure
- Check `response.status` first before assuming `overall_status`
- Existing UI can ignore validation errors and keep working (though user experience will be poor)

---

For full details, see [VALIDATION_GUIDE.md](../VALIDATION_GUIDE.md).
