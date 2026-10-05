from app.indexing.code_document import CodeDocument
from app.indexing.indexable_document import IndexableDocument


class IndexableDocumentBuilder:

    def build(
        self,
        document: CodeDocument
    ) -> IndexableDocument:

        document_id = (
            f"{document.relative_path}:"
            f"{document.start_line}-"
            f"{document.end_line}"
        )

        return IndexableDocument(
            document_id=document_id,
            content=document.content,
            relative_path=document.relative_path,
            language=document.language,
            start_line=document.start_line,
            end_line=document.end_line
        )