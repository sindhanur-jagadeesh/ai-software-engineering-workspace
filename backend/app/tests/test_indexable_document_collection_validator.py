
import pytest

from app.indexing.indexable_document import IndexableDocument
from app.indexing.indexable_document_collection_validator import (
    IndexableDocumentCollectionValidator
)


def make_document(document_id, relative_path):
    return IndexableDocument(
        document_id=document_id,
        content="print('hello')",
        relative_path=relative_path,
        language="Python",
        start_line=1,
        end_line=1,
    )


def test_validator_accepts_unique_document_ids():
    documents = [
        make_document("main.py:1-1", "main.py"),
        make_document("utils.py:1-1", "utils.py"),
    ]

    validator = IndexableDocumentCollectionValidator()

    validator.validate(documents)


def test_validator_rejects_duplicate_document_ids():
    documents = [
        make_document("main.py:1-1", "main.py"),
        make_document("main.py:1-1", "main.py"),
    ]

    validator = IndexableDocumentCollectionValidator()

    with pytest.raises(ValueError, match="duplicate"):
        validator.validate(documents)


def test_validator_accepts_empty_collection():
    validator = IndexableDocumentCollectionValidator()

    validator.validate([])
