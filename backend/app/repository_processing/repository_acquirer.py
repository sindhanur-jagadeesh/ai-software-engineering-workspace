from pathlib import Path
from urllib.parse import urlparse
import subprocess


class RepositoryAcquirer:

    def __init__(self, workspace_root: Path):
        self.workspace_root = workspace_root

    def _validate_repository_id(self, repository_id):
        if not isinstance(repository_id, int):
            raise ValueError("Repository ID must be an integer")

        if repository_id < 1:
            raise ValueError(
                "Repository ID must be a positive integer"
            )

    def _assert_within_workspace(self, repository_path):
        workspace_root = self.workspace_root.resolve()
        resolved_path = repository_path.resolve()

        if resolved_path != workspace_root and (
            workspace_root not in resolved_path.parents
        ):
            raise ValueError(
                "Repository destination escapes the workspace root"
            )

    def acquire(
        self,
        repository_url: str,
        repository_id: int | None = None
    ):
        if repository_id is not None:
            self._validate_repository_id(repository_id)
            repository_path = self.workspace_root / str(repository_id)
        else:
            parsed_url = urlparse(repository_url)

            repository_name = Path(parsed_url.path).stem

            if not repository_name:
                raise ValueError("Invalid repository URL")

            repository_path = self.workspace_root / repository_name

        self._assert_within_workspace(repository_path)

        if repository_path.exists():
            raise FileExistsError(
                f"Repository destination already exists: {repository_path}"
            )

        self.workspace_root.mkdir(
            parents=True,
            exist_ok=True
        )

        subprocess.run(
            [
                "git",
                "clone",
                repository_url,
                str(repository_path)
            ],
            check=True
        )

        return repository_path
