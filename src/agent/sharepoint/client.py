"""
Microsoft Graph / SharePoint client: auth, list files, download, send email.
"""
import logging
import tempfile
from pathlib import Path
from typing import List, Optional

import msal
import requests

from agent.config import get_settings
from agent.sharepoint.models import DriveContext, FileMetadata

logger = logging.getLogger(__name__)

GRAPH_BASE = "https://graph.microsoft.com/v1.0"


def get_access_token() -> str:
    """Obtain access token using MSAL client credential flow."""
    settings = get_settings()
    if not settings.azure_client_id or not settings.azure_client_secret or not settings.azure_tenant_id:
        raise ValueError(
            "Azure credentials not set. Set AZURE_CLIENT_ID, AZURE_CLIENT_SECRET, AZURE_TENANT_ID."
        )
    app = msal.ConfidentialClientApplication(
        settings.azure_client_id,
        authority=f"https://login.microsoftonline.com/{settings.azure_tenant_id}",
        client_credential=settings.azure_client_secret,
    )
    result = app.acquire_token_for_client(scopes=settings.graph_scopes_list())
    if "access_token" not in result:
        raise RuntimeError(
            f"Failed to acquire token: {result.get('error_description', result)}"
        )
    return result["access_token"]


def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


def list_files_in_folder(
    ctx: DriveContext,
    token: Optional[str] = None,
) -> List[FileMetadata]:
    """
    List all files (recursively) under the given drive folder.
    Uses Graph: GET /sites/{siteId}/drive/items/root:/path:/children
    and recurses into subfolders.
    """
    token = token or get_access_token()
    all_files: List[FileMetadata] = []
    base_url = f"{GRAPH_BASE}/sites/{ctx.site_id}/drive/items/root"

    def _list_path(path: str, base_path: str) -> None:
        if path:
            url = f"{base_url}:/{path}:/children"
        else:
            url = f"{base_url}/children"
        resp = requests.get(url, headers=_headers(token), timeout=30)
        resp.raise_for_status()
        data = resp.json()
        for item in data.get("value", []):
            name = item.get("name", "")
            item_path = f"{base_path}/{name}".strip("/") if base_path else name
            if "folder" in item:
                _list_path(f"{path}/{name}".strip("/") if path else name, item_path)
            else:
                meta = FileMetadata.from_graph_item(item, base_path=base_path)
                meta.download_url = item.get("@microsoft.graph.downloadUrl")
                all_files.append(meta)

    _list_path(ctx.folder_path, ctx.folder_path)
    return all_files


def list_files_in_folder_by_drive_id(
    drive_id: str,
    folder_path: str,
    token: Optional[str] = None,
) -> List[FileMetadata]:
    """
    List files using drive id: GET /drives/{drive-id}/root:/path:/children
    """
    token = token or get_access_token()
    all_files: List[FileMetadata] = []
    base_url = f"{GRAPH_BASE}/drives/{drive_id}/items/root"

    def _list_path(path: str, base_path: str) -> None:
        if path:
            url = f"{base_url}:/{path}:/children"
        else:
            url = f"{base_url}/children"
        resp = requests.get(url, headers=_headers(token), timeout=30)
        resp.raise_for_status()
        data = resp.json()
        for item in data.get("value", []):
            name = item.get("name", "")
            item_path = f"{base_path}/{name}".strip("/") if base_path else name
            if "folder" in item:
                _list_path(f"{path}/{name}".strip("/") if path else name, item_path)
            else:
                meta = FileMetadata.from_graph_item(item, base_path=base_path)
                meta.download_url = item.get("@microsoft.graph.downloadUrl")
                all_files.append(meta)

    _list_path(folder_path, folder_path)
    return all_files


def download_file(
    download_url: str,
    token: Optional[str] = None,
    save_path: Optional[Path] = None,
) -> Path:
    """
    Download file from Graph download URL to a local path.
    Returns the path to the downloaded file.
    Note: @microsoft.graph.downloadUrl is often pre-authenticated; token may be omitted for that URL.
    """
    token = token or get_access_token()
    h = _headers(token)
    resp = requests.get(download_url, headers=h, timeout=60, stream=True)
    resp.raise_for_status()
    if save_path is None:
        fd, save_path = tempfile.mkstemp(suffix=".tmp")
        save_path = Path(save_path)
    else:
        save_path = Path(save_path)
    save_path.parent.mkdir(parents=True, exist_ok=True)
    with open(save_path, "wb") as f:
        for chunk in resp.iter_content(chunk_size=8192):
            if chunk:
                f.write(chunk)
    return save_path


