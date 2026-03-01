"""
Mock Microsoft Graph / SharePoint client cho demo khi chưa có Azure/Graph.
Trả về cấu trúc thư mục và file mẫu động theo input, tạo file tạm khi cần download.
Hỗ trợ upload file: file upload vào mock_uploads sẽ được dùng khi agent kiểm tra release.
"""
import hashlib
import logging
import tempfile
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable, Dict, List, Optional

import openpyxl

from agent.sharepoint.models import FileMetadata

logger = logging.getLogger(__name__)

# Thư mục lưu file upload trong mock (tương đương thư mục SharePoint)
def _resolve_mock_uploads_dir() -> Path:
    from agent.config import get_settings
    s = get_settings()
    if s.mock_uploads_dir and s.mock_uploads_dir.strip():
        return Path(s.mock_uploads_dir.strip()).resolve()
    return Path(__file__).resolve().parent.parent.parent.parent / "mock_uploads"


_MOCK_UPLOADS_DIR = _resolve_mock_uploads_dir()
UPLOADED_FILE_ID_PREFIX = "uploaded:"


def _hash_string(s: str, max_val: int = 100) -> int:
    """Hash string to deterministic int for variation without randomness."""
    return int(hashlib.md5(s.encode()).hexdigest(), 16) % max_val


def _generate_mock_tree_from_spec(project_name: str, spec: Optional[Dict] = None) -> Dict[str, List[dict]]:
    """
    Generate mock tree based on actual project spec from user input.
    If spec provided, create files/folders matching the user's release structure.
    Otherwise, use hash-based variation like before.
    """
    # Base tree: project_name/Deliverables/Release_X (project first, then Deliverables)
    tree = {
        "": [
            {"name": project_name, "type": "folder", "id": f"mock-{project_name}"},
        ],
        project_name: [
            {"name": "Deliverables", "type": "folder", "id": "mock-deliverables"},
        ],
    }
    
    # If spec is provided, create releases from user input
    if spec and isinstance(spec, dict) and spec.get("releases"):
        releases = spec.get("releases", [])
        
        # Create Release folders from spec under project_name/Deliverables
        release_folders = [
            {"name": f"Release_{i+1}", "type": "folder", "id": f"mock-r{i+1}"}
            for i in range(len(releases))
        ]
        tree[f"{project_name}/Deliverables"] = release_folders
        
        # Create files for each release based on user's deliverables
        for i, release in enumerate(releases):
            release_num = i + 1
            release_path = f"{project_name}/Deliverables/Release_{release_num}"
            files = []
            if release is None or not isinstance(release, dict):
                tree[release_path] = files
                continue
            # Base version from release number
            version = f"v{release_num}.0"
            # Create files based on user's deliverables list
            deliverables = release.get("deliverables", []) or []
            deliverables_lower = [d.lower() if isinstance(d, str) else "" for d in deliverables]
            deliverables_str = " ".join(deliverables_lower)
            
            # DD files
            if "design" in deliverables_str or "dd" in deliverables_str:
                if "detail design" in deliverables_str or ("dd" in deliverables_str and "detail" in deliverables_str):
                    files.append({
                        "name": f"{project_name}_DetailDesign_{version}.xlsx",
                        "type": "file",
                        "size": 15000,
                        "id": f"mock-dd-r{release_num}"
                    })
                if "db design" in deliverables_str:
                    files.append({
                        "name": f"{project_name}_DBDesign_{version}.xlsx",
                        "type": "file",
                        "size": 12000,
                        "id": f"mock-db-r{release_num}"
                    })
                if "api design" in deliverables_str:
                    files.append({
                        "name": f"{project_name}_APIDesign_{version}.xlsx",
                        "type": "file",
                        "size": 11000,
                        "id": f"mock-api-r{release_num}"
                    })
            
            # Source code
            if "source" in deliverables_str:
                files.append({
                    "name": f"{project_name}_SourceCode_{version}.zip",
                    "type": "file",
                    "size": 50000,
                    "id": f"mock-zip-r{release_num}",
                    "password_protected": True
                })
            
            # IT/ST reports
            if "it" in deliverables_str or "st" in deliverables_str or "test" in deliverables_str:
                if "it" in deliverables_str and "report" in deliverables_str:
                    files.append({
                        "name": f"{project_name}_IT_Report_{version}.xlsx",
                        "type": "file",
                        "size": 18000,
                        "id": f"mock-it-r{release_num}"
                    })
                if "st" in deliverables_str and "report" in deliverables_str:
                    files.append({
                        "name": f"{project_name}_ST_Report_{version}.xlsx",
                        "type": "file",
                        "size": 19000,
                        "id": f"mock-st-r{release_num}"
                    })
                if "evidence" in deliverables_str:
                    files.append({
                        "name": f"{project_name}_TestEvidence_{version}.xlsx",
                        "type": "file",
                        "size": 20000,
                        "id": f"mock-ev-r{release_num}",
                        "has_test_status": True,
                        "all_tests_pass": True
                    })
            
            # User guide (including Vietnamese "Tài liệu hướng dẫn sử dụng")
            if "guide" in deliverables_str or "user" in deliverables_str or "hướng dẫn" in deliverables_str:
                files.append({
                    "name": f"{project_name}_UserGuide_{version}.xlsx",
                    "type": "file",
                    "size": 14000,
                    "id": f"mock-ug-r{release_num}"
                })
            
            # Release Note
            if "release note" in deliverables_str:
                files.append({
                    "name": f"Release_Note_{version}.txt",
                    "type": "file",
                    "size": 800,
                    "id": f"mock-rn-r{release_num}",
                    "complete": True
                })
            
            tree[release_path] = files
        
        return tree
    
    # Fallback: use hash-based variation if no spec provided
    return _generate_mock_tree(project_name)


