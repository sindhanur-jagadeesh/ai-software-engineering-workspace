from dataclasses import dataclass
from pathlib import Path


@dataclass
class CodeDocument:
    file_path: Path
    relative_path: str
    language: str
    content: str
    start_line: int
    end_line: int

