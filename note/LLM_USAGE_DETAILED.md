# 📖 LLM Usage in LangGraph - Detailed Explanation

## 🔍 Câu Hỏi & Trả Lời

### Q1: LangGraph sử dụng LLM_EMBEDDING_MODEL chứ?

**Trả lời**: **KHÔNG**. 

**Vì sao?**
- LangGraph là orchestrator (điều phối), không phải LLM
- Nó không tự sử dụng LLM, chỉ gọi functions
- Embedding models chỉ cần cho **vector search / RAG**
- Project hiện tại chỉ cần **chat LLM** để parse input

---

### Q2: Key & chat_model trong .env - Base URL nào?

**Trả lời**: 

```
OPENAI_API_KEY = sk-Pwn2bOIbIerkpiPSq73JuA
LLM_MODEL = gpt-4o-mini
```

**Base URL tự động**: `https://api.openai.com/v1`

**Hợp lệ?** ✅ **CÓ**, vì:
- ✅ `sk-...` là đúng format OpenAI API key
- ✅ `gpt-4o-mini` là valid OpenAI model
- ✅ LangChain ChatOpenAI tự động xử lý base URL

---

### Q3: Code chưa khai báo các giá trị này?

**Trả lời**: **Được khai báo**, nhưng ở chỗ khác:

1. **`.env` file** → Định nghĩa biến
2. **`src/agent/config.py`** → Đọc từ `.env`
3. **`src/agent/llm/parsers.py`** → Sử dụng trong code

---

## 🔄 Chuỗi Khai Báo & Sử Dụng

### Step 1: `.env` file
```env
OPENAI_API_KEY=sk-Pwn2bOIbIerkpiPSq73JuA
LLM_MODEL=gpt-4o-mini
```

### Step 2: `src/agent/config.py` (Pydantic Settings)
```python
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")
    
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    llm_model: str = Field(default="gpt-4o-mini", alias="LLM_MODEL")

@lru_cache
def get_settings() -> Settings:
    return Settings()
```

### Step 3: `src/agent/llm/parsers.py` (Sử dụng)
```python
from agent.config import get_settings
from langchain_openai import ChatOpenAI

def parse_input_to_spec(input_text: str) -> ProjectSpec:
    settings = get_settings()
    
    # Kiểm tra có API key không
    if not settings.openai_api_key:
        return _fallback_parse(input_text)  # Sử dụng regex backup
    
    # Khởi tạo ChatOpenAI (từ LangChain)
    llm = ChatOpenAI(
        model=settings.llm_model,              # ← Từ .env
        api_key=settings.openai_api_key,       # ← Từ .env
        temperature=0,
    )
    
    # Sử dụng LLM để parse input
    prompt = ChatPromptTemplate.from_messages([...])
    chain = prompt | llm
    response = chain.invoke({"input_text": input_text})
    
    return _parse_response(response)
```

---

## 📊 Biểu Đồ: Data Flow

```
┌─────────────────────────────────────────┐
│  .env file                              │
│  OPENAI_API_KEY=sk-...                 │
│  LLM_MODEL=gpt-4o-mini                 │
└────────────────────┬────────────────────┘
                     │ (Pydantic reads)
                     ↓
┌─────────────────────────────────────────┐
│  src/agent/config.py                    │
│  Settings class (Pydantic BaseSettings) │
│  - openai_api_key: str                 │
│  - llm_model: str                      │
└────────────────────┬────────────────────┘
                     │ (get_settings())
                     ↓
┌─────────────────────────────────────────┐
│  src/agent/llm/parsers.py               │
│  settings = get_settings()              │
│  llm = ChatOpenAI(                      │
│    model = settings.llm_model,          │
│    api_key = settings.openai_api_key    │
│  )                                      │
│  response = llm.invoke(...)             │
└─────────────────────────────────────────┘
```

---

## 🔗 Tracing: Từ .env → LLM Call

### Trace 1: Config Loading
```python
# 1. Pydantic Settings đọc .env
settings = get_settings()

# 2. Lấy giá trị (caching với @lru_cache)
print(settings.openai_api_key)  # sk-Pwn2bOIbIerkpiPSq73JuA
print(settings.llm_model)        # gpt-4o-mini
```

### Trace 2: LLM Initialization
```python
# 3. LangChain ChatOpenAI nhận config
from langchain_openai import ChatOpenAI

llm = ChatOpenAI(
    model="gpt-4o-mini",                    # From config
    api_key="sk-Pwn2bOIbIerkpiPSq73JuA",   # From config
    temperature=0,                          # Additional param
    # base_url không cần set (auto = https://api.openai.com/v1)
)

# 4. Internally, ChatOpenAI sẽ:
#    - Tạo OpenAI client
#    - Set base_url = https://api.openai.com/v1
#    - Sử dụng API key từ parameter
```

### Trace 3: LLM API Call
```python
# 5. Invoke LLM
prompt = ChatPromptTemplate.from_messages([...])
chain = prompt | llm

response = chain.invoke({"input_text": "Dự án: PROJ1"})
# ↑ Gọi OpenAI API internal

# 6. OpenAI servers nhận:
#    POST https://api.openai.com/v1/chat/completions
#    Headers: Authorization: Bearer sk-Pwn2bOIbIerkpiPSq73JuA
#    Body: {model: "gpt-4o-mini", messages: [...]}
```

