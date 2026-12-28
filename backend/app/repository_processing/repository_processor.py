import inspect
import time
from collections import Counter
from pathlib import Path

from app.config import (
    ANALYSIS_SCHEMA_VERSION,
    MAX_FILE_SUMMARIES_STORED,
    MAX_SYMBOLS_PER_FILE,
    REPOSITORY_ALLOW_LOCAL_PATHS,
)
from app.indexing.code_document_builder import CodeDocumentBuilder
from app.indexing.indexable_document_builder import IndexableDocumentBuilder
from app.indexing.indexable_document_collection_validator import (
    IndexableDocumentCollectionValidator,
)
from app.repository_processing.code_chunker import CodeChunker
from app.repository_processing.code_parser import CodeParser
from app.repository_processing.code_structure import CodeStructureExtractor
from app.repository_processing.file_content import BinaryFileError, FileContentReader
from app.repository_processing.file_metadata import FileMetadataExtractor
from app.repository_processing.file_scanner import FileScanner
from app.repository_processing.language_detector import LanguageDetector
from app.repository_processing.repository_acquirer import RepositoryAcquirer
from app.repository_processing.repository_structure import RepositoryStructureExtractor


class RepositoryProcessor:
    def __init__(
        self,
        workspace_root,
        repository_id: int | None = None,
        attempt_id: str | None = None,
        allow_local_paths: bool = REPOSITORY_ALLOW_LOCAL_PATHS,
        file_scanner: FileScanner | None = None,
    ):
        self.workspace_root = Path(workspace_root)
        self.repository_id = repository_id
        self.attempt_id = attempt_id

        self.repository_acquirer = RepositoryAcquirer(
            self.workspace_root,
            allow_local_paths=allow_local_paths,
        )
        self.file_scanner = file_scanner or FileScanner()
        self.file_metadata_extractor = FileMetadataExtractor()
        self.file_content_reader = FileContentReader()
        self.code_parser = CodeParser()
        self.code_structure_extractor = CodeStructureExtractor()
        self.language_detector = LanguageDetector()
        self.repository_structure_extractor = RepositoryStructureExtractor()
        self.code_chunker = CodeChunker()
        self.code_document_builder = CodeDocumentBuilder()
        self.indexable_document_builder = IndexableDocumentBuilder()
        self.indexable_document_collection_validator = IndexableDocumentCollectionValidator()

    def _acquire_repository(self, repository_url: str, branch: str | None) -> Path:
        acquire_fn = self.repository_acquirer.acquire
        params = inspect.signature(acquire_fn).parameters

        kwargs = {}
        if self.repository_id is not None and "repository_id" in params:
            kwargs["repository_id"] = self.repository_id
        if branch is not None and "branch" in params:
            kwargs["branch"] = branch
        if self.attempt_id is not None and "attempt_id" in params:
            kwargs["attempt_id"] = self.attempt_id

        if kwargs:
            return acquire_fn(repository_url, **kwargs)
        return acquire_fn(repository_url)

    def _serialize_structure(self, structure: dict) -> dict:
        files_by_language = {
            lang: [
                p.as_posix() if isinstance(p, Path) else str(p).replace("\\", "/")
                for p in paths[:MAX_FILE_SUMMARIES_STORED]
            ]
            for lang, paths in structure.get("files_by_language", {}).items()
        }
        return {
            "total_files": structure.get("total_files", 0),
            "languages": list(structure.get("languages", [])),
            "files_by_language": files_by_language,
        }

    def process_repository(self, repository_url: str, branch: str | None = None):
        started = time.perf_counter()

        repository_path = self._acquire_repository(repository_url, branch)
        commit_sha = self.repository_acquirer.get_commit_sha(repository_path)

        files, skipped_files = self.file_scanner.scan_with_stats(repository_path)

        processed_files = []
        indexable_documents = []
        language_counts: Counter[str] = Counter()
        total_functions = 0
        total_classes = 0
        total_imports = 0
        total_chunks = 0
        file_summaries = []

        for file_path in files:
            metadata = self.file_metadata_extractor.extract(
                file_path=file_path,
                repository_path=repository_path,
            )
            rel_posix = metadata.relative_path.as_posix()
            language = self.language_detector.detect(file_path)

            try:
                content = self.file_content_reader.read(file_path)
            except (BinaryFileError, UnicodeDecodeError, OSError):
                skipped_files.append({"path": rel_posix, "reason": "unreadable_or_binary"})
                continue

            language_counts[language] += 1
            chunks = self.code_chunker.chunk(file_path=file_path, content=content)
            total_chunks += len(chunks)

            documents = [
                self.code_document_builder.build(
                    chunk=chunk,
                    relative_path=rel_posix,
                    language=language,
                )
                for chunk in chunks
            ]

            file_indexable_documents = [
                self.indexable_document_builder.build(document)
                for document in documents
                if document.content.strip()
            ]
            indexable_documents.extend(file_indexable_documents)

            file_data = {
                "metadata": metadata,
                "language": language,
                "content": content,
                "chunks": chunks,
                "documents": documents,
                "indexable_documents": file_indexable_documents,
            }

            summary = {
                "relative_path": rel_posix,
                "language": language,
                "size_bytes": metadata.size,
                "line_count": len(content.splitlines()),
                "chunk_count": len(chunks),
                "function_count": 0,
                "class_count": 0,
                "import_count": 0,
                "functions": [],
                "classes": [],
                "imports": [],
                "parse_error": None,
            }

            if language == "Python":
                try:
                    tree = self.code_parser.parse(file_path)
                    functions = self.code_structure_extractor.extract_functions(tree)
                    classes = self.code_structure_extractor.extract_classes(tree)
                    imports = self.code_structure_extractor.extract_imports(tree)

                    file_data["functions"] = functions
                    file_data["classes"] = classes
                    file_data["imports"] = imports

                    total_functions += len(functions)
                    total_classes += len(classes)
                    total_imports += len(imports)

                    summary["function_count"] = len(functions)
                    summary["class_count"] = len(classes)
                    summary["import_count"] = len(imports)
                    summary["functions"] = [f.name for f in functions[:MAX_SYMBOLS_PER_FILE]]
                    summary["classes"] = [c.name for c in classes[:MAX_SYMBOLS_PER_FILE]]
                    summary["imports"] = [
                        (
                            f"{node.module}"
                            if hasattr(node, "module") and node.module
                            else ", ".join(alias.name for alias in node.names)
                        )
                        for node in imports[:MAX_SYMBOLS_PER_FILE]
                    ]
                except SyntaxError as exc:
                    file_data["functions"] = []
                    file_data["classes"] = []
                    file_data["imports"] = []
                    summary["parse_error"] = f"SyntaxError at line {exc.lineno}: {exc.msg}"

            processed_files.append(file_data)
            if len(file_summaries) < MAX_FILE_SUMMARIES_STORED:
                file_summaries.append(summary)

        repository_structure = self.repository_structure_extractor.extract(processed_files)
        self.indexable_document_collection_validator.validate(indexable_documents)

        duration_ms = max(0, int((time.perf_counter() - started) * 1000))

        analysis_payload = {
            "schema_version": ANALYSIS_SCHEMA_VERSION,
            "analyzed_url": repository_url,
            "analyzed_branch": branch or "main",
            "commit_sha": commit_sha,
            "processing_duration_ms": duration_ms,
            "file_count": len(processed_files),
            "skipped_file_count": len(skipped_files),
            "function_count": total_functions,
            "class_count": total_classes,
            "import_count": total_imports,
            "chunk_count": total_chunks,
            "indexable_document_count": len(indexable_documents),
            "language_distribution": dict(sorted(language_counts.items())),
            "structure": self._serialize_structure(repository_structure),
            "file_summaries": file_summaries,
        }

        return {
            "repository_path": repository_path,
            "files": processed_files,
            "structure": repository_structure,
            "indexable_documents": indexable_documents,
            "commit_sha": commit_sha,
            "skipped_files": skipped_files,
            "analysis": analysis_payload,
        }
