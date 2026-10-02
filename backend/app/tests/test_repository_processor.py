from pathlib import Path

from app.repository_processing.repository_processor import RepositoryProcessor


def test_process_repository(tmp_path):
    repository_path = tmp_path / "test-repo"
    repository_path.mkdir()

    python_file = repository_path / "main.py"
    python_file.write_text(
        "import os\n"
        "\n"
        "class User:\n"
        "    pass\n"
        "\n"
        "def hello():\n"
        "    return 'hello'\n",
        encoding="utf-8"
    )

    readme_file = repository_path / "README.md"
    readme_file.write_text(
        "# Test Repository\n",
        encoding="utf-8"
    )

    processor = RepositoryProcessor(
        workspace_root=tmp_path
    )

    processor.repository_acquirer.acquire = (
        lambda url: repository_path
    )

    result = processor.process_repository(
        "https://github.com/example/test-repo.git"
    )

    assert result["repository_path"] == repository_path

    assert len(result["files"]) == 2

    python_result = next(
        file for file in result["files"]
        if file["metadata"].name == "main.py"
    )

    readme_result = next(
        file for file in result["files"]
        if file["metadata"].name == "README.md"
    )

    assert len(python_result["functions"]) == 1
    assert python_result["functions"][0].name == "hello"

    assert len(python_result["classes"]) == 1
    assert python_result["classes"][0].name == "User"

    assert len(python_result["imports"]) == 1

    assert "functions" not in readme_result
    assert "classes" not in readme_result
    assert "imports" not in readme_result


def test_process_repository_with_multiple_python_files(tmp_path):
    repository_path = tmp_path / "test-repo"
    repository_path.mkdir()

    first_file = repository_path / "main.py"
    first_file.write_text(
        "def hello():\n"
        "    return 'hello'\n",
        encoding="utf-8"
    )

    second_file = repository_path / "utils.py"
    second_file.write_text(
        "def add(a, b):\n"
        "    return a + b\n"
        "\n"
        "def subtract(a, b):\n"
        "    return a - b\n",
        encoding="utf-8"
    )

    processor = RepositoryProcessor(
        workspace_root=tmp_path
    )

    processor.repository_acquirer.acquire = (
        lambda url: repository_path
    )

    result = processor.process_repository(
        "https://github.com/example/test-repo.git"
    )

    assert len(result["files"]) == 2

    main_result = next(
        file for file in result["files"]
        if file["metadata"].name == "main.py"
    )

    utils_result = next(
        file for file in result["files"]
        if file["metadata"].name == "utils.py"
    )

    assert len(main_result["functions"]) == 1
    assert main_result["functions"][0].name == "hello"

    assert len(utils_result["functions"]) == 2

    function_names = [
        function.name
        for function in utils_result["functions"]
    ]

    assert "add" in function_names
    assert "subtract" in function_names