from pathlib import Path


class FileScanner:

    def __init__(self, excluded_directories=None):
        self.excluded_directories = excluded_directories or {
            ".git",
            "__pycache__",
            "node_modules",
            ".venv",
            "venv",
            "build",
            "dist",
        }

    def scan(self, repository_path: Path):
        if not repository_path.exists():
            raise FileNotFoundError(
                f"Repository path does not exist: {repository_path}"
            )

        if not repository_path.is_dir():
            raise NotADirectoryError(
                f"Repository path is not a directory: {repository_path}"
            )

        files = []

        for path in repository_path.rglob("*"):
            if not path.is_file():
                continue

            relative_parts = path.relative_to(
                repository_path
            ).parts

            if any(
                directory in self.excluded_directories
                for directory in relative_parts[:-1]
            ):
                continue

            files.append(path)

        return sorted(files)