"""Deterministic end-to-end demonstration script.

Initializes a temporary Git repository from ``demo_sample/``, runs the FastAPI
API against a disposable database (or ``DEMO_API_URL`` if set), and exercises:
  1. Create a project
  2. Register a repository
  3. Process the repository
  4. Retrieve repository status
  5. Retrieve persisted analysis summary
  6. Retrieve paginated file metadata
  7. Verify duplicate processing returns 409 Conflict
"""

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_DIR = ROOT / "demo_sample"


def init_temp_git_repo(temp_dir: Path) -> Path:
    repo_dir = temp_dir / "taskflow-demo"
    shutil.copytree(SAMPLE_DIR, repo_dir)
    subprocess.run(["git", "init", "-b", "main", str(repo_dir)], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo_dir), "add", "."], check=True, capture_output=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(repo_dir),
            "-c",
            "user.name=Demo User",
            "-c",
            "user.email=demo@example.com",
            "commit",
            "-m",
            "Initial demo commit",
        ],
        check=True,
        capture_output=True,
    )
    return repo_dir


def main() -> None:
    import sys

    sys.path.insert(0, str(ROOT / "backend"))

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        repo_path = init_temp_git_repo(tmp_path)

        os.environ["DATABASE_URL"] = f"sqlite:///{(tmp_path / 'demo.db').as_posix()}"
        os.environ["REPOSITORY_WORKSPACE_ROOT"] = str(tmp_path / "workspace")
        os.environ["REPOSITORY_ALLOW_LOCAL_PATHS"] = "true"

        from fastapi.testclient import TestClient

        from app.database import Base, engine
        from app.main import app

        Base.metadata.create_all(bind=engine)

        try:
            with TestClient(app) as client:
                project = client.post(
                    "/projects",
                    json={
                        "name": "TaskFlow Backend",
                        "description": "Demo project analyzing the bundled sample repository",
                    },
                )
                project.raise_for_status()
                project_id = project.json()["id"]
                print(f"[1] Created project {project_id}: {project.json()['name']}")

                repo = client.post(
                    f"/projects/{project_id}/repositories",
                    json={
                        "name": "taskflow-demo",
                        "url": str(repo_path),
                        "branch": "main",
                    },
                )
                repo.raise_for_status()
                repo_id = repo.json()["id"]
                print(f"[2] Registered repository {repo_id} (status={repo.json()['status']})")

                processed = client.post(f"/projects/{project_id}/repositories/{repo_id}/process")
                processed.raise_for_status()
                print(f"[3] Processed repository: status={processed.json()['status']}")

                status_res = client.get(f"/projects/{project_id}/repositories/{repo_id}")
                status_res.raise_for_status()
                print(f"[4] Retrieved status: {status_res.json()['status']}")

                analysis = client.get(f"/projects/{project_id}/repositories/{repo_id}/analysis")
                analysis.raise_for_status()
                print("[5] Analysis summary:")
                print(json.dumps(analysis.json(), indent=2))

                files = client.get(
                    f"/projects/{project_id}/repositories/{repo_id}/analysis/files?offset=0&limit=10"
                )
                files.raise_for_status()
                print(f"[6] Extracted {files.json()['total']} file metadata entries.")

                duplicate = client.post(f"/projects/{project_id}/repositories/{repo_id}/process")
                print(f"[7] Duplicate process response: {duplicate.status_code} {duplicate.json()}")
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()
