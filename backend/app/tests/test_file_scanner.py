from pathlib import Path

import pytest

from app.repository_processing.file_scanner import FileScanner


def test_file_scanner_uses_default_excluded_directories():
    scanner = FileScanner()

    assert ".git" in scanner.excluded_directories
    assert "__pycache__" in scanner.excluded_directories
    assert "node_modules" in scanner.excluded_directories
    assert ".venv" in scanner.excluded_directories


def test_file_scanner_accepts_custom_excluded_directories():
    excluded_directories = {
        ".git",
        "custom_directory",
    }

    scanner = FileScanner(
        excluded_directories=excluded_directories
    )

    assert scanner.excluded_directories == excluded_directories


def test_file_scanner_returns_files_and_excludes_directories(tmp_path):
    repository_path = tmp_path / "repository"

    (repository_path / "src").mkdir(parents=True)
    (repository_path / ".git").mkdir()
    (repository_path / "node_modules").mkdir()
    (repository_path / "__pycache__").mkdir()

    (repository_path / "README.md").write_text(
        "# Test Repository",
        encoding="utf-8"
    )

    (repository_path / "src" / "main.py").write_text(
        "print('hello')",
        encoding="utf-8"
    )

    (repository_path / ".git" / "config").write_text(
        "git config",
        encoding="utf-8"
    )

    (repository_path / "node_modules" / "package.js").write_text(
        "module",
        encoding="utf-8"
    )

    (repository_path / "__pycache__" / "cache.pyc").write_bytes(
        b"cache"
    )

    scanner = FileScanner()

    files = scanner.scan(repository_path)

    relative_files = {
        path.relative_to(repository_path)
        for path in files
    }

    assert relative_files == {
        Path("README.md"),
        Path("src/main.py"),
    }


def test_file_scanner_raises_for_missing_repository(tmp_path):
    scanner = FileScanner()

    missing_path = tmp_path / "does_not_exist"

    with pytest.raises(FileNotFoundError):
        scanner.scan(missing_path)


def test_file_scanner_raises_for_file_path(tmp_path):
    scanner = FileScanner()

    file_path = tmp_path / "repository.txt"
    file_path.write_text(
        "not a repository",
        encoding="utf-8"
    )

    with pytest.raises(NotADirectoryError):
        scanner.scan(file_path)