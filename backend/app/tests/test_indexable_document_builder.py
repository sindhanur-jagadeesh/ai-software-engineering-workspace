from pathlib import Path

from app.indexing.code_document import CodeDocument
from app.indexing.indexable_document_builder import (
    IndexableDocumentBuilder
)


def test_indexable_document_builder():
    document = CodeDocument(
        file_path=Path("main.py"),
        relative_path="main.py",
        language="Python",
        content="print('hello')\n",
        start_line=1,
        end_line=1
    )

    builder = IndexableDocumentBuilder()

    result = builder.build(document)

    assert result.document_id == "main.py:1-1"
    assert result.content == "print('hello')\n"
    assert result.relative_path == "main.py"
    assert result.language == "Python"
    assert result.start_line == 1
    assert result.end_line == 1


def test_indexable_document_builder_creates_unique_document_ids():
    builder = IndexableDocumentBuilder()

    first_document = CodeDocument(
        file_path=Path("main.py"),
        relative_path="main.py",
        language="Python",
        content="print('first')\n",
        start_line=1,
        end_line=10
    )

    second_document = CodeDocument(
        file_path=Path("main.py"),
        relative_path="main.py",
        language="Python",
        content="print('second')\n",
        start_line=11,
        end_line=20
    )

    first_result = builder.build(first_document)
    second_result = builder.build(second_document)

    assert first_result.document_id != second_result.document_id


def test_indexable_document_builder_creates_unique_ids_for_different_files():
    builder = IndexableDocumentBuilder()

    first_document = CodeDocument(
        file_path=Path("main.py"),
        relative_path="main.py",
        language="Python",
        content="print('hello')\n",
        start_line=1,
        end_line=10
    )

    second_document = CodeDocument(
        file_path=Path("utils.py"),
        relative_path="utils.py",
        language="Python",
        content="print('world')\n",
        start_line=1,
        end_line=10
    )

    first_result = builder.build(first_document)
    second_result = builder.build(second_document)

    assert first_result.document_id != second_result.document_id




import pytest


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("relative_path", ""),
        ("language", ""),
        ("content", ""),
    ],
)
def test_indexable_document_builder_rejects_empty_required_fields(
    field,
    value
):
    document_data = {
        "file_path": Path("main.py"),
        "relative_path": "main.py",
        "language": "Python",
        "content": "print('hello')\n",
        "start_line": 1,
        "end_line": 1,
    }

    document_data[field] = value
    document = CodeDocument(**document_data)

    builder = IndexableDocumentBuilder()

    with pytest.raises(ValueError):
        builder.build(document)


@pytest.mark.parametrize(
    ("start_line", "end_line"),
    [
        (0, 1),
        (-1, 1),
        (5, 4),
    ],
)
def test_indexable_document_builder_rejects_invalid_line_ranges(
    start_line,
    end_line
):
    document = CodeDocument(
        file_path=Path("main.py"),
        relative_path="main.py",
        language="Python",
        content="print('hello')\n",
        start_line=start_line,
        end_line=end_line,
    )

    builder = IndexableDocumentBuilder()

    with pytest.raises(ValueError):
        builder.build(document)