def _generate_mock_tree(project_name: str) -> Dict[str, List[dict]]:
    """
    Generate mock tree dinamically based on project_name.
    Ensures consistent results per project but variation across projects.
    """
    # Seed variation per project: some projects missing files, different versions, etc.
    project_hash = _hash_string(project_name, 100)
    
    # Variations based on project hash
    has_dd_in_r1 = project_hash % 10 != 7  # ~90% of projects have DD in R1
    has_db_design = project_hash % 10 != 5  # ~90% have DB Design
    has_api_design = project_hash % 10 != 3  # ~90% have API Design
    zip_is_protected = project_hash % 10 != 2  # ~90% of zips are protected
    has_all_tests_pass = project_hash % 5 != 0  # ~80% have all pass
    rn_is_complete = project_hash % 8 != 0  # ~87% have complete release note
    
    # Base version numbers vary
    dd_version = f"v{1 + project_hash % 3}.{project_hash % 5}"  # v1.0 - v3.4
    
    tree = {
        "": [
            {"name": project_name, "type": "folder", "id": f"mock-{project_name}"},
        ],
        project_name: [
            {"name": "Deliverables", "type": "folder", "id": "mock-deliverables"},
        ],
        f"{project_name}/Deliverables": [
            {"name": "Release_1", "type": "folder", "id": "mock-r1"},
            {"name": "Release_2", "type": "folder", "id": "mock-r2"},
            {"name": "Release_3", "type": "folder", "id": "mock-r3"},
        ],
    }
    
    # Release_1: DD files (Design phase)
    release_1_files = []
    if has_dd_in_r1:
        release_1_files.append(
            {"name": f"{project_name}_DetailDesign_{dd_version}.xlsx", "type": "file", "size": 15000 + project_hash * 100, "id": "mock-dd-r1"}
        )
    if has_db_design:
        release_1_files.append(
            {"name": f"{project_name}_DBDesign_{dd_version}.xlsx", "type": "file", "size": 12000 + project_hash * 80, "id": "mock-db-r1"}
        )
    if has_api_design:
        release_1_files.append(
            {"name": f"{project_name}_APIDesign_{dd_version}.xlsx", "type": "file", "size": 11000 + project_hash * 90, "id": "mock-api-r1"}
        )
    
    tree[f"{project_name}/Deliverables/Release_1"] = release_1_files
    
    # Release_2: Source + Testing reports
    src_version = f"v{1 + (project_hash + 1) % 3}.{(project_hash + 1) % 5}"
    release_2_files = [
        {
            "name": f"{project_name}_SourceCode_{src_version}.zip",
            "type": "file",
            "size": 50000 + project_hash * 500,
            "id": "mock-zip-r2",
            "password_protected": zip_is_protected,
        },
        {
            "name": f"{project_name}_IT_Report_{src_version}.xlsx",
            "type": "file",
            "size": 18000 + project_hash * 200,
            "id": "mock-it-r2",
        },
        {
            "name": f"{project_name}_ST_Report_{src_version}.xlsx",
            "type": "file",
            "size": 19000 + project_hash * 250,
            "id": "mock-st-r2",
        },
        {
            "name": f"{project_name}_TestEvidence_{src_version}.xlsx",
            "type": "file",
            "size": 20000 + project_hash * 300,
            "id": "mock-ev-r2",
            "has_test_status": True,
            "all_tests_pass": has_all_tests_pass,
        },
        {
            "name": f"{project_name}_UserGuide_{src_version}.xlsx",
            "type": "file",
            "size": 14000 + project_hash * 150,
            "id": "mock-ug-r2",
        },
    ]
    
    if rn_is_complete:
        release_2_files.append(
            {"name": f"Release_Note_{src_version}.txt", "type": "file", "size": 800 + project_hash % 500, "id": "mock-rn-r2"}
        )
    
    tree[f"{project_name}/Deliverables/Release_2"] = release_2_files
    
    # Release_3: Updated versions
    src_version_r3 = f"v{1 + (project_hash + 2) % 3}.{(project_hash + 2) % 5}"
    if has_dd_in_r1:  # Include DD update in R3 too
        release_3_files = [
            {"name": f"{project_name}_DetailDesign_{src_version_r3}.xlsx", "type": "file", "size": 15500 + project_hash * 110, "id": "mock-dd-r3"},
        ]
    else:
        release_3_files = []
    
    release_3_files.extend([
        {
            "name": f"{project_name}_SourceCode_{src_version_r3}.zip",
            "type": "file",
            "size": 52000 + project_hash * 520,
            "id": "mock-zip-r3",
            "password_protected": zip_is_protected,
        },
        {
            "name": f"{project_name}_IT_Report_{src_version_r3}.xlsx",
            "type": "file",
            "size": 18500 + project_hash * 210,
            "id": "mock-it-r3",
        },
        {
            "name": f"{project_name}_ST_Report_{src_version_r3}.xlsx",
            "type": "file",
            "size": 19200 + project_hash * 260,
            "id": "mock-st-r3",
        },
        {
            "name": f"{project_name}_TestEvidence_{src_version_r3}.xlsx",
            "type": "file",
            "size": 21000 + project_hash * 310,
            "id": "mock-ev-r3",
            "has_test_status": True,
            "all_tests_pass": has_all_tests_pass,
        },
        {
            "name": f"{project_name}_UserGuide_{src_version_r3}.xlsx",
            "type": "file",
            "size": 14500 + project_hash * 160,
            "id": "mock-ug-r3",
        },
        {
            "name": f"Release_Note_{src_version_r3}.txt",
            "type": "file",
            "size": 900 + project_hash % 600,
            "id": "mock-rn-r3",
            "complete": rn_is_complete,
        },
    ])
    
    tree[f"{project_name}/Deliverables/Release_3"] = release_3_files
    
    return tree


