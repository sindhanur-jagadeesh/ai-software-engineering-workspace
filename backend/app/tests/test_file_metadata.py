from pathlib import Path

import pytest

from app.repository_processing.file_metadata import (
    FileMetadata,
    FileMetadataExtractor,
)


def test_file_metadata_stores_file_information():
    metadata = FileMetadata(
        path=Path("C:/workspace/project/main.py"),
        name="main.py",
        extension=".py",
        relative_path=Path("main.py"),
        size=128
    )

    assert metadata.path == Path("C:/workspace/project/main.py")
    assert metadata.name == "main.py"
    assert metadata.extension == ".py"
    assert metadata.relative_path == Path("main.py")
    assert metadata.size == 128


def test_file_metadata_extractor_extracts_metadata(tmp_path):
    repository_path = tmp_path / "repository"
    repository_path.mkdir()

    source_directory = repository_path / "src"
    source_directory.mkdir()

    file_path = source_directory / "main.py"
    file_content = "print('hello')"
    file_path.write_text(
        file_content,
        encoding="utf-8"
    )

    extractor = FileMetadataExtractor()

    metadata = extractor.extract(
        file_path=file_path,
        repository_path=repository_path
    )

    assert metadata.path == file_path
    assert metadata.name == "main.py"
    assert metadata.extension == ".py"
    assert metadata.relative_path == Path("src") / "main.py"
    assert metadata.size == len(file_content.encode("utf-8"))


def test_file_metadata_extractor_raises_for_missing_file(tmp_path):
    repository_path = tmp_path / "repository"
    repository_path.mkdir()

    missing_file = repository_path / "missing.py"

    extractor = FileMetadataExtractor()

    with pytest.raises(FileNotFoundError):
        extractor.extract(
            file_path=missing_file,
            repository_path=repository_path
        )


def test_file_metadata_extractor_raises_for_directory(tmp_path):
    repository_path = tmp_path / "repository"
    repository_path.mkdir()

    directory_path = repository_path / "src"
    directory_path.mkdir()

    extractor = FileMetadataExtractor()

    with pytest.raises(ValueError):
        extractor.extract(
            file_path=directory_path,
            repository_path=repository_path
        )