from dataclasses import dataclass
from pathlib import Path


@dataclass
class FileMetadata:
    path: Path
    name: str
    extension: str
    relative_path: Path
    size: int


class FileMetadataExtractor:

    def extract(
        self,
        file_path: Path,
        repository_path: Path
    ) -> FileMetadata:

        if not file_path.exists():
            raise FileNotFoundError(
                f"File does not exist: {file_path}"
            )

        if not file_path.is_file():
            raise ValueError(
                f"Path is not a file: {file_path}"
            )

        relative_path = file_path.relative_to(
            repository_path
        )

        return FileMetadata(
            path=file_path,
            name=file_path.name,
            extension=file_path.suffix,
            relative_path=relative_path,
            size=file_path.stat().st_size
        )