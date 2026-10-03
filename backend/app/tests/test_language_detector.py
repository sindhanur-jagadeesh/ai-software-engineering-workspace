from pathlib import Path

from app.repository_processing.language_detector import LanguageDetector


def test_detect_python():
    detector = LanguageDetector()

    result = detector.detect(
        Path("main.py")
    )

    assert result == "Python"


def test_detect_javascript():
    detector = LanguageDetector()

    result = detector.detect(
        Path("app.js")
    )

    assert result == "JavaScript"


def test_detect_typescript():
    detector = LanguageDetector()

    result = detector.detect(
        Path("app.ts")
    )

    assert result == "TypeScript"


def test_detect_java():
    detector = LanguageDetector()

    result = detector.detect(
        Path("Main.java")
    )

    assert result == "Java"


def test_detect_cpp():
    detector = LanguageDetector()

    result = detector.detect(
        Path("main.cpp")
    )

    assert result == "C++"


def test_detect_unknown_extension():
    detector = LanguageDetector()

    result = detector.detect(
        Path("file.xyz")
    )

    assert result == "Unknown"