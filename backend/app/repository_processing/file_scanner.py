from pathlib import Path

from app.config import MAX_FILE_COUNT, MAX_FILE_SIZE_BYTES, MAX_TOTAL_REPO_BYTES

DEFAULT_EXCLUDED_DIRECTORIES = frozenset(
    {
        ".git",
        "__pycache__",
        "node_modules",
        ".venv",
        "venv",
        "env",
        "build",
        "dist",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".tox",
        ".next",
        "coverage",
        "htmlcov",
    }
)

SENSITIVE_FILENAMES = frozenset(
    {
        ".env",
        "id_rsa",
        "id_dsa",
        "id_ecdsa",
        "id_ed25519",
        "credentials.json",
        "secrets.json",
        ".npmrc",
        ".pypirc",
        ".netrc",
    }
)

SENSITIVE_EXTENSIONS = frozenset(
    {
        ".pem",
        ".key",
        ".p12",
        ".pfx",
        ".jks",
        ".kdbx",
        ".ppk",
        ".keystore",
    }
)


def is_sensitive_filename(name: str) -> bool:
    lower = name.lower()
    if lower == ".env.example":
        return False
    if lower in SENSITIVE_FILENAMES:
        return True
    if lower.startswith(".env."):
        return True
    return any(lower.endswith(ext) for ext in SENSITIVE_EXTENSIONS)


class FileScanner:
    def __init__(
        self,
        excluded_directories: set[str] | frozenset[str] | None = None,
        max_file_size_bytes: int | None = MAX_FILE_SIZE_BYTES,
        max_file_count: int | None = MAX_FILE_COUNT,
        max_total_bytes: int | None = MAX_TOTAL_REPO_BYTES,
    ):
        self.excluded_directories = (
            excluded_directories
            if excluded_directories is not None
            else set(DEFAULT_EXCLUDED_DIRECTORIES)
        )
        self.max_file_size_bytes = max_file_size_bytes
        self.max_file_count = max_file_count
        self.max_total_bytes = max_total_bytes

    def _has_symlink_component(self, path: Path, repository_root: Path) -> bool:
        if path.is_symlink():
            return True
        current = path.parent
        while current != repository_root and repository_root in current.parents:
            if current.is_symlink():
                return True
            current = current.parent
        return False

    def scan_with_stats(self, repository_path: Path) -> tuple[list[Path], list[dict]]:
        if not repository_path.exists():
            raise FileNotFoundError(f"Repository path does not exist: {repository_path}")

        if not repository_path.is_dir():
            raise NotADirectoryError(f"Repository path is not a directory: {repository_path}")

        repo_root = repository_path.resolve()
        files: list[Path] = []
        skipped: list[dict] = []
        total_bytes = 0

        for path in sorted(repository_path.rglob("*")):
            if self._has_symlink_component(path, repository_path):
                skipped.append(
                    {"path": str(path.relative_to(repository_path)), "reason": "symlink"}
                )
                continue

            if not path.is_file():
                continue

            relative = path.relative_to(repository_path)
            relative_parts = relative.parts

            if any(directory in self.excluded_directories for directory in relative_parts[:-1]):
                continue

            resolved_file = path.resolve()
            if repo_root not in resolved_file.parents:
                skipped.append({"path": relative.as_posix(), "reason": "escapes_workspace"})
                continue

            if is_sensitive_filename(path.name):
                skipped.append({"path": relative.as_posix(), "reason": "sensitive_file"})
                continue

            try:
                file_size = path.stat().st_size
            except OSError:
                skipped.append({"path": relative.as_posix(), "reason": "stat_error"})
                continue

            if self.max_file_size_bytes is not None and file_size > self.max_file_size_bytes:
                skipped.append({"path": relative.as_posix(), "reason": "exceeds_max_file_size"})
                continue

            if self.max_file_count is not None and len(files) >= self.max_file_count:
                skipped.append({"path": relative.as_posix(), "reason": "exceeds_max_file_count"})
                continue

            if self.max_total_bytes is not None and total_bytes + file_size > self.max_total_bytes:
                skipped.append({"path": relative.as_posix(), "reason": "exceeds_max_repo_size"})
                continue

            total_bytes += file_size
            files.append(path)

        return files, skipped

    def scan(self, repository_path: Path) -> list[Path]:
        files, _ = self.scan_with_stats(repository_path)
        return files
