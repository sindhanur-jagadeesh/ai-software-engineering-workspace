import ast


class CodeStructureExtractor:

    def extract_functions(self, tree: ast.AST):
        functions = []

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                functions.append(node)

        return functions

    def extract_classes(self, tree: ast.AST):
        classes = []

        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                classes.append(node)

        return classes

    def extract_imports(self, tree: ast.AST):
        imports = []

        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                imports.append(node)

        return imports