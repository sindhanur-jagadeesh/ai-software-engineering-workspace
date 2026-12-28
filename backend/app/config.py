import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None or not value.strip():
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_positive_int(
    name: str,
    value: str | None,
    default: int | None = None,
) -> int | None:
    if value is None or not value.strip():
        return default
    parsed = int(value)
    if parsed < 1:
        raise ValueError(f"{name} must be a positive integer")
    return parsed


def _parse_csv(value: str | None, default: tuple[str, ...]) -> tuple[str, ...]:
    if value is None or not value.strip():
        return default
    return tuple(item.strip().lower() for item in value.split(",") if item.strip())


BASE_DIR = Path(__file__).resolve().parents[1]

_default_workspace_root = BASE_DIR / "repository_workspace"
_workspace_root_env = os.getenv("REPOSITORY_WORKSPACE_ROOT")

if _workspace_root_env:
    REPOSITORY_WORKSPACE_ROOT = Path(_workspace_root_env)
    if not REPOSITORY_WORKSPACE_ROOT.is_absolute():
        REPOSITORY_WORKSPACE_ROOT = BASE_DIR / REPOSITORY_WORKSPACE_ROOT
else:
    REPOSITORY_WORKSPACE_ROOT = _default_workspace_root

REPOSITORY_WORKSPACE_ROOT = REPOSITORY_WORKSPACE_ROOT.resolve()

REPOSITORY_ALLOWED_SCHEMES = _parse_csv(
    os.getenv("REPOSITORY_ALLOWED_SCHEMES"),
    ("https",),
)

REPOSITORY_ALLOWED_HOSTS = _parse_csv(
    os.getenv("REPOSITORY_ALLOWED_HOSTS"),
    ("github.com", "gitlab.com", "bitbucket.org"),
)

REPOSITORY_ALLOW_LOCAL_PATHS = _parse_bool(
    os.getenv("REPOSITORY_ALLOW_LOCAL_PATHS"),
    default=False,
)

REPOSITORY_CLONE_DEPTH = _parse_positive_int(
    "REPOSITORY_CLONE_DEPTH",
    os.getenv("REPOSITORY_CLONE_DEPTH"),
    default=1,
)

REPOSITORY_CLONE_TIMEOUT_SECONDS = _parse_positive_int(
    "REPOSITORY_CLONE_TIMEOUT_SECONDS",
    os.getenv("REPOSITORY_CLONE_TIMEOUT_SECONDS"),
    default=60,
)

REPOSITORY_PROCESSING_STALE_SECONDS = _parse_positive_int(
    "REPOSITORY_PROCESSING_STALE_SECONDS",
    os.getenv("REPOSITORY_PROCESSING_STALE_SECONDS"),
    default=600,
)

MAX_FILE_SIZE_BYTES = _parse_positive_int(
    "MAX_FILE_SIZE_BYTES",
    os.getenv("MAX_FILE_SIZE_BYTES"),
    default=1_048_576,  # 1 MiB
)

MAX_FILE_COUNT = _parse_positive_int(
    "MAX_FILE_COUNT",
    os.getenv("MAX_FILE_COUNT"),
    default=1000,
)

MAX_TOTAL_REPO_BYTES = _parse_positive_int(
    "MAX_TOTAL_REPO_BYTES",
    os.getenv("MAX_TOTAL_REPO_BYTES"),
    default=25 * 1024 * 1024,  # 25 MiB
)

MAX_FILE_SUMMARIES_STORED = _parse_positive_int(
    "MAX_FILE_SUMMARIES_STORED",
    os.getenv("MAX_FILE_SUMMARIES_STORED"),
    default=500,
)

MAX_SYMBOLS_PER_FILE = _parse_positive_int(
    "MAX_SYMBOLS_PER_FILE",
    os.getenv("MAX_SYMBOLS_PER_FILE"),
    default=100,
)

ANALYSIS_SCHEMA_VERSION = "1.0"