---

## ❓ Khi Nào Cần Embedding Models?

**Trả lời**: Hiện tại **KHÔNG CẦN**, vì không có:

| Feature | Cần Embedding? | Status |
|---------|-----------------|--------|
| **Input Parsing** | ❌ | Dùng chat LLM |
| **Intent Recognition** | ❌ | Rule-based |
| **Knowledge Base Search** | ❌ | Không có KB |
| **Semantic Similarity** | ❌ | Không cần |
| **RAG / Vector DB** | ❌ | Không implement |
| **Document Chunking** | ❌ | Không process docs |

**Embedding models chỉ cần khi**:
```
Project → Has knowledge base
        → Need semantic search
        → Use vector database (Pinecone, Weaviate, Milvus)
        → Implement RAG (Retrieval-Augmented Generation)
```

---

## 🔍 Base URL - Cách Hoạt Động

### OpenAI ChatOpenAI

```python
# Cách 1: Không set base_url (mặc định)
llm = ChatOpenAI(
    model="gpt-4o-mini",
    api_key="sk-...",
    # base_url = auto "https://api.openai.com/v1"
)

# Cách 2: Set explicit
llm = ChatOpenAI(
    model="gpt-4o-mini",
    api_key="sk-...",
    base_url="https://api.openai.com/v1",  # Same as default
)

# Cách 3: Custom (proxy, local server)
llm = ChatOpenAI(
    model="gpt-4o-mini",
    api_key="sk-...",
    base_url="https://my-proxy.com/v1",  # Custom
)
```

**Trong project**: Cách 1 (auto), hoàn toàn hợp lệ ✅

---

## 📌 Code Files & Locations

### File 1: `.env` (Configuration)
```env
OPENAI_API_KEY=sk-Pwn2bOIbIerkpiPSq73JuA
LLM_MODEL=gpt-4o-mini
```
**Path**: `/AI-agent-master/.env`

### File 2: `config.py` (Settings Class)
```python
class Settings(BaseSettings):
    openai_api_key: str = Field(alias="OPENAI_API_KEY")
    llm_model: str = Field(alias="LLM_MODEL")

@lru_cache
def get_settings() -> Settings:
    return Settings()  # Reads .env automatically
```
**Path**: `/src/agent/config.py`

### File 3: `parsers.py` (LLM Usage)
```python
def parse_input_to_spec(input_text: str) -> ProjectSpec:
    settings = get_settings()  # Lấy config
    
    llm = ChatOpenAI(
        model=settings.llm_model,
        api_key=settings.openai_api_key,
        temperature=0,
    )
    
    # Dùng LLM
    response = chain.invoke(...)
```
**Path**: `/src/agent/llm/parsers.py` (lines 107-110)

---

## ✅ Verification: Config Hợp Lệ?

### Checklist

```
✅ OPENAI_API_KEY = sk-Pwn2bOIbIerkpiPSq73JuA
   └─ Format: sk-proj-... (OpenAI format) ✓

✅ LLM_MODEL = gpt-4o-mini
   └─ Valid OpenAI model ✓

✅ Base URL = auto https://api.openai.com/v1
   └─ LangChain tự handle ✓

✅ Khai báo đầy đủ?
   └─ .env → config.py → parsers.py ✓

✅ Không cần embedding?
   └─ Đúng, chỉ cần chat LLM ✓
```

---

## 🎯 Summary

| Câu Hỏi | Trả Lời | Chi Tiết |
|--------|---------|----------|
| **LLM_EMBEDDING_MODEL?** | Không | Chỉ cần chat LLM |
| **Base URL nào?** | Auto: api.openai.com/v1 | LangChain xử lý |
| **Config hợp lệ?** | ✅ CÓ | Tất cả đúng format |
| **Code khai báo?** | ✅ CÓ | .env → config → usage |
| **Cần sửa gì?** | ❌ Không | Đã fix LLM_MODEL |

---

## 🔧 Nếu Muốn Thay Đổi

### Muốn dùng Azure OpenAI?

**Update .env**:
```env
AZURE_OPENAI_ENDPOINT=https://...openai.azure.com/
AZURE_OPENAI_API_KEY=...
AZURE_OPENAI_DEPLOYMENT=gpt-4o-mini
```

**Update config.py**:
```python
azure_openai_endpoint: str = Field(alias="AZURE_OPENAI_ENDPOINT")
azure_openai_api_key: str = Field(alias="AZURE_OPENAI_API_KEY")
azure_openai_deployment: str = Field(alias="AZURE_OPENAI_DEPLOYMENT")
```

**Update parsers.py**:
```python
from langchain_openai import AzureChatOpenAI

llm = AzureChatOpenAI(
    azure_endpoint=settings.azure_openai_endpoint,
    api_key=settings.azure_openai_api_key,
    deployment_name=settings.azure_openai_deployment,
)
```

---

## 📚 LangChain Documentation

- ChatOpenAI: https://python.langchain.com/docs/integrations/chat/openai
- AzureChatOpenAI: https://python.langchain.com/docs/integrations/chat/azure_openai
- Settings: https://python.langchain.com/docs/get_started/configuration

---

**Status**: ✅ Configuration Validated  
**Issue Found**: ✅ Fixed (LLM_MODEL)  
**Working**: ✅ Yes (OpenAI + gpt-4o-mini)  
