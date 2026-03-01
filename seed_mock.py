#!/usr/bin/env python
"""
Chạy script này để tạo mock thư mục và file cho DEMOPROJECT (3 release).
Chạy từ thư mục gốc project (cùng cấp với src/).

Cách chạy:
  python seed_mock.py

Hoặc với project khác:
  python seed_mock.py DEMOPROJ
"""
import sys
import os

# Đảm bảo src trong path
_script_dir = os.path.dirname(os.path.abspath(__file__))
if _script_dir not in sys.path:
    sys.path.insert(0, _script_dir)

def main():
    project = sys.argv[1] if len(sys.argv) > 1 else "DEMOPROJECT"
    from agent.sharepoint.mock_client import seed_mock_uploads_for_project, _MOCK_UPLOADS_DIR

    print(f"Đang tạo mock files cho {project}...")
    print(f"Thư mục đích: {_MOCK_UPLOADS_DIR}")
    created = seed_mock_uploads_for_project(project)
    print(f"Đã tạo {len(created)} file:")
    for p in created:
        print(f"  - {p}")
    print("\nXong! Mở Mock SharePoint (localhost:8000/mock-sharepoint) và điều hướng đến", project)

if __name__ == "__main__":
    main()
