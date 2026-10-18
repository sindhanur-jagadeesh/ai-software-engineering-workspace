
from app.indexing.indexable_document import IndexableDocument


class IndexableDocumentCollectionValidator:

    def validate(
        self,
        documents: list[IndexableDocument]
    ) -> None:
        seen_document_ids = set()

        for document in documents:
            if document.document_id in seen_document_ids:
                raise ValueError(
                    f"Found duplicate document ID: "
                    f"{document.document_id}"
                )

            seen_document_ids.add(document.document_id)
