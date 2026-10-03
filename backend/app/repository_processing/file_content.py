from pathlib import Path


class FileContentReader:

    def read(self, file_path: Path) -> str:
        if not file_path.exists():
            raise FileNotFoundError(
                f"File does not exist: {file_path}"
            )

        if not file_path.is_file():
            raise ValueError(
                f"Path is not a file: {file_path}"
            )

        return file_path.read_text(
            encoding="utf-8"
        )