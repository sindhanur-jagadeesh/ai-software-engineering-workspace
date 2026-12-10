import os

from pathlib import Path

from dotenv import load_dotenv


load_dotenv()


BASE_DIR = Path(__file__).resolve().parents[1]

_default_workspace_root = BASE_DIR / "repository_workspace"

_workspace_root_env = os.getenv("REPOSITORY_WORKSPACE_ROOT")

if _workspace_root_env:
    REPOSITORY_WORKSPACE_ROOT = Path(_workspace_root_env)

    if not REPOSITORY_WORKSPACE_ROOT.is_absolute():
        REPOSITORY_WORKSPACE_ROOT = (
            BASE_DIR / REPOSITORY_WORKSPACE_ROOT
        )
else:
    REPOSITORY_WORKSPACE_ROOT = _default_workspace_root

REPOSITORY_WORKSPACE_ROOT = REPOSITORY_WORKSPACE_ROOT.resolve()

_allowed_schemes_env = os.getenv("REPOSITORY_ALLOWED_SCHEMES")

if _allowed_schemes_env:
    REPOSITORY_ALLOWED_SCHEMES = tuple(
        scheme.strip().lower()
        for scheme in _allowed_schemes_env.split(",")
        if scheme.strip()
    )
else:
    REPOSITORY_ALLOWED_SCHEMES = ("http", "https")

_clone_depth_env = os.getenv("REPOSITORY_CLONE_DEPTH")

if _clone_depth_env:
    REPOSITORY_CLONE_DEPTH = int(_clone_depth_env)
else:
    REPOSITORY_CLONE_DEPTH = None
