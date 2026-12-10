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