# Cache generated trees per project
_mock_tree_cache: Dict[str, Dict[str, List[dict]]] = {}


def _list_uploaded_files_for_prefix(prefix: str, base_path: str) -> List[FileMetadata]:
    """Liệt kê file đã upload trong path (prefix = project/Deliverables/Release_X)."""
    if not _MOCK_UPLOADS_DIR.exists():
        return []
    safe_prefix = prefix.strip("/").replace("..", "")
    upload_dir = _MOCK_UPLOADS_DIR / safe_prefix
    if not upload_dir.exists() or not upload_dir.is_dir():
        return []
    out: List[FileMetadata] = []
    for f in upload_dir.iterdir():
        if f.is_file():
            stat = f.stat()
            mod_dt = datetime.fromtimestamp(stat.st_mtime)
            item_path = f"{base_path}/{f.name}".strip("/") if base_path else f.name
            meta = FileMetadata(
                id=f"{UPLOADED_FILE_ID_PREFIX}{safe_prefix}/{f.name}",
                name=f.name,
                path=item_path,
                size=stat.st_size,
                last_modified_datetime=mod_dt,
                last_modified_by="Uploaded User",
                download_url=None,
                raw={"name": f.name, "is_uploaded": True},
            )
            out.append(meta)
    return out


def _list_files_recursive(prefix: str, base_path: str, tree: Dict[str, List[dict]]) -> List[FileMetadata]:
    """Duyệt cây mock, trả về tất cả file dưới base_path."""
    out: List[FileMetadata] = []
    key = prefix.strip("/") if prefix else ""
    items = tree.get(key, [])
    # Ngày sửa: 2 ngày trước (để pass overview check nếu release ngày mai)
    mod_dt = datetime.now() - timedelta(days=2)
    mod_str = mod_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    for item in items:
        if not item or not isinstance(item, dict):
            continue
        name = item.get("name", "")
        item_type = item.get("type", "file")
        item_id = item.get("id", "")
        item_path = f"{base_path}/{name}".strip("/") if base_path else name
        if item_type == "folder":
            sub_prefix = f"{prefix}/{name}".strip("/") if prefix else name
            out.extend(_list_files_recursive(sub_prefix, item_path, tree))
        else:
            meta = FileMetadata(
                id=item_id,
                name=name,
                path=item_path,
                size=int(item.get("size", 0)),
                last_modified_datetime=mod_dt,
                last_modified_by="Demo User",
                download_url=None,
                raw={"name": name, "lastModifiedDateTime": mod_str, **{k: v for k, v in item.items() if k not in ["name", "type", "size", "id"]}},
            )
            out.append(meta)
    return out


