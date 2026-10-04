from pathlib import Path

from app.indexing.code_document import CodeDocument


def test_code_document_stores_code_chunk_information():

    document = CodeDocument(
        file_path=Path("C:/workspace/project/main.py"),
        relative_path="main.py",
        language="Python",
        content="print('Hello')\n",
        start_line=1,
        end_line=1
    )

    assert document.file_path == Path(
        "C:/workspace/project/main.py"
    )

    assert document.relative_path == "main.py"

    assert document.language == "Python"

    assert document.content == "print('Hello')\n"

    assert document.start_line == 1

    assert document.end_line == 1