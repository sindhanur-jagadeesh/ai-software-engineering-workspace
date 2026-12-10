import pytest
from pathlib import Path
import subprocess

from app.repository_processing.repository_acquirer import RepositoryAcquirer


class FakeCompletedProcess:

    def __init__(self, returncode=0, stdout="", stderr=""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def test_repository_acquirer_initializes_with_workspace_root(tmp_path):
    workspace_root = tmp_path / "workspace"

    acquirer = RepositoryAcquirer(
        workspace_root=workspace_root
    )

    assert acquirer.workspace_root == workspace_root


def test_repository_acquirer_clones_local_repository(tmp_path):
    source_repository = tmp_path / "source_repository"
    workspace_root = tmp_path / "workspace"

    source_repository.mkdir()

    subprocess.run(
        ["git", "init", str(source_repository)],
        check=True,
        capture_output=True,
        text=True
    )

    test_file = source_repository / "README.md"
    test_file.write_text(
        "# Test Repository\n",
        encoding="utf-8"
    )

    subprocess.run(
        ["git", "-C", str(source_repository), "add", "."],
        check=True,
        capture_output=True,
        text=True
    )

    subprocess.run(
        [
            "git",
            "-C",
            str(source_repository),
            "-c",
            "user.name=Test User",
            "-c",
            "user.email=test@example.com",
            "commit",
            "-m",
            "Initial commit"
        ],
        check=True,
        capture_output=True,
        text=True
    )

    acquirer = RepositoryAcquirer(
        workspace_root=workspace_root
    )

    repository_path = acquirer.acquire(
        repository_url=str(source_repository)
    )

    assert repository_path == workspace_root / "source_repository"
    assert repository_path.exists()
    assert (repository_path / "README.md").exists()
    assert (
        repository_path / "README.md"
    ).read_text(encoding="utf-8") == "# Test Repository\n"



def test_repository_acquirer_rejects_existing_destination(tmp_path):
    source_repository = tmp_path / "source_repository"
    workspace_root = tmp_path / "workspace"
    destination = workspace_root / "source_repository"

    source_repository.mkdir()
    destination.mkdir(parents=True)

    acquirer = RepositoryAcquirer(
        workspace_root=workspace_root
    )

    with pytest.raises(FileExistsError):
        acquirer.acquire(
            repository_url=str(source_repository)
        )


def test_repository_acquirer_uses_repository_id_for_isolation(tmp_path):
    source_repository = tmp_path / "source_repository"
    workspace_root = tmp_path / "workspace"

    source_repository.mkdir()

    subprocess.run(
        ["git", "init", str(source_repository)],
        check=True,
        capture_output=True,
        text=True
    )

    test_file = source_repository / "README.md"
    test_file.write_text(
        "# Test Repository\n",
        encoding="utf-8"
    )

    subprocess.run(
        ["git", "-C", str(source_repository), "add", "."],
        check=True,
        capture_output=True,
        text=True
    )

    subprocess.run(
        [
            "git",
            "-C",
            str(source_repository),
            "-c",
            "user.name=Test User",
            "-c",
            "user.email=test@example.com",
            "commit",
            "-m",
            "Initial commit"
        ],
        check=True,
        capture_output=True,
        text=True
    )

    acquirer = RepositoryAcquirer(
        workspace_root=workspace_root
    )

    repository_path = acquirer.acquire(
        repository_url=str(source_repository),
        repository_id=7
    )

    assert repository_path == workspace_root / "7"
    assert repository_path.exists()
    assert (repository_path / "README.md").exists()


def test_repository_acquirer_rejects_existing_id_destination(tmp_path):
    workspace_root = tmp_path / "workspace"
    destination = workspace_root / "7"

    destination.mkdir(parents=True)

    acquirer = RepositoryAcquirer(
        workspace_root=workspace_root
    )

    with pytest.raises(FileExistsError):
        acquirer.acquire(
            repository_url="https://github.com/example/sample.git",
            repository_id=7
        )


def test_repository_acquirer_rejects_invalid_repository_id(tmp_path):
    workspace_root = tmp_path / "workspace"

    acquirer = RepositoryAcquirer(
        workspace_root=workspace_root
    )

    with pytest.raises(ValueError):
        acquirer.acquire(
            repository_url="https://github.com/example/sample.git",
            repository_id=0
        )

    with pytest.raises(ValueError):
        acquirer.acquire(
            repository_url="https://github.com/example/sample.git",
            repository_id=-1
        )

    with pytest.raises(ValueError):
        acquirer.acquire(
            repository_url="https://github.com/example/sample.git",
            repository_id="7"
        )


def test_repository_acquirer_rejects_destination_escaping_workspace(tmp_path):
    workspace_root = tmp_path / "workspace"
    workspace_root.mkdir()

    acquirer = RepositoryAcquirer(
        workspace_root=workspace_root
    )

    outside_path = tmp_path / "outside"

    with pytest.raises(ValueError):
        acquirer._assert_within_workspace(outside_path)

    inside_path = workspace_root / "1"
    acquirer._assert_within_workspace(inside_path)


@pytest.mark.parametrize(
    "repository_url",
    [
        "ssh://git@github.com/example/sample.git",
        "git://github.com/example/sample.git",
        "ftp://github.com/example/sample.git",
        "file:///tmp/example/sample.git"
    ]
)
def test_repository_acquirer_rejects_unsupported_schemes(
    tmp_path,
    repository_url
):
    workspace_root = tmp_path / "workspace"

    acquirer = RepositoryAcquirer(
        workspace_root=workspace_root
    )

    with pytest.raises(ValueError) as exc_info:
        acquirer.acquire(
            repository_url=repository_url,
            repository_id=1
        )

    assert "Unsupported repository URL scheme" in str(
        exc_info.value
    )


def test_repository_acquirer_allows_https_scheme(tmp_path, monkeypatch):
    workspace_root = tmp_path / "workspace"

    acquirer = RepositoryAcquirer(
        workspace_root=workspace_root
    )

    captured_commands = []

    def fake_run(command, **kwargs):
        captured_commands.append(command)
        return FakeCompletedProcess()

    monkeypatch.setattr(
        subprocess,
        "run",
        fake_run
    )

    repository_path = acquirer.acquire(
        repository_url="https://github.com/example/sample.git",
        repository_id=1
    )

    assert repository_path == workspace_root / "1"

    assert len(captured_commands) == 1
    assert captured_commands[0][0] == "git"
    assert captured_commands[0][1] == "clone"
    assert captured_commands[0][-2] == "https://github.com/example/sample.git"


def test_repository_acquirer_uses_clone_depth_when_configured(
    tmp_path,
    monkeypatch
):
    workspace_root = tmp_path / "workspace"

    acquirer = RepositoryAcquirer(
        workspace_root=workspace_root,
        clone_depth=1
    )

    captured_commands = []

    def fake_run(command, **kwargs):
        captured_commands.append(command)
        return FakeCompletedProcess()

    monkeypatch.setattr(
        subprocess,
        "run",
        fake_run
    )

    acquirer.acquire(
        repository_url="https://github.com/example/sample.git",
        repository_id=1
    )

    assert len(captured_commands) == 1
    assert captured_commands[0][0] == "git"
    assert "--depth" in captured_commands[0]
    assert "1" in captured_commands[0]


def test_repository_acquirer_rejects_invalid_clone_depth(tmp_path):
    workspace_root = tmp_path / "workspace"

    acquirer = RepositoryAcquirer(
        workspace_root=workspace_root,
        clone_depth=0
    )

    with pytest.raises(ValueError):
        acquirer.acquire(
            repository_url="https://github.com/example/sample.git",
            repository_id=1
        )


def test_repository_acquirer_reports_informative_clone_error(
    tmp_path,
    monkeypatch
):
    workspace_root = tmp_path / "workspace"

    acquirer = RepositoryAcquirer(
        workspace_root=workspace_root
    )

    def fake_run(command, **kwargs):
        return FakeCompletedProcess(
            returncode=128,
            stderr="fatal: repository 'https://github.com/example/missing.git' not found"
        )

    monkeypatch.setattr(
        subprocess,
        "run",
        fake_run
    )

    with pytest.raises(RuntimeError) as exc_info:
        acquirer.acquire(
            repository_url="https://github.com/example/missing.git",
            repository_id=1
        )

    assert "Repository clone failed" in str(exc_info.value)
    assert "not found" in str(exc_info.value)
