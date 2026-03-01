"""
Global project statistics from audit log.
Uses existing ValidationLog (SQLite) as data source.
"""
import logging
from typing import Any, Dict, List

from agent.release_alert.database import get_db_session
from agent.release_alert.models import ValidationLog

logger = logging.getLogger(__name__)


def get_global_statistics() -> Dict[str, Any]:
    """
    Calculate global statistics from audit log.
    Returns:
        - total_projects: number of distinct projects
        - total_releases: number of distinct (project, release) pairs
        - total_validation_runs: total number of validation runs
        - total_fail_count: number of runs with status FAIL
        - global_fail_rate: total_fail_count / total_validation_runs * 100
        - by_project: list of {project_name, total_releases, total_runs, fail_count, fail_rate}
          sorted by fail_rate descending
    """
    try:
        with get_db_session() as session:
            rows = session.query(ValidationLog).all()
            if not rows:
                return {
                    "total_projects": 0,
                    "total_releases": 0,
                    "total_validation_runs": 0,
                    "total_fail_count": 0,
                    "global_fail_rate": 0.0,
                    "by_project": [],
                }

            projects: Dict[str, Dict[str, Any]] = {}
            total_fail_count = 0

            for r in rows:
                pn = r.project_name or "Unknown"
                rn = r.release_name or "Release"
                is_fail = (r.status or "").upper() == "FAIL"

                if pn not in projects:
                    projects[pn] = {
                        "project_name": pn,
                        "releases": set(),
                        "total_runs": 0,
                        "fail_count": 0,
                    }
                proj = projects[pn]
                proj["releases"].add(rn)
                proj["total_runs"] += 1
                if is_fail:
                    proj["fail_count"] += 1
                    total_fail_count += 1

            total_projects = len(projects)
            total_releases = sum(len(p["releases"]) for p in projects.values())
            total_runs = len(rows)
            global_fail_rate = round((total_fail_count / total_runs * 100), 1) if total_runs else 0.0

            by_project: List[Dict[str, Any]] = []
            for p in projects.values():
                project_name = p["project_name"]
                total_r = len(p["releases"])
                runs = p["total_runs"]
                fail_count = p["fail_count"]
                fail_rate = round((fail_count / runs * 100), 1) if runs else 0.0
                by_project.append({
                    "project_name": project_name,
                    "total_releases": total_r,
                    "total_runs": runs,
                    "fail_count": fail_count,
                    "fail_rate": fail_rate,
                })

            by_project.sort(key=lambda x: x["fail_rate"], reverse=True)

            return {
                "total_projects": total_projects,
                "total_releases": total_releases,
                "total_validation_runs": total_runs,
                "total_fail_count": total_fail_count,
                "global_fail_rate": global_fail_rate,
                "by_project": by_project,
            }
    except Exception as e:
        logger.exception("Failed to get global statistics: %s", e)
        return {
            "total_projects": 0,
            "total_releases": 0,
            "total_validation_runs": 0,
            "total_fail_count": 0,
            "global_fail_rate": 0.0,
            "by_project": [],
        }
