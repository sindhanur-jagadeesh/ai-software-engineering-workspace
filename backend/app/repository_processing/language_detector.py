from pathlib import Path


class LanguageDetector:

    LANGUAGE_MAP = {
        ".py": "Python",
        ".js": "JavaScript",
        ".jsx": "JavaScript",
        ".ts": "TypeScript",
        ".tsx": "TypeScript",
        ".java": "Java",
        ".cpp": "C++",
        ".c": "C",
        ".go": "Go",
        ".rs": "Rust",
    }

    def detect(self, file_path: Path) -> str:
        extension = file_path.suffix.lower()

        return self.LANGUAGE_MAP.get(
            extension,
            "Unknown"
        )