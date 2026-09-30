import ast

from app.repository_processing.code_parser import CodeParser
from app.repository_processing.code_structure import CodeStructureExtractor


def test_extract_functions_from_python_ast(tmp_path):
    file_path = tmp_path / "main.py"

    file_path.write_text(
        "def hello(name):\n"
        "    return f'Hello {name}'\n"
        "\n"
        "async def fetch_data():\n"
        "    return 'data'\n",
        encoding="utf-8"
    )

    parser = CodeParser()
    tree = parser.parse(file_path)

    extractor = CodeStructureExtractor()

    functions = extractor.extract_functions(tree)

    assert len(functions) == 2

    assert isinstance(functions[0], ast.FunctionDef)
    assert functions[0].name == "hello"

    assert isinstance(functions[1], ast.AsyncFunctionDef)
    assert functions[1].name == "fetch_data"


def test_extract_functions_returns_empty_list_when_no_functions():
    tree = ast.parse(
        "x = 10\n"
        "print(x)\n"
    )

    extractor = CodeStructureExtractor()

    functions = extractor.extract_functions(tree)

    assert functions == []


def test_extract_classes_from_python_ast():
    tree = ast.parse(
        "class User:\n"
        "    pass\n"
        "\n"
        "class Admin(User):\n"
        "    pass\n"
    )

    extractor = CodeStructureExtractor()

    classes = extractor.extract_classes(tree)

    assert len(classes) == 2

    assert isinstance(classes[0], ast.ClassDef)
    assert classes[0].name == "User"

    assert isinstance(classes[1], ast.ClassDef)
    assert classes[1].name == "Admin"


def test_extract_classes_returns_empty_list_when_no_classes():
    tree = ast.parse(
        "def hello():\n"
        "    return 'hello'\n"
    )

    extractor = CodeStructureExtractor()

    classes = extractor.extract_classes(tree)

    assert classes == []


def test_extract_imports_from_python_ast():
    tree = ast.parse(
        "import os\n"
        "import sys\n"
        "from pathlib import Path\n"
        "from app.services import ProjectService\n"
    )

    extractor = CodeStructureExtractor()

    imports = extractor.extract_imports(tree)

    assert len(imports) == 4

    assert isinstance(imports[0], ast.Import)
    assert isinstance(imports[1], ast.Import)
    assert isinstance(imports[2], ast.ImportFrom)
    assert isinstance(imports[3], ast.ImportFrom)


def test_extract_imports_returns_empty_list_when_no_imports():
    tree = ast.parse(
        "def hello():\n"
        "    return 'hello'\n"
    )

    extractor = CodeStructureExtractor()

    imports = extractor.extract_imports(tree)

    assert imports == []