def _get_mock_tree(project_name: str, spec: Optional[Dict] = None) -> Dict[str, List[dict]]:
    """Get or generate mock tree for project (cached).
    
    If spec is provided, generate tree based on user's project structure.
    Otherwise, use hash-based variation (cached).
    """
    # If spec provided, always generate fresh (don't cache, respects user input)
    if spec:
        return _generate_mock_tree_from_spec(project_name, spec)
    
    # Otherwise, use cached hash-based variation
    if project_name not in _mock_tree_cache:
        _mock_tree_cache[project_name] = _generate_mock_tree_from_spec(project_name, None)
    return _mock_tree_cache[project_name]


def _list_uploaded_files_for_prefix_both_structures(prefix: str, base_path: str) -> List[FileMetadata]:
    """Liệt kê file upload, thử cả cấu trúc mới và cũ."""
    out = _list_uploaded_files_for_prefix(prefix, base_path)
    if out:
        return out
    # Cấu trúc cũ: Deliverables/{project}/Release_X thay vì {project}/Deliverables/Release_X
    parts = prefix.strip("/").split("/")
    if len(parts) >= 3 and parts[1] == "Deliverables":
        project, _, rest = parts[0], parts[1], "/".join(parts[2:])
        alt_prefix = f"Deliverables/{project}/{rest}".strip("/")
        return _list_uploaded_files_for_prefix(alt_prefix, base_path)
    return out


def list_deliverables_for_path_mock(folder_relative_path: str, project_name: str = "DEMOPROJ", spec: Optional[Dict] = None) -> List[FileMetadata]:
    """
    Trả về danh sách file thực tế trong mock_uploads cho path.
    Chỉ dùng file đã upload – không dùng mock tree ảo.
    Thư mục rỗng = không có file = validation sẽ FAIL.
    Cấu trúc: project_name/Deliverables/Release_X hoặc Deliverables/project_name/Release_X.
    """
    parts = folder_relative_path.strip("/").split("/")
    if parts and parts[0] == project_name:
        parts = parts[1:]
    if parts and parts[0] == "Deliverables":
        parts = parts[1:]

    if parts:
        prefix = f"{project_name}/Deliverables/{'/'.join(parts)}".strip("/")
    else:
        prefix = f"{project_name}/Deliverables"

    return _list_uploaded_files_for_prefix_both_structures(prefix, prefix)


def list_projects_from_mock_uploads() -> List[str]:
    """
    Liệt kê tên dự án trong mock_uploads/.
    Hỗ trợ 2 cấu trúc:
    - Mới: mock_uploads/{project_name}/Deliverables/Release_X
    - Cũ: mock_uploads/Deliverables/{project_name}/Release_X
    Dùng cho demo mode: chỉ chấp nhận dự án đã được tạo/tải lên.
    """
    if not _MOCK_UPLOADS_DIR.exists():
        return []
    projects: List[str] = []
    for d in _MOCK_UPLOADS_DIR.iterdir():
        if not d.is_dir() or not d.name:
            continue
        if d.name == "Deliverables":
            # Cấu trúc cũ: Deliverables/PROJ1, PROJ2, ...
            for sub in d.iterdir():
                if sub.is_dir() and sub.name:
                    projects.append(sub.name)
        else:
            # Cấu trúc mới: DEMOPROJ/Deliverables/...
            projects.append(d.name)
    return list(dict.fromkeys(projects))  # unique, preserve order


