from pathlib import Path

import pytest

from app.repository_processing.file_content import FileContentReader


def test_read_file_content(tmp_path):
    file_path = tmp_path / "main.py"

    file_path.write_text(
        "def hello():\n"
        "    return 'Hello'\n",
        encoding="utf-8"
    )

    reader = FileContentReader()

    content = reader.read(file_path)

    assert content == (
        "def hello():\n"
        "    return 'Hello'\n"
    )


def test_read_empty_file(tmp_path):
    file_path = tmp_path / "empty.txt"

    file_path.write_text(
        "",
        encoding="utf-8"
    )

    reader = FileContentReader()

    content = reader.read(file_path)

    assert content == ""


def test_read_file_raises_error_when_file_does_not_exist(
    tmp_path
):
    file_path = tmp_path / "missing.py"

    reader = FileContentReader()

    with pytest.raises(FileNotFoundError):
        reader.read(file_path)


def test_read_raises_error_when_path_is_directory(
    tmp_path
):
    directory_path = tmp_path / "folder"

    directory_path.mkdir()

    reader = FileContentReader()

    with pytest.raises(ValueError):
        reader.read(directory_path)