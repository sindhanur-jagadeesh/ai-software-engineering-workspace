def normalize_title(raw: str) -> str:
    return " ".join(raw.strip().split())


def slugify(text: str) -> str:
    return normalize_title(text).lower().replace(" ", "-")
