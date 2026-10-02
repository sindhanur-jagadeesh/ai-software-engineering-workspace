from pathlib import Path

from app.repository_processing.repository_acquirer import RepositoryAcquirer
from app.repository_processing.file_scanner import FileScanner
from app.repository_processing.file_metadata import FileMetadataExtractor
from app.repository_processing.code_parser import CodeParser
from app.repository_processing.code_structure import CodeStructureExtractor


class RepositoryProcessor:

    def __init__(self, workspace_root: Path):
        self.repository_acquirer = RepositoryAcquirer(
            workspace_root=workspace_root
        )

        self.file_scanner = FileScanner()
        self.file_metadata_extractor = FileMetadataExtractor()
        self.code_parser = CodeParser()
        self.code_structure_extractor = CodeStructureExtractor()


    def process_repository(self, repository_url: str):
        repository_path = self.repository_acquirer.acquire(
            repository_url
        )

        files = self.file_scanner.scan(
            repository_path
        )

        processed_files = []

        for file_path in files:
            metadata = self.file_metadata_extractor.extract(
                file_path=file_path,
                repository_path=repository_path
            )

            file_data = {
                "metadata": metadata
            }

            if file_path.suffix == ".py":
                tree = self.code_parser.parse(
                    file_path
                )

                file_data["functions"] = (
                    self.code_structure_extractor.extract_functions(tree)
                )

                file_data["classes"] = (
                    self.code_structure_extractor.extract_classes(tree)
                )

                file_data["imports"] = (
                    self.code_structure_extractor.extract_imports(tree)
                )

            processed_files.append(file_data)

        return {
            "repository_path": repository_path,
            "files": processed_files
        }