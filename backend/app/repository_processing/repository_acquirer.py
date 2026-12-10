from pathlib import Path
from urllib.parse import urlparse
import subprocess

from app.config import (
    REPOSITORY_ALLOWED_SCHEMES,
    REPOSITORY_CLONE_DEPTH
)


class RepositoryAcquirer:

    def __init__(
        self,
        workspace_root: Path,
        allowed_schemes=REPOSITORY_ALLOWED_SCHEMES,
        clone_depth=REPOSITORY_CLONE_DEPTH
    ):
        self.workspace_root = workspace_root
        self.allowed_schemes = allowed_schemes
        self.clone_depth = clone_depth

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

    def _validate_repository_source(self, repository_url):
        local_path = Path(repository_url)

        if local_path.exists():
            return

        parsed_url = urlparse(repository_url)

        scheme = parsed_url.scheme.lower()

        if scheme not in self.allowed_schemes:
            raise ValueError(
                f"Unsupported repository URL scheme: '{scheme}'. "
                f"Allowed schemes: {', '.join(self.allowed_schemes)}"
            )

    def _validate_clone_depth(self):
        if self.clone_depth is None:
            return

        if not isinstance(self.clone_depth, int):
            raise ValueError("Clone depth must be an integer")

        if self.clone_depth < 1:
            raise ValueError(
                "Clone depth must be a positive integer"
            )

    def _build_clone_command(
        self,
        repository_url: str,
        repository_path: Path
    ):
        command = ["git", "clone"]

        if self.clone_depth is not None:
            command.extend(["--depth", str(self.clone_depth)])

        command.extend([repository_url, str(repository_path)])

        return command

    def _clone(
        self,
        repository_url: str,
        repository_path: Path
    ):
        command = self._build_clone_command(
            repository_url,
            repository_path
        )

        result = subprocess.run(
            command,
            capture_output=True,
            text=True
        )

        if result.returncode != 0:
            stderr = result.stderr.strip()

            raise RuntimeError(
                f"Repository clone failed for {repository_url}: "
                f"{stderr[:500]}"
            )

    def acquire(
        self,
        repository_url: str,
        repository_id: int | None = None
    ):
        self._validate_repository_source(repository_url)
        self._validate_clone_depth()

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

        self._clone(
            repository_url,
            repository_path
        )

        return repository_path
