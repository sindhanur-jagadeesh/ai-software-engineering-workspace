import ast

import pytest

from app.repository_processing.code_parser import CodeParser


def test_code_parser_returns_python_ast(tmp_path):
    parser = CodeParser()

    file_path = tmp_path / "main.py"

    file_path.write_text(
        "def hello(name):\n"
        "    return f'Hello {name}'\n",
        encoding="utf-8"
    )

    tree = parser.parse(file_path)

    assert isinstance(tree, ast.Module)
    assert len(tree.body) == 1
    assert isinstance(tree.body[0], ast.FunctionDef)
    assert tree.body[0].name == "hello"


def test_code_parser_raises_for_missing_file(tmp_path):
    parser = CodeParser()

    file_path = tmp_path / "missing.py"

    with pytest.raises(FileNotFoundError):
        parser.parse(file_path)


def test_code_parser_raises_for_directory(tmp_path):
    parser = CodeParser()

    directory_path = tmp_path / "src"
    directory_path.mkdir()

    with pytest.raises(ValueError):
        parser.parse(directory_path)


def test_code_parser_raises_for_invalid_python(tmp_path):
    parser = CodeParser()

    file_path = tmp_path / "invalid.py"

    file_path.write_text(
        "def broken(:\n",
        encoding="utf-8"
    )

    with pytest.raises(SyntaxError):
        parser.parse(file_path)