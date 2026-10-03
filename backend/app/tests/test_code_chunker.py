from pathlib import Path

from app.repository_processing.code_chunker import CodeChunker


def test_chunk_file_content():

    content = "\n".join(
        f"line {number}"
        for number in range(1, 121)
    )

    file_path = Path("main.py")

    chunker = CodeChunker(
        chunk_size=50
    )

    chunks = chunker.chunk(
        file_path=file_path,
        content=content
    )

    assert len(chunks) == 3

    assert chunks[0].start_line == 1
    assert chunks[0].end_line == 50

    assert chunks[1].start_line == 51
    assert chunks[1].end_line == 100

    assert chunks[2].start_line == 101
    assert chunks[2].end_line == 120


def test_chunk_content_is_preserved():

    content = (
        "line 1\n"
        "line 2\n"
        "line 3\n"
        "line 4\n"
        "line 5\n"
    )

    file_path = Path("main.py")

    chunker = CodeChunker(
        chunk_size=2
    )

    chunks = chunker.chunk(
        file_path=file_path,
        content=content
    )

    assert len(chunks) == 3

    assert chunks[0].content == (
        "line 1\n"
        "line 2\n"
    )

    assert chunks[1].content == (
        "line 3\n"
        "line 4\n"
    )

    assert chunks[2].content == "line 5\n"


def test_chunk_empty_content():

    file_path = Path("main.py")

    chunker = CodeChunker(
        chunk_size=50
    )

    chunks = chunker.chunk(
        file_path=file_path,
        content=""
    )

    assert chunks == []


def test_chunk_uses_custom_chunk_size():

    content = "\n".join(
        f"line {number}"
        for number in range(1, 11)
    )

    file_path = Path("main.py")

    chunker = CodeChunker(
        chunk_size=3
    )

    chunks = chunker.chunk(
        file_path=file_path,
        content=content
    )

    assert len(chunks) == 4

    assert chunks[0].start_line == 1
    assert chunks[0].end_line == 3

    assert chunks[1].start_line == 4
    assert chunks[1].end_line == 6

    assert chunks[2].start_line == 7
    assert chunks[2].end_line == 9

    assert chunks[3].start_line == 10
    assert chunks[3].end_line == 10