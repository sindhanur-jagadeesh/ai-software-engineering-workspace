from dataclasses import dataclass


@dataclass
class IndexableDocument:
    document_id: str
    content: str
    relative_path: str
    language: str
    start_line: int
    end_line: int
