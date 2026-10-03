from pathlib import Path

from app.repository_processing.repository_processor import (
    RepositoryProcessor
)


def test_process_repository_extracts_file_metadata_and_python_structure(
    tmp_path,
    monkeypatch
):

    repository_path = tmp_path / "sample-repository"

    repository_path.mkdir()

    python_file = repository_path / "main.py"

    python_file.write_text(
        "import os\n"
        "\n"
        "class User:\n"
        "    pass\n"
        "\n"
        "def hello(name):\n"
        "    return f'Hello {name}'\n",
        encoding="utf-8"
    )

    readme_file = repository_path / "README.md"

    readme_file.write_text(
        "# Sample Repository\n",
        encoding="utf-8"
    )

    processor = RepositoryProcessor(
        workspace_root=tmp_path
    )

    monkeypatch.setattr(
        processor.repository_acquirer,
        "acquire",
        lambda repository_url: repository_path
    )

    result = processor.process_repository(
        "https://github.com/example/sample-repository.git"
    )

    assert result["repository_path"] == repository_path

    assert len(result["files"]) == 2

    python_file_data = next(
        file_data
        for file_data in result["files"]
        if file_data["metadata"].name == "main.py"
    )

    readme_file_data = next(
        file_data
        for file_data in result["files"]
        if file_data["metadata"].name == "README.md"
    )

    assert python_file_data["language"] == "Python"

    assert len(
        python_file_data["functions"]
    ) == 1

    assert python_file_data["functions"][0].name == "hello"

    assert len(
        python_file_data["classes"]
    ) == 1

    assert python_file_data["classes"][0].name == "User"

    assert len(
        python_file_data["imports"]
    ) == 1

    assert readme_file_data["language"] == "Unknown"

    assert "functions" not in readme_file_data

    assert "classes" not in readme_file_data

    assert "imports" not in readme_file_data


def test_process_repository_extracts_multiple_python_files(
    tmp_path,
    monkeypatch
):

    repository_path = tmp_path / "sample-repository"

    repository_path.mkdir()

    main_file = repository_path / "main.py"

    main_file.write_text(
        "def main():\n"
        "    return 'main'\n",
        encoding="utf-8"
    )

    utils_file = repository_path / "utils.py"

    utils_file.write_text(
        "def add(a, b):\n"
        "    return a + b\n",
        encoding="utf-8"
    )

    processor = RepositoryProcessor(
        workspace_root=tmp_path
    )

    monkeypatch.setattr(
        processor.repository_acquirer,
        "acquire",
        lambda repository_url: repository_path
    )

    result = processor.process_repository(
        "https://github.com/example/sample-repository.git"
    )

    assert len(result["files"]) == 2

    main_file_data = next(
        file_data
        for file_data in result["files"]
        if file_data["metadata"].name == "main.py"
    )

    utils_file_data = next(
        file_data
        for file_data in result["files"]
        if file_data["metadata"].name == "utils.py"
    )

    assert main_file_data["language"] == "Python"

    assert utils_file_data["language"] == "Python"

    assert len(
        main_file_data["functions"]
    ) == 1

    assert main_file_data["functions"][0].name == "main"

    assert len(
        utils_file_data["functions"]
    ) == 1

    assert utils_file_data["functions"][0].name == "add"