def _to_physical_dirs(logical_path: str) -> List[Path]:
    """
    Map logical path to physical directory path(s).
    Hỗ trợ 2 cấu trúc:
    - Mới: mock_uploads/{project}/Deliverables/Release_X
    - Cũ: mock_uploads/Deliverables/{project}/Release_X
    """
    if not _MOCK_UPLOADS_DIR.exists():
        return []
    safe = logical_path.strip("/").replace("..", "").replace("\\", "/")
    parts = [p for p in safe.split("/") if p]
    out: List[Path] = []
    if not parts:
        return []
    if len(parts) == 1:
        # "DEMOPROJ" -> mock_uploads/DEMOPROJ hoặc mock_uploads/Deliverables/DEMOPROJ
        p_new = _MOCK_UPLOADS_DIR / parts[0]
        p_old = _MOCK_UPLOADS_DIR / "Deliverables" / parts[0]
        if p_new.exists() and p_new.is_dir():
            out.append(p_new)
        if p_old.exists() and p_old.is_dir() and p_old not in out:
            out.append(p_old)
        return out
    if len(parts) >= 2 and parts[1] == "Deliverables":
        # "DEMOPROJ/Deliverables" hoặc "DEMOPROJ/Deliverables/Release_1"
        project = parts[0]
        rest = "/".join(parts[2:])  # Release_1, Release_1/file, ...
        p_new = _MOCK_UPLOADS_DIR / project / "Deliverables" / rest if rest else _MOCK_UPLOADS_DIR / project / "Deliverables"
        p_old = _MOCK_UPLOADS_DIR / "Deliverables" / project / rest if rest else _MOCK_UPLOADS_DIR / "Deliverables" / project
        if p_new.exists() and p_new.is_dir():
            out.append(p_new)
        if p_old.exists() and p_old.is_dir() and p_old not in out:
            out.append(p_old)
        return out
    # Fallback: direct path
    direct = _MOCK_UPLOADS_DIR / safe
    if direct.exists() and direct.is_dir():
        out.append(direct)
    return out


def _get_uploaded_children_for_path(relative_path: str) -> List[dict]:
    """
    Trả về danh sách con (folder + file) đã upload trong path.
    relative_path: "Deliverables" | "Deliverables/DEMOPROJ/Release_1" | ...
    """
    if not _MOCK_UPLOADS_DIR.exists():
        return []
    safe_path = relative_path.strip("/").replace("..", "")
    upload_dir = _MOCK_UPLOADS_DIR / safe_path
    if not upload_dir.exists() or not upload_dir.is_dir():
        return []
    result = []
    for f in upload_dir.iterdir():
        stat = f.stat()
        if f.is_dir():
            result.append({
                "name": f.name,
                "type": "folder",
                "size": 0,
                "id": f"{UPLOADED_FILE_ID_PREFIX}{safe_path}/{f.name}/",
                "lastModified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                "is_uploaded": True,
            })
        else:
            result.append({
                "name": f.name,
                "type": "file",
                "size": stat.st_size,
                "id": f"{UPLOADED_FILE_ID_PREFIX}{safe_path}/{f.name}",
                "lastModified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                "is_uploaded": True,
            })
    return result


def _get_uploaded_files_for_path(relative_path: str) -> List[dict]:
    """
    Trả về danh sách file đã upload trong path (chỉ file, không có folder).
    relative_path: "Deliverables" | "Deliverables/DEMOPROJ/Release_1" | ...
    """
    children = _get_uploaded_children_for_path(relative_path)
    return [c for c in children if c.get("type") == "file"]


