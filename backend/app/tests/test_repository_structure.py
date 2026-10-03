from pathlib import Path

from app.repository_processing.repository_structure import (
    RepositoryStructureExtractor
)


def test_extract_repository_structure():

    processed_files = [
        {
            "metadata": type(
                "Metadata",
                (),
                {
                    "relative_path": Path("main.py")
                }
            )(),
            "language": "Python"
        },
        {
            "metadata": type(
                "Metadata",
                (),
                {
                    "relative_path": Path("utils.py")
                }
            )(),
            "language": "Python"
        },
        {
            "metadata": type(
                "Metadata",
                (),
                {
                    "relative_path": Path("README.md")
                }
            )(),
            "language": "Unknown"
        }
    ]

    extractor = RepositoryStructureExtractor()

    result = extractor.extract(
        processed_files
    )

    assert result["total_files"] == 3

    assert result["languages"] == [
        "Python",
        "Unknown"
    ]

    assert result["files_by_language"]["Python"] == [
        Path("main.py"),
        Path("utils.py")
    ]

    assert result["files_by_language"]["Unknown"] == [
        Path("README.md")
    ]


def test_extract_repository_structure_with_empty_files():

    processed_files = []

    extractor = RepositoryStructureExtractor()

    result = extractor.extract(
        processed_files
    )

    assert result["total_files"] == 0

    assert result["languages"] == []

    assert result["files_by_language"] == {}