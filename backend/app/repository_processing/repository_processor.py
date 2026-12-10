from app.repository_processing.repository_acquirer import RepositoryAcquirer
from app.repository_processing.file_scanner import FileScanner
from app.repository_processing.file_metadata import FileMetadataExtractor
from app.repository_processing.file_content import FileContentReader
from app.repository_processing.code_parser import CodeParser
from app.repository_processing.code_structure import CodeStructureExtractor
from app.repository_processing.language_detector import LanguageDetector
from app.repository_processing.repository_structure import (
    RepositoryStructureExtractor
)
from app.repository_processing.code_chunker import CodeChunker
from app.indexing.code_document_builder import CodeDocumentBuilder
from app.indexing.indexable_document_builder import (
    IndexableDocumentBuilder
)
from app.indexing.indexable_document_collection_validator import (
    IndexableDocumentCollectionValidator
)

class RepositoryProcessor:

    def __init__(
        self,
        workspace_root,
        repository_id: int | None = None
    ):
        self.repository_id = repository_id

        self.repository_acquirer = RepositoryAcquirer(
            workspace_root
        )

        self.file_scanner = FileScanner()

        self.file_metadata_extractor = FileMetadataExtractor()

        self.file_content_reader = FileContentReader()

        self.code_parser = CodeParser()

        self.code_structure_extractor = CodeStructureExtractor()

        self.language_detector = LanguageDetector()

        self.repository_structure_extractor = (
            RepositoryStructureExtractor()
        )

        self.code_chunker = CodeChunker()

        self.code_document_builder = CodeDocumentBuilder()

        self.indexable_document_builder = IndexableDocumentBuilder()

        self.indexable_document_collection_validator = (
            IndexableDocumentCollectionValidator()
        )

    def process_repository(self, repository_url: str):

        if self.repository_id is None:
            repository_path = self.repository_acquirer.acquire(
                repository_url
            )
        else:
            repository_path = self.repository_acquirer.acquire(
                repository_url,
                repository_id=self.repository_id
            )

        files = self.file_scanner.scan(
            repository_path
        )

        processed_files = []

        indexable_documents = []

        for file_path in files:

            metadata = self.file_metadata_extractor.extract(
                file_path=file_path,
                repository_path=repository_path
            )

            language = self.language_detector.detect(
                file_path
            )

            content = self.file_content_reader.read(
                file_path
            )

            chunks = self.code_chunker.chunk(
                file_path=file_path,
                content=content
            )

            documents = []

            for chunk in chunks:
                documents.append(
                    self.code_document_builder.build(
                        chunk=chunk,
                        relative_path=str(metadata.relative_path),
                        language=language
                    )
                )

            file_indexable_documents = []

            for document in documents:
                file_indexable_documents.append(
                    self.indexable_document_builder.build(
                        document
                    )
                )

            indexable_documents.extend(
                file_indexable_documents
            )

            file_data = {
                "metadata": metadata,
                "language": language,
                "content": content,
                "chunks": chunks,
                "documents": documents,
                "indexable_documents": file_indexable_documents,
            }

            if language == "Python":

                tree = self.code_parser.parse(
                    file_path
                )

                file_data["functions"] = (
                    self.code_structure_extractor.extract_functions(
                        tree
                    )
                )

                file_data["classes"] = (
                    self.code_structure_extractor.extract_classes(
                        tree
                    )
                )

                file_data["imports"] = (
                    self.code_structure_extractor.extract_imports(
                        tree
                    )
                )

            processed_files.append(
                file_data
            )

        repository_structure = (
            self.repository_structure_extractor.extract(
                processed_files
            )
        )

        self.indexable_document_collection_validator.validate(
            indexable_documents
        )

        return {
            "repository_path": repository_path,
            "files": processed_files,
            "structure": repository_structure,
            "indexable_documents": indexable_documents
        }