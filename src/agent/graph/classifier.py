"""
Classify files into categories (DD, Source, IT/ST, User Guide, Release Note) for validation.
"""
from typing import Dict, List

from agent.sharepoint.models import FileMetadata
from agent.validation.common import Category


def _is_dd(name: str) -> bool:
    n = name.lower()
    return (
        ("dd" in n and "design" in n and "db" not in n and "api" not in n)
        or ("detaildesign" in n and "db" not in n and "api" not in n)  # {project}_DetailDesign_{version}.xlsx
        or "dbdesign" in n
        or "db design" in n
        or "database design" in n
        or "apidesign" in n
        or "api design" in n
    )


def _is_source(name: str) -> bool:
    return name.lower().endswith(".zip")  # {project}_SourceCode_{version}.zip


def _is_it_st(name: str) -> bool:
    n = name.lower()
    return (
        ("it" in n and ("report" in n or "bao cao" in n))
        or "it_report" in n
        or "st report" in n
        or "st_report" in n
        or "system test" in n
        or "test evidence" in n
        or "testevidence" in n
    )


def _is_user_guide(name: str) -> bool:
    n = name.lower()
    return (
        "user guide" in n
        or "userguide" in n
        or "huong dan" in n
        or "tài liệu hướng dẫn" in n
        or "tai lieu huong dan" in n
    )


def _is_release_note(name: str) -> bool:
    n = name.lower()
    return "release note" in n or "release_note" in n


def classify_files(files: List[FileMetadata]) -> Dict[Category, List[FileMetadata]]:
    """Group files by category. A file may match multiple categories; we assign first match."""
    files = files or []
    result: Dict[Category, List[FileMetadata]] = {
        Category.DD: [],
        Category.SOURCE: [],
        Category.IT_ST: [],
        Category.USER_GUIDE: [],
        Category.RELEASE_NOTE: [],
    }
    for f in files:
        if f is None:
            continue
        name = getattr(f, "name", None) or ""
        if _is_release_note(name):
            result[Category.RELEASE_NOTE].append(f)
        elif _is_dd(name):
            result[Category.DD].append(f)
        elif _is_source(name):
            result[Category.SOURCE].append(f)
        elif _is_it_st(name):
            result[Category.IT_ST].append(f)
        elif _is_user_guide(name):
            result[Category.USER_GUIDE].append(f)
    return result
