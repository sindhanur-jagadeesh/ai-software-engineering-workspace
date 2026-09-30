from pathlib import Path
from urllib.parse import urlparse
import subprocess


class RepositoryAcquirer:

    def __init__(self, workspace_root: Path):
        self.workspace_root = workspace_root

    def acquire(self, repository_url: str):
        parsed_url = urlparse(repository_url)

        repository_name = Path(parsed_url.path).stem

        if not repository_name:
            raise ValueError("Invalid repository URL")

        repository_path = self.workspace_root / repository_name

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