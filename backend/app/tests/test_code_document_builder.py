from pathlib import Path

from app.indexing.code_document_builder import CodeDocumentBuilder


def test_code_document_builder_builds_document_from_chunk():

    class TestChunk:
        file_path = Path("C:/workspace/project/main.py")
        content = "print('Hello')\n"
        start_line = 1
        end_line = 1

    builder = CodeDocumentBuilder()

    document = builder.build(
        chunk=TestChunk(),
        relative_path="main.py",
        language="Python"
    )

    assert document.file_path == Path(
        "C:/workspace/project/main.py"
    )

    assert document.relative_path == "main.py"

    assert document.language == "Python"

    assert document.content == "print('Hello')\n"

    assert document.start_line == 1

    assert document.end_line == 1