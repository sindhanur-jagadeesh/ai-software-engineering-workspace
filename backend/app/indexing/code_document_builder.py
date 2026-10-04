from app.indexing.code_document import CodeDocument


class CodeDocumentBuilder:

    def build(
        self,
        chunk,
        relative_path: str,
        language: str
    ) -> CodeDocument:

        return CodeDocument(
            file_path=chunk.file_path,
            relative_path=relative_path,
            language=language,
            content=chunk.content,
            start_line=chunk.start_line,
            end_line=chunk.end_line
        )