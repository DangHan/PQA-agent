# 🔍 LLM Configuration Analysis & Issues

## ⚠️ Vấn Đề Tìm Thấy

### 1. **LLM_MODEL trong .env không hợp lệ**

**Hiện tại trong .env**:
```env
LLM_MODEL=gemini-4-gemini-3-flash-preview
```

**Vấn đề**: 
- ❌ `gemini-4-gemini-3-flash-preview` không phải model name hợp lệ
- ❌ LangChain ChatOpenAI không hỗ trợ Gemini models (đó là Google models)
- ❌ Nếu bạn muốn dùng OpenAI, cần dùng OpenAI model names
- ❌ Nếu bạn muốn dùng Gemini, cần cấu hình khác (ChatGoogleGenerativeAI)

---

## 🚨 API Key Issue

**Hiện tại trong .env**:
```env
OPENAI_API_KEY=sk-Pwn2bOIbIerkpiPSq73JuA
LLM_MODEL=gemini-4-gemini-3-flash-preview
```

**Vấn đề**:
- ❌ API key là `sk-...` (OpenAI format)
- ❌ Nhưng model là `gemini-...` (Google Gemini format)
- ❌ **Không match!** Gemini cần Google API key, không phải OpenAI key

---

## 📊 Cách Sử Dụng LLM Hiện Tại

### Trong `src/agent/llm/parsers.py`:

```python
def parse_input_to_spec(input_text: str) -> ProjectSpec:
    settings = get_settings()
    
    if not settings.openai_api_key:
        # Fallback: simple regex khi không có API key
        return _fallback_parse(input_text)
    
    try:
        # Khởi tạo ChatOpenAI
        llm = ChatOpenAI(
            model=settings.llm_model,              # gemini-4-gemini-3-flash-preview ❌
            api_key=settings.openai_api_key,       # sk-Pwn2bOIbIerkpiPSq73JuA
            temperature=0,
        )
        
        # Dùng LLM để parse input thành ProjectSpec
        prompt = ChatPromptTemplate.from_messages([...])
        chain = prompt | llm
        response = chain.invoke({"input_text": input_text})
```

---

## ❓ Sử Dụng LLM_EMBEDDING_MODEL?

**Trả lời**: 
- ✅ **Không**, LangGraph hiện không sử dụng embedding models
- ✅ **Chỉ sử dụng LLM chat** (ChatOpenAI) để parse input
- ✅ Không có vector search, RAG, hoặc semantic similarity
- ✅ Embedding không cần thiết cho hiện tại

---

## 🔧 Cách Sửa

### Option 1: Dùng OpenAI (Recommended - vì đã có key)

**.env**:
```env
OPENAI_API_KEY=sk-Pwn2bOIbIerkpiPSq73JuA
LLM_MODEL=gpt-4o-mini  # Hoặc gpt-4o, gpt-4-turbo, gpt-3.5-turbo
```

**Valid OpenAI Models**:
```
gpt-4o              (Latest, most capable)
gpt-4o-mini         (Recommended, faster & cheaper)
gpt-4-turbo         (Older, more expensive)
gpt-4               (Even older)
gpt-3.5-turbo       (Older, less capable)
```

### Option 2: Dùng Gemini (Cần cấu hình khác)

Nếu bạn muốn dùng Gemini models:

**.env**:
```env
GOOGLE_API_KEY=...  # Lấy từ Google AI Studio
LLM_MODEL=gemini-2.0-flash  # Hoặc gemini-1.5-pro
USE_GOOGLE_LLM=true
```

**Code thay đổi cần thiết** trong `parsers.py`:
```python
from langchain_google_genai import ChatGoogleGenerativeAI

if use_google:
    llm = ChatGoogleGenerativeAI(
        model=settings.llm_model,
        api_key=settings.google_api_key,
    )
else:
    llm = ChatOpenAI(
        model=settings.llm_model,
        api_key=settings.openai_api_key,
    )
```

### Option 3: Dùng Azure OpenAI

**.env**:
```env
AZURE_OPENAI_ENDPOINT=https://...openai.azure.com/
AZURE_OPENAI_API_KEY=...
AZURE_OPENAI_DEPLOYMENT=gpt-4o-mini  # Tên deployment trong Azure
```

**Code thay đổi cần thiết**:
```python
from langchain_openai import AzureChatOpenAI

llm = AzureChatOpenAI(
    azure_endpoint=settings.azure_openai_endpoint,
    api_key=settings.azure_openai_api_key,
    deployment_name=settings.azure_openai_deployment,
)
```

---

## ✅ Khuyến Nghị: Fix Ngay

### **Cách Nhanh Nhất** (5 phút)

1. **Cập nhật .env**:
```env
LLM_MODEL=gpt-4o-mini
OPENAI_API_KEY=sk-Pwn2bOIbIerkpiPSq73JuA
```