def download_file_by_id(
    drive_id: str,
    item_id: str,
    token: Optional[str] = None,
    save_path: Optional[Path] = None,
) -> Path:
    """
    Get download URL for item then download. Uses /drives/{id}/items/{id}.
    """
    token = token or get_access_token()
    url = f"{GRAPH_BASE}/drives/{drive_id}/items/{item_id}"
    resp = requests.get(url, headers=_headers(token), timeout=30)
    resp.raise_for_status()
    item = resp.json()
    download_url = item.get("@microsoft.graph.downloadUrl")
    if not download_url:
        raise ValueError(f"No download URL for item {item_id}")
    return download_file(download_url, token=token, save_path=save_path)


def send_email(
    to_emails: List[str],
    subject: str,
    body_html: str,
    cc_emails: Optional[List[str]] = None,
    send_as_user_id: Optional[str] = None,
    token: Optional[str] = None,
) -> None:
    """
    Send email via Microsoft Graph.
    Requires Mail.Send (application) and a user id to send as (e.g. shared mailbox).
    """
    settings = get_settings()
    token = token or get_access_token()
    user_id = send_as_user_id or getattr(settings, "email_send_as_user_id", None)
    if not user_id:
        raise ValueError(
            "Email send requires a user id. Set EMAIL_SEND_AS_USER_ID to the Azure AD object id of the sender mailbox."
        )
    message = {
        "message": {
            "subject": subject,
            "body": {"contentType": "HTML", "content": body_html},
            "toRecipients": [{"emailAddress": {"address": a}} for a in to_emails],
        }
    }
    if cc_emails:
        message["message"]["ccRecipients"] = [
            {"emailAddress": {"address": a}} for a in cc_emails
        ]
    url = f"{GRAPH_BASE}/users/{user_id}/sendMail"
    resp = requests.post(url, headers=_headers(token), json=message, timeout=30)
    resp.raise_for_status()
    logger.info("Email sent to %s", to_emails)


def list_projects_in_deliverables(token: Optional[str] = None) -> List[str]:
    """
    List project folder names at root (cấu trúc: project/Deliverables/Release_X).
    Nếu deliverables_root_folder rỗng: list root children (project folders).
    Nếu có: list children của root folder đó (tương thích cũ).
    Returns empty list if root not found or on error.
    """
    settings = get_settings()
    drive_id = settings.sharepoint_drive_id
    root = (settings.deliverables_root_folder or "").strip("/")
    if not drive_id:
        return []
    token = token or get_access_token()
    base_url = f"{GRAPH_BASE}/drives/{drive_id}/items/root"
    url = f"{base_url}:/{root}:/children" if root else f"{base_url}/children"
    try:
        resp = requests.get(url, headers=_headers(token), timeout=30)
        resp.raise_for_status()
        data = resp.json()
        projects = []
        for item in data.get("value", []):
            if "folder" in item:
                projects.append(item.get("name", ""))
        return [p for p in projects if p]
    except Exception as e:
        logger.warning("list_projects_in_deliverables failed: %s", e)
        return []


def list_deliverables_for_path(
    folder_relative_path: str,
    token: Optional[str] = None,
) -> List[FileMetadata]:
    """
    List all files under folder_relative_path.
    Cấu trúc mới: project_name/Deliverables/Release_X (project trước, Deliverables sau).
    folder_relative_path: e.g. "ProjectCode/Deliverables/Release_1".
    Nếu deliverables_root_folder rỗng: dùng folder_relative_path trực tiếp.
    """
    settings = get_settings()
    drive_id = settings.sharepoint_drive_id
    root = (settings.deliverables_root_folder or "").strip("/")
    full_path = f"{root}/{folder_relative_path}".strip("/") if root else folder_relative_path
    if not drive_id:
        raise ValueError("SHAREPOINT_DRIVE_ID is not set.")
    return list_files_in_folder_by_drive_id(drive_id, full_path, token=token)
