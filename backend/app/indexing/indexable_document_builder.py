from app.indexing.code_document import CodeDocument
from app.indexing.indexable_document import IndexableDocument


class IndexableDocumentBuilder:

    def build(
        self,
        document: CodeDocument
    ) -> IndexableDocument:

        if not document.relative_path.strip():
            raise ValueError("Document relative path cannot be empty")

        if not document.language.strip():
            raise ValueError("Document language cannot be empty")

        if not document.content.strip():
            raise ValueError("Document content cannot be empty")

        if document.start_line < 1:
            raise ValueError("Document start line must be at least 1")

        if document.end_line < document.start_line:
            raise ValueError(
                "Document end line cannot be before start line"
            )

        document_id = (
            f"{document.relative_path}:"
            f"{document.start_line}-"
            f"{document.end_line}"
        )

        if not document_id.strip():
            raise ValueError("Document ID cannot be empty")

        return IndexableDocument(
            document_id=document_id,
            content=document.content,
            relative_path=document.relative_path,
            language=document.language,
            start_line=document.start_line,
            end_line=document.end_line
        )