2. **Đó là tất cả!** Bạn đã có OpenAI API key `sk-...`, nên chỉ cần fix model name.

3. **Restart server**:
```bash
python src/agent/api/server.py
```

---

## 🔍 Cách Code Lấy Config

### `src/agent/config.py`:
```python
class Settings(BaseSettings):
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    llm_model: str = Field(default="gpt-4o-mini", alias="LLM_MODEL")
```

### `src/agent/llm/parsers.py`:
```python
settings = get_settings()  # Đọc từ .env

if not settings.openai_api_key:
    # Fallback: regex parsing
    return _fallback_parse(input_text)

llm = ChatOpenAI(
    model=settings.llm_model,          # LỀ TỪ .env
    api_key=settings.openai_api_key,   # LỌA TỪ .env
    temperature=0,
)
```

---

## 🚨 Base URL Issue

**Bạn hỏi**: Base URL nào được sử dụng?

**Trả lời**:
- ✅ **ChatOpenAI từ LangChain tự động sử dụng** `https://api.openai.com/v1`
- ✅ **Không cần cấu hình thêm** base URL cho OpenAI
- ✅ Mặc định là hợp lệ

```python
llm = ChatOpenAI(
    model=settings.llm_model,
    api_key=settings.openai_api_key,
    # base_url không cần set (tự động dùng https://api.openai.com/v1)
)
```

### Nếu bạn muốn custom base URL:

```python
llm = ChatOpenAI(
    model=settings.llm_model,
    api_key=settings.openai_api_key,
    base_url="https://api.openai.com/v1",  # Explicit (not required)
)
```

---

## 📋 Checklist: Config Đúng

### Nếu dùng **OpenAI**:
```
✅ LLM_MODEL = gpt-4o-mini / gpt-4o / gpt-3.5-turbo
✅ OPENAI_API_KEY = sk-proj-... (valid key)
✅ No other LLM config needed
```

### Nếu dùng **Gemini**:
```
✅ LLM_MODEL = gemini-2.0-flash / gemini-1.5-pro
✅ GOOGLE_API_KEY = (Google API key)
✅ Code cần update (ChatGoogleGenerativeAI)
```

### Nếu dùng **Azure OpenAI**:
```
✅ AZURE_OPENAI_ENDPOINT = https://...openai.azure.com/
✅ AZURE_OPENAI_API_KEY = (Azure key)
✅ AZURE_OPENAI_DEPLOYMENT = (deployment name)
✅ Code cần update (AzureChatOpenAI)
```

---

## 🎯 Embedding Models - Tại Sao Không Cần?

LangGraph hiện tại **không cần embedding models** vì:

| Tính Năng | Cần Embedding? | Tình Trạng |
|-----------||---|
| **Input Parsing** | ❌ Không | Dùng LLM chat (gpt-4o-mini) |
| **Validation** | ❌ Không | Rule-based checks |
| **Mock Generation** | ❌ Không | Hash-based / spec-based |
| **Vector Search** | ❌ Không | Không có RAG |
| **Semantic Similarity** | ❌ Không | Không cần matching |

Embedding models chỉ cần khi:
- ✅ Có vector database (Pinecone, Weaviate, ...)
- ✅ Cần semantic search
- ✅ Cần similarity matching
- ✅ Cần RAG (Retrieval-Augmented Generation)

---

## 💡 Tóm Tắt

| Vấn Đề | Trạng Thái | Hành Động |
|--------|-----------|----------|
| **LLM_MODEL=gemini-...** | ❌ Sai | Thay bằng `gpt-4o-mini` |
| **OPENAI_API_KEY** | ✅ Đúng | Không cần change |
| **Base URL** | ✅ Auto | LangChain tự handle |
| **Embedding Models** | ✅ Không cần | Chỉ cần chat LLM |
| **Config đầy đủ?** | ⚠️ Thiếu | Cần sửa LLM_MODEL |

---

## 🔧 Quick Fix (Copy-Paste)

Thay thế phần LLM trong `.env`:

```env
# LLM (OpenAI)
OPENAI_API_KEY=sk-Pwn2bOIbIerkpiPSq73JuA
LLM_MODEL=gpt-4o-mini
```

Done! ✅

---

## 📚 Để Hiểu Sâu Hơn

### LLM Models Comparison:
- **gpt-4o-mini**: Fast, cheap, good for parsing ⭐ Recommended
- **gpt-4o**: Slower, more expensive, best quality
- **gpt-3.5-turbo**: Cheapest, but lower quality
- **Gemini**: Requires separate setup + Google API key

### Khi nào dùng embedding:
- Khi có knowledge base lớn
- Khi cần search semantic
- Khi implement RAG
- Hiện tại: ❌ Không cần

---

**Status**: Vấn đề found & solution provided  
**Action Required**: Update `LLM_MODEL=gpt-4o-mini` trong .env  
**Estimated Time to Fix**: 30 seconds
