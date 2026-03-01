"""Quick test: parse input and run workflow (demo mode, no SharePoint)."""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ.setdefault("DEMO", "1")

from agent.llm.parsers import parse_input_to_spec
from agent.graph.workflow import run_pqa_check

INPUT = """
Tên dự án: DEMO
Thời gian thực hiện: 01/01/2026 – 12/06/2026
MỐC RELEASE
Release 1 – DD
Ngày release: 02/03/2026
Sản phẩm bàn giao: Detail Design (DD)
"""

def main():
    spec = parse_input_to_spec(INPUT)
    print("Project:", spec.project_name)
    print("Releases:", len(spec.releases))
    if spec.releases:
        print("First release date:", spec.releases[0].release_date)
    report = run_pqa_check(INPUT)
    print("Overall:", report.overall_status)
    print("Category results:", [(c.category, c.status) for c in report.category_results])
    print("Violations count:", len(report.violations))

if __name__ == "__main__":
    main()