def _list_children_from_dirs(physical_dirs: List[Path], logical_path: str) -> List[dict]:
    """Gộp children từ nhiều physical dirs, loại trùng tên (ưu tiên đầu tiên)."""
    seen: Dict[str, dict] = {}
    for d in physical_dirs:
        if not d.exists() or not d.is_dir():
            continue
        for f in d.iterdir():
            name = f.name
            if name in seen:
                continue
            stat = f.stat()
            safe = logical_path.strip("/")
            prefix = f"{safe}/{name}" if safe else name
            if f.is_dir():
                seen[name] = {
                    "name": name,
                    "type": "folder",
                    "size": 0,
                    "id": f"{UPLOADED_FILE_ID_PREFIX}{prefix}/",
                    "lastModified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                }
            else:
                seen[name] = {
                    "name": name,
                    "type": "file",
                    "size": stat.st_size,
                    "id": f"{UPLOADED_FILE_ID_PREFIX}{prefix}",
                    "lastModified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                }
    return list(seen.values())


def list_mock_children(relative_path: str, project_name: str = "DEMOPROJ") -> List[dict]:
    """
    Trả về danh sách con (folder + file) của path cho mock UI.
    Ở root: hiển thị dự án (DEMOPROJ, Demo2...) chứ không hiển thị Deliverables.
    Hỗ trợ 2 cấu trúc: mock_uploads/{project}/Deliverables/... và mock_uploads/Deliverables/{project}/...
    """
    # Chỉ thay DEMOPROJ khi path thực sự dùng tên rút gọn, tránh "DEMOPROJECT" -> "DEMOPROJECTECT"
    if project_name != "DEMOPROJ" and (relative_path == "DEMOPROJ" or relative_path.startswith("DEMOPROJ/")):
        relative_path = relative_path.replace("DEMOPROJ", project_name)

    path_for_uploads = relative_path.strip("/") if relative_path else ""
    mod_dt = datetime.now() - timedelta(days=2)

    # Root: hiển thị danh sách dự án, không hiển thị Deliverables
    if not path_for_uploads:
        projects = list_projects_from_mock_uploads()
        result = []
        for proj in projects:
            physical_dirs = _to_physical_dirs(proj)
            mtime = mod_dt
            for d in physical_dirs:
                if d.exists():
                    mtime = datetime.fromtimestamp(d.stat().st_mtime)
                    break
            result.append({
                "name": proj,
                "type": "folder",
                "size": 0,
                "id": f"{UPLOADED_FILE_ID_PREFIX}{proj}/",
                "lastModified": mtime.isoformat(),
            })
        return result

    # Path "PROJECT": cấu trúc cũ có mock_uploads/Deliverables/PROJECT chứa Release_X trực tiếp
    # -> hiển thị "Deliverables" ảo (folder) thay vì Release_X
    parts = path_for_uploads.split("/")
    if len(parts) == 1:
        physical_dirs = _to_physical_dirs(path_for_uploads)
        p_old = _MOCK_UPLOADS_DIR / "Deliverables" / parts[0]
        p_new = _MOCK_UPLOADS_DIR / parts[0]
        if p_old.exists() and p_new.exists():
            # Cả hai tồn tại: ưu tiên cấu trúc mới
            children = _list_children_from_dirs([p_new], path_for_uploads)
        elif p_old.exists() and not p_new.exists():
            # Chỉ cấu trúc cũ: thư mục có Release_X -> hiển thị Deliverables ảo
            children = [{
                "name": "Deliverables",
                "type": "folder",
                "size": 0,
                "id": f"{UPLOADED_FILE_ID_PREFIX}{path_for_uploads}/Deliverables/",
                "lastModified": datetime.fromtimestamp(p_old.stat().st_mtime).isoformat(),
            }]
        else:
            children = _list_children_from_dirs(physical_dirs, path_for_uploads)
        return [{"name": x["name"], "type": x.get("type", "file"), "size": x.get("size", 0), "id": x.get("id", ""), "lastModified": x.get("lastModified", mod_dt.isoformat())} for x in children]

    # Path sâu hơn: dùng _to_physical_dirs
    physical_dirs = _to_physical_dirs(path_for_uploads)
    if not physical_dirs:
        return []
    children = _list_children_from_dirs(physical_dirs, path_for_uploads)
    return [{"name": x["name"], "type": x.get("type", "file"), "size": x.get("size", 0), "id": x.get("id", ""), "lastModified": x.get("lastModified", mod_dt.isoformat())} for x in children]


def _make_minimal_xlsx(has_record_of_change: bool = True, has_a1: bool = True, all_pass: bool = True) -> Path:
    """Tạo file Excel tạm: Record of Change, A1, (tùy chọn) cột Status toàn Pass."""
    fd, path = tempfile.mkstemp(suffix=".xlsx")
    Path(path).unlink(missing_ok=True)
    path = Path(path)
    wb = openpyxl.Workbook()
    if has_record_of_change:
        ws_roc = wb.create_sheet("Record of Change", 0)
        if has_a1:
            ws_roc["A1"] = "Version 1.0"
        ws_roc["A2"] = "Date"
        ws_roc["B2"] = "Author"
        ws_roc["C2"] = "Changes"
    ws = wb.active
    if ws.title != "Record of Change" and has_a1:
        ws["A1"] = "Content"
    if all_pass:
        ws["A10"] = "Test Case"
        ws["B10"] = "Status"
        ws["A11"] = "TC01"
        ws["B11"] = "Pass"
        ws["A12"] = "TC02"
        ws["B12"] = "Pass"
    wb.save(path)
    wb.close()
    return path


def _make_password_zip() -> Path:
    """Tạo file zip có mật khẩu (mock source code)."""
    tmp = tempfile.NamedTemporaryFile(suffix=".zip", delete=False)
    tmp_path = Path(tmp.name)
    tmp.close()
    try:
        import pyzipper
        with pyzipper.AESZipFile(tmp_path, "w", encryption=pyzipper.WZ_AES) as zf:
            zf.setpassword(b"demo123")
            zf.writestr("readme.txt", "Mock source code")
        return tmp_path
    except Exception:
        tmp_path.unlink(missing_ok=True)
    # Fallback: zip thường (validator sẽ báo "phải có mật khẩu")
    return _make_unprotected_zip()


def _make_unprotected_zip() -> Path:
    """Tạo file zip không có mật khẩu (demo variation)."""
    fd, path = tempfile.mkstemp(suffix=".zip")
    Path(path).unlink(missing_ok=True)
    path = Path(path)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("readme.txt", "Mock source code (unprotected)")
    return path


def _make_release_note_txt(is_complete: bool = True) -> Path:
    """Tạo file Release Note .txt nội dung mẫu (có thể incomplete)."""
    fd, path = tempfile.mkstemp(suffix=".txt")
    Path(path).unlink(missing_ok=True)
    path = Path(path)
    
    if is_complete:
        content = (
            "Release Note\n"
            "Detail Design (DD), Source code, IT report, ST report, Test evidence, User guide.\n"
        )
    else:
        # Incomplete: missing some deliverables
        content = (
            "Release Note\n"
            "Source code, IT report.\n"
        )
    
    path.write_text(content, encoding="utf-8")
    return path


# Cache temp files by mock id để tái sử dụng trong cùng phiên
_mock_file_cache: Dict[str, Path] = {}


def get_mock_download_path(meta: FileMetadata) -> Path:
    """
    Trả về Path tới file tạm tương ứng mock file (để validator đọc).
    Nếu file đã upload (id bắt đầu uploaded:), trả về path thực tế trong mock_uploads.
    Cache theo meta.id cho mock generated files.
    """
    global _mock_file_cache
    # File đã upload: trả về path thực trong mock_uploads
    if meta.id and meta.id.startswith(UPLOADED_FILE_ID_PREFIX):
        rel_path = meta.id[len(UPLOADED_FILE_ID_PREFIX):]
        real_path = _MOCK_UPLOADS_DIR / rel_path
        if real_path.exists() and real_path.is_file():
            return real_path
        raise FileNotFoundError(f"Uploaded file not found: {rel_path}")
    
    if meta.id in _mock_file_cache and _mock_file_cache[meta.id].exists():
        return _mock_file_cache[meta.id]
    
    name_lower = (meta.name or "").lower()
    
    # Extract metadata from raw if present
    raw_data = meta.raw or {}
    password_protected = raw_data.get("password_protected", True)  # Default: assume protected
    has_test_status = raw_data.get("has_test_status", False)
    all_tests_pass = raw_data.get("all_tests_pass", True)
    is_complete_rn = raw_data.get("complete", True)
    
    if name_lower.endswith(".zip"):
        p = _make_password_zip() if password_protected else _make_unprotected_zip()
    elif name_lower.endswith(".txt"):
        p = _make_release_note_txt(is_complete=is_complete_rn)
    else:
        # xlsx: có Record of Change, A1; nếu tên có IT/ST/Evidence thì có cột Status
        is_it_st = "it" in name_lower or "st" in name_lower or "evidence" in name_lower
        has_test_data = is_it_st or has_test_status
        all_pass = all_tests_pass if has_test_data else True
        p = _make_minimal_xlsx(has_record_of_change=True, has_a1=True, all_pass=all_pass)
    
    _mock_file_cache[meta.id] = p
    return p


def create_mock_download_fn() -> Callable[[FileMetadata], Path]:
    """Trả về hàm download_fn(FileMetadata) -> Path dùng trong workflow khi mock."""
    return get_mock_download_path


def _write_minimal_xlsx_to(dest: Path, has_record_of_change: bool = True, has_a1: bool = True, all_pass: bool = True) -> None:
    """Ghi file Excel tối thiểu trực tiếp vào dest (tránh lỗi temp file trên Windows)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    if has_record_of_change:
        ws_roc = wb.create_sheet("Record of Change", 0)
        if has_a1:
            ws_roc["A1"] = "Version 1.0"
        ws_roc["A2"] = "Date"
        ws_roc["B2"] = "Author"
        ws_roc["C2"] = "Changes"
    ws = wb.active
    if ws.title != "Record of Change" and has_a1:
        ws["A1"] = "Content"
    if all_pass:
        ws["A10"] = "Test Case"
        ws["B10"] = "Status"
        ws["A11"] = "TC01"
        ws["B11"] = "Pass"
        ws["A12"] = "TC02"
        ws["B12"] = "Pass"
    wb.save(dest)
    wb.close()


def seed_mock_uploads_for_project(project_name: str = "DEMOPROJECT") -> List[str]:
    """
    Tạo thư mục và file mock cho 3 release trong mock_uploads/{project}/Deliverables/.
    Dùng cho test: Release_1 (DD), Release_2 (Source, IT, ST, Test evidence, User guide),
    Release_3 (đầy đủ + Release Note).
    Trả về danh sách đường dẫn file đã tạo.
    """
    import shutil

    base = _MOCK_UPLOADS_DIR / project_name / "Deliverables"
    base.mkdir(parents=True, exist_ok=True)
    created: List[str] = []

    def _add(rel: str) -> None:
        created.append(f"{project_name}/Deliverables/{rel}")

    # Release 1 – DD
    r1 = base / "Release_1"
    r1.mkdir(parents=True, exist_ok=True)
    _write_minimal_xlsx_to(r1 / f"{project_name}_DetailDesign_v1.0.xlsx")
    _add("Release_1/" + f"{project_name}_DetailDesign_v1.0.xlsx")

    # Release 2 – Trước UAT
    r2 = base / "Release_2"
    r2.mkdir(parents=True, exist_ok=True)
    zip_f = _make_password_zip()
    shutil.copy2(zip_f, r2 / f"{project_name}_SourceCode_v2.0.zip")
    try:
        zip_f.unlink(missing_ok=True)
    except Exception:
        pass
    _add("Release_2/" + f"{project_name}_SourceCode_v2.0.zip")
    for name in [f"{project_name}_IT_Report_v2.0.xlsx", f"{project_name}_ST_Report_v2.0.xlsx",
                 f"{project_name}_TestEvidence_v2.0.xlsx", f"{project_name}_UserGuide_v2.0.xlsx"]:
        _write_minimal_xlsx_to(r2 / name)
        _add("Release_2/" + name)

    # Release 3 – Sau khi fix UAT
    r3 = base / "Release_3"
    r3.mkdir(parents=True, exist_ok=True)
    zip_r3 = _make_password_zip()
    shutil.copy2(zip_r3, r3 / f"{project_name}_SourceCode_v3.0.zip")
    try:
        zip_r3.unlink(missing_ok=True)
    except Exception:
        pass
    _add("Release_3/" + f"{project_name}_SourceCode_v3.0.zip")
    for name in [f"{project_name}_IT_Report_v3.0.xlsx", f"{project_name}_ST_Report_v3.0.xlsx",
                 f"{project_name}_TestEvidence_v3.0.xlsx", f"{project_name}_UserGuide_v3.0.xlsx",
                 f"{project_name}_DetailDesign_v3.0.xlsx"]:
        _write_minimal_xlsx_to(r3 / name)
        _add("Release_3/" + name)
    rn_content = (
        "Release Note\n"
        "Detail Design (DD), Source code, IT report, ST report, Test evidence, User guide.\n"
    )
    (r3 / "Release_Note_v3.0.txt").write_text(rn_content, encoding="utf-8")
    _add("Release_3/Release_Note_v3.0.txt")

    return created
