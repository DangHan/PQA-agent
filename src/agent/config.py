"""
Configuration loaded from environment variables.
"""
import os
from functools import lru_cache
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Azure
    azure_tenant_id: str = Field(default="", alias="AZURE_TENANT_ID")
    azure_client_id: str = Field(default="", alias="AZURE_CLIENT_ID")
    azure_client_secret: str = Field(default="", alias="AZURE_CLIENT_SECRET")
    graph_scopes: str = Field(
        default="https://graph.microsoft.com/.default", alias="GRAPH_SCOPES"
    )

    # SharePoint
    sharepoint_site_id: str = Field(default="", alias="SHAREPOINT_SITE_ID")
    sharepoint_drive_id: str = Field(default="", alias="SHAREPOINT_DRIVE_ID")
    deliverables_root_folder: str = Field(
        default="",
        alias="DELIVERABLES_ROOT_FOLDER",
        description="Root folder. Rỗng = drive root (cấu trúc project/Deliverables/Release_X). Có giá trị = prefix (vd: Deliverables cho cấu trúc cũ).",
    )
    # Mock: khi True hoặc khi chưa có Azure/Drive ID, dùng mock SharePoint (demo)
    use_mock_graph: bool = Field(default=False, alias="USE_MOCK_GRAPH")
    # Đường dẫn thư mục mock_uploads (để trống = dùng mặc định bên cạnh src/)
    mock_uploads_dir: str = Field(default="", alias="PQA_MOCK_UPLOADS_DIR")

    # LLM (Custom Gateway)
    llm_api_key: str = Field(default="", alias="LLM_API_KEY")
    llm_chat_model: str = Field(default="gemini-4-gemini-3-flash-preview", alias="LLM_CHAT_MODEL")
    llm_base_url: str = Field(default="https://llm-gateway.rikkei.org", alias="LLM_BASE_URL")

    # Email (Mail.Send as user - set to Azure AD object id of sender mailbox)
    pm_email: str = Field(default="", alias="PM_EMAIL")
    email_from: str = Field(default="", alias="EMAIL_FROM")
    email_send_as_user_id: str = Field(default="", alias="EMAIL_SEND_AS_USER_ID")
    cc_committer: bool = Field(default=True, alias="CC_COMMITTER")

    # SMTP (Release Alert Email - fallback when Graph not used)
    smtp_host: str = Field(default="", alias="SMTP_HOST")
    smtp_port: int = Field(default=587, alias="SMTP_PORT")
    smtp_user: str = Field(default="", alias="SMTP_USER")
    smtp_password: str = Field(default="", alias="SMTP_PASSWORD")
    smtp_use_tls: bool = Field(default=True, alias="SMTP_USE_TLS")

    # Server
    api_host: str = Field(default="0.0.0.0", alias="API_HOST")
    api_port: int = Field(default=8000, alias="API_PORT")
    # Lưu báo cáo PQA ra file JSON sau mỗi lần check (thư mục reports/ tại project root)
    save_report_to_file: bool = Field(default=True, alias="PQA_SAVE_REPORT")
    # Danh sách dự án hợp lệ (phân cách bằng dấu phẩy). Để trống = chấp nhận mọi tên (chỉ kiểm tra khi dùng SharePoint thật).
    valid_projects: str = Field(default="", alias="PQA_VALID_PROJECTS")

    # Database (Release Alert Log - SQLite by default)
    database_url: str = Field(
        default="sqlite:///./release_alert.db",
        alias="DATABASE_URL",
    )

    def graph_scopes_list(self) -> List[str]:
        return [s.strip() for s in self.graph_scopes.split(",") if s.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
