import ast
from pathlib import Path


class CodeParser:

    def parse(self, file_path: Path):
        if not file_path.exists():
            raise FileNotFoundError(
                f"File does not exist: {file_path}"
            )

        if not file_path.is_file():
            raise ValueError(
                f"Path is not a file: {file_path}"
            )

        source_code = file_path.read_text(
            encoding="utf-8"
        )

        return ast.parse(
            source_code,
            filename=str(file_path)
        )