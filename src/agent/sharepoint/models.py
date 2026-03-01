"""
Data models for SharePoint / Graph API responses and internal use.
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, Optional


@dataclass
class FileMetadata:
    """Metadata for a file in SharePoint."""

    id: str
    name: str
    path: str
    size: int
    last_modified_datetime: Optional[datetime]
    last_modified_by: Optional[str]
    download_url: Optional[str] = None
    raw: Optional[Dict[str, Any]] = None

    @classmethod
    def from_graph_item(cls, item: Dict[str, Any], base_path: str = "") -> "FileMetadata":
        name = item.get("name", "")
        path = f"{base_path}/{name}".strip("/") if base_path else name
        last_modified = item.get("lastModifiedDateTime")
        if isinstance(last_modified, str):
            try:
                s = last_modified.replace("Z", "+00:00")
                last_modified = datetime.fromisoformat(s)
            except Exception:
                last_modified = None
        elif last_modified is not None and not isinstance(last_modified, datetime):
            last_modified = None

        by_user = item.get("lastModifiedBy", {}) or {}
        if isinstance(by_user, dict):
            by_user = by_user.get("user", {}) or {}
            last_modified_by = (by_user.get("displayName") or by_user.get("email") or "").strip() or None
        else:
            last_modified_by = None

        return cls(
            id=item.get("id", ""),
            name=name,
            path=path,
            size=int(item.get("size", 0) or 0),
            last_modified_datetime=last_modified,
            last_modified_by=last_modified_by,
            raw=item,
        )


@dataclass
class DriveContext:
    """Identifies a SharePoint site/drive and folder path for traversal."""

    site_id: str
    drive_id: str
    folder_path: str  # relative path like "Deliverables/ProjectX/Release1"
