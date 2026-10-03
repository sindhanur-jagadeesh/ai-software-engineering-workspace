from pathlib import Path
from dataclasses import dataclass


@dataclass
class CodeChunk:
    file_path: Path
    content: str
    start_line: int
    end_line: int


class CodeChunker:

    def __init__(self, chunk_size: int = 50):
        self.chunk_size = chunk_size

    def chunk(
        self,
        file_path: Path,
        content: str
    ):
        lines = content.splitlines(
            keepends=True
        )

        if not lines:
            return []

        chunks = []

        for start_index in range(
            0,
            len(lines),
            self.chunk_size
        ):
            end_index = min(
                start_index + self.chunk_size,
                len(lines)
            )

            chunk_content = "".join(
                lines[start_index:end_index]
            )

            chunks.append(
                CodeChunk(
                    file_path=file_path,
                    content=chunk_content,
                    start_line=start_index + 1,
                    end_line=end_index
                )
            )

        return chunks