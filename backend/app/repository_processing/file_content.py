from pathlib import Path


class BinaryFileError(ValueError):
    """Raised when attempting to read a binary file as UTF-8 text."""


class FileContentReader:
    def is_binary(self, file_path: Path, sample_size: int = 8192) -> bool:
        with file_path.open("rb") as handle:
            chunk = handle.read(sample_size)
        return b"\x00" in chunk

    def read(self, file_path: Path) -> str:
        if not file_path.exists():
            raise FileNotFoundError(f"File does not exist: {file_path}")

        if not file_path.is_file():
            raise ValueError(f"Path is not a file: {file_path}")

        if self.is_binary(file_path):
            raise BinaryFileError(f"Skipping binary file: {file_path.name}")

        return file_path.read_text(encoding="utf-8")
