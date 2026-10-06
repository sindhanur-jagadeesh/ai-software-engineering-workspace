from pathlib import Path

from app.repository_processing.repository_processor import (
    RepositoryProcessor
)


def test_process_repository_extracts_file_metadata_language_content_chunks_and_python_structure(
    tmp_path,
    monkeypatch
):

    repository_path = tmp_path / "sample-repository"

    repository_path.mkdir()

    python_file = repository_path / "main.py"

    python_content = (
        "import os\n"
        "\n"
        "class User:\n"
        "    pass\n"
        "\n"
        "def hello(name):\n"
        "    return f'Hello {name}'\n"
    )

    python_file.write_text(
        python_content,
        encoding="utf-8"
    )

    readme_file = repository_path / "README.md"

    readme_content = (
        "# Sample Repository\n"
        "\n"
        "This is a sample repository.\n"
    )

    readme_file.write_text(
        readme_content,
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

    assert python_file_data["content"] == python_content

    assert len(
        python_file_data["chunks"]
    ) == 1

    assert python_file_data["chunks"][0].file_path == python_file

    assert python_file_data["chunks"][0].content == python_content

    assert python_file_data["chunks"][0].start_line == 1

    assert python_file_data["chunks"][0].end_line == 7


    assert len(
        python_file_data["documents"]
    ) == 1

    python_document = python_file_data["documents"][0]

    assert len(
        python_file_data["indexable_documents"]
    ) == 1

    indexable_document = (
        python_file_data["indexable_documents"][0]
    )

    assert indexable_document.document_id == "main.py:1-7"

    assert indexable_document.content == python_content

    assert indexable_document.relative_path == "main.py"

    assert indexable_document.language == "Python"

    assert indexable_document.start_line == 1

    assert indexable_document.end_line == 7

    assert python_document.file_path == python_file

    assert python_document.relative_path == "main.py"

    assert python_document.language == "Python"

    assert python_document.content == python_content

    assert python_document.start_line == 1

    assert python_document.end_line == 7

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

    assert readme_file_data["content"] == readme_content

    assert len(
        readme_file_data["chunks"]
    ) == 1

    assert readme_file_data["chunks"][0].file_path == readme_file

    assert readme_file_data["chunks"][0].content == readme_content

    assert readme_file_data["chunks"][0].start_line == 1

    assert readme_file_data["chunks"][0].end_line == 3

    assert len(
        readme_file_data["documents"]
    ) == 1

    readme_document = readme_file_data["documents"][0]

    assert readme_document.file_path == readme_file

    assert readme_document.relative_path == "README.md"

    assert readme_document.language == "Unknown"

    assert readme_document.content == readme_content

    assert readme_document.start_line == 1

    assert readme_document.end_line == 3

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

    main_content = (
        "def main():\n"
        "    return 'main'\n"
    )

    main_file.write_text(
        main_content,
        encoding="utf-8"
    )

    utils_file = repository_path / "utils.py"

    utils_content = (
        "def add(a, b):\n"
        "    return a + b\n"
    )

    utils_file.write_text(
        utils_content,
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

    assert main_file_data["content"] == main_content

    assert len(
        main_file_data["chunks"]
    ) == 1

    assert main_file_data["chunks"][0].content == main_content

    assert main_file_data["chunks"][0].start_line == 1

    assert main_file_data["chunks"][0].end_line == 2

    assert utils_file_data["language"] == "Python"

    assert utils_file_data["content"] == utils_content

    assert len(
        utils_file_data["chunks"]
    ) == 1

    assert utils_file_data["chunks"][0].content == utils_content

    assert utils_file_data["chunks"][0].start_line == 1

    assert utils_file_data["chunks"][0].end_line == 2

    assert len(
        main_file_data["documents"]
    ) == 1

    main_document = main_file_data["documents"][0]

    assert main_document.file_path == main_file

    assert main_document.relative_path == "main.py"

    assert main_document.language == "Python"

    assert main_document.content == main_content

    assert main_document.start_line == 1

    assert main_document.end_line == 2


    assert len(
        utils_file_data["documents"]
    ) == 1

    utils_document = utils_file_data["documents"][0]

    assert utils_document.file_path == utils_file

    assert utils_document.relative_path == "utils.py"

    assert utils_document.language == "Python"

    assert utils_document.content == utils_content

    assert utils_document.start_line == 1

    assert utils_document.end_line == 2

    assert len(
        main_file_data["functions"]
    ) == 1

    assert main_file_data["functions"][0].name == "main"

    assert len(
        utils_file_data["functions"]
    ) == 1

    assert utils_file_data["functions"][0].name == "add"



def test_process_repository_creates_indexable_documents_for_multiple_chunks(
    tmp_path
):
    repository_path = tmp_path / "sample-repository"
    repository_path.mkdir()

    python_file = repository_path / "main.py"

    python_content = "\n".join(
        f"print({number})"
        for number in range(1, 121)
    )

    python_file.write_text(
        python_content
    )

    processor = RepositoryProcessor(
        workspace_root=tmp_path / "workspace"
    )

    processor.repository_acquirer.acquire = (
        lambda repository_url: repository_path
    )

    result = processor.process_repository(
        "https://github.com/example/sample-repository.git"
    )

    file_data = result["files"][0]

    indexable_documents = (
        file_data["indexable_documents"]
    )

    assert len(indexable_documents) == 3

    assert indexable_documents[0].content == (
        "\n".join(
            f"print({number})"
            for number in range(1, 51)
        )
        + "\n"
    )

    assert indexable_documents[1].content == (
        "\n".join(
            f"print({number})"
            for number in range(51, 101)
        )
        + "\n"
    )

    assert indexable_documents[2].content == (
        "\n".join(
            f"print({number})"
            for number in range(101, 121)
        )
    )

    assert indexable_documents[0].document_id == (
        "main.py:1-50"
    )

    assert indexable_documents[1].document_id == (
        "main.py:51-100"
    )

    assert indexable_documents[2].document_id == (
        "main.py:101-120"
    )


def test_process_repository_returns_repository_level_indexable_documents(
    tmp_path
):
    repository_path = tmp_path / "sample-repository"
    repository_path.mkdir()

    main_file = repository_path / "main.py"

    main_file.write_text(
        "print('main')\n",
        encoding="utf-8"
    )

    utils_file = repository_path / "utils.py"

    utils_file.write_text(
        "print('utils')\n",
        encoding="utf-8"
    )

    processor = RepositoryProcessor(
        workspace_root=tmp_path / "workspace"
    )

    processor.repository_acquirer.acquire = (
        lambda repository_url: repository_path
    )

    result = processor.process_repository(
        "https://github.com/example/sample-repository.git"
    )

    assert len(
        result["indexable_documents"]
    ) == 2

    assert {
        document.document_id
        for document in result["indexable_documents"]
    } == {
        "main.py:1-1",
        "utils.py:1-1"
    }