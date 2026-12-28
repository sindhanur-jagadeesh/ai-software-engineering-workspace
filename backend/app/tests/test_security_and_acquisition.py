import socket
import subprocess

import pytest

from app.repository_processing.file_scanner import FileScanner
from app.repository_processing.repository_acquirer import (
    RepositoryAcquirer,
    sanitize_error_text,
    validate_branch_name,
)
from app.repository_processing.repository_processor import RepositoryProcessor


def _fake_public_dns(*args, **kwargs):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0))]


def _fake_private_dns(*args, **kwargs):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.42", 0))]


def _init_git_repo(repo_dir, branches=("main",)):
    repo_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["git", "init", "-b", branches[0], str(repo_dir)],
        check=True,
        capture_output=True,
        text=True,
    )
    (repo_dir / "main.py").write_text("def greet():\n    return 'hi'\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo_dir), "add", "."], check=True, capture_output=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(repo_dir),
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.com",
            "commit",
            "-m",
            "init",
        ],
        check=True,
        capture_output=True,
    )
    for extra in branches[1:]:
        subprocess.run(
            ["git", "-C", str(repo_dir), "checkout", "-b", extra],
            check=True,
            capture_output=True,
        )
        (repo_dir / f"{extra}.py").write_text(f"BRANCH = '{extra}'\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(repo_dir), "add", "."], check=True, capture_output=True)
        subprocess.run(
            [
                "git",
                "-C",
                str(repo_dir),
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.com",
                "commit",
                "-m",
                f"branch {extra}",
            ],
            check=True,
            capture_output=True,
        )
    sha = subprocess.run(
        ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    return sha


def test_local_paths_rejected_by_default(tmp_path):
    source = tmp_path / "local_repo"
    source.mkdir()
    acquirer = RepositoryAcquirer(workspace_root=tmp_path / "ws")

    with pytest.raises(ValueError, match="Local filesystem repository paths are disabled"):
        acquirer.acquire(str(source), repository_id=1)


def test_embedded_credentials_rejected(tmp_path):
    acquirer = RepositoryAcquirer(workspace_root=tmp_path / "ws")
    with pytest.raises(ValueError, match="embedded credentials"):
        acquirer.acquire("https://user:secret-token@github.com/org/repo.git", repository_id=1)


def test_disallowed_hosts_and_private_networks_rejected(tmp_path, monkeypatch):
    acquirer = RepositoryAcquirer(workspace_root=tmp_path / "ws")

    with pytest.raises(ValueError, match="Disallowed repository host"):
        acquirer.acquire("https://evil.example.org/org/repo.git", repository_id=1)

    with pytest.raises(ValueError, match="not allowed"):
        acquirer.acquire("https://localhost/org/repo.git", repository_id=1)

    open_acquirer = RepositoryAcquirer(workspace_root=tmp_path / "ws", allowed_hosts=None)
    for bad_ip_url in [
        "https://127.0.0.1/org/repo.git",
        "https://10.0.0.1/org/repo.git",
        "https://169.254.169.254/latest/meta-data",
        "https://192.168.1.5/org/repo.git",
    ]:
        with pytest.raises(ValueError, match="private|internal"):
            open_acquirer.acquire(bad_ip_url, repository_id=1)

    monkeypatch.setattr(socket, "getaddrinfo", _fake_private_dns)
    with pytest.raises(ValueError, match="private network"):
        acquirer.acquire("https://github.com/org/repo.git", repository_id=1)


@pytest.mark.parametrize("branch", ["main", "develop", "release/1.0", "feature_auth-2"])
def test_validate_branch_name_accepts_valid(branch):
    assert validate_branch_name(branch) == branch


@pytest.mark.parametrize(
    "branch",
    ["", "   ", "-bad", "--upload-pack=sh", "../main", "a..b", "a//b", "bad branch", "foo.lock"],
)
def test_validate_branch_name_rejects_invalid(branch):
    with pytest.raises(ValueError):
        validate_branch_name(branch)


def test_clone_timeout_cleans_partial_directory(tmp_path, monkeypatch):
    ws = tmp_path / "ws"
    acquirer = RepositoryAcquirer(workspace_root=ws, clone_timeout_seconds=5)
    monkeypatch.setattr(socket, "getaddrinfo", _fake_public_dns)

    def fake_timeout(command, **kwargs):
        dest = ws / "3"
        dest.mkdir(parents=True, exist_ok=True)
        (dest / "partial").write_text("partial", encoding="utf-8")
        raise subprocess.TimeoutExpired(cmd=command, timeout=5)

    monkeypatch.setattr(subprocess, "run", fake_timeout)

    with pytest.raises(RuntimeError, match="timed out after 5s"):
        acquirer.acquire("https://github.com/org/repo.git", repository_id=3)

    assert not (ws / "3").exists()


def test_clone_command_uses_hardened_flags_and_branch(tmp_path, monkeypatch):
    ws = tmp_path / "ws"
    acquirer = RepositoryAcquirer(workspace_root=ws, clone_depth=1)
    monkeypatch.setattr(socket, "getaddrinfo", _fake_public_dns)

    captured = {}

    def fake_run(command, **kwargs):
        captured["cmd"] = command
        captured["kwargs"] = kwargs
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    acquirer.acquire("https://github.com/org/repo.git", repository_id=1, branch="develop")

    cmd = captured["cmd"]
    assert captured["kwargs"]["shell"] is False
    assert captured["kwargs"]["env"]["GIT_TERMINAL_PROMPT"] == "0"
    assert "--no-recurse-submodules" in cmd
    assert "--single-branch" in cmd
    assert "--branch" in cmd
    assert "develop" in cmd
    assert "--" in cmd


def test_sanitize_error_text_strips_credentials_and_workspace(tmp_path):
    ws = tmp_path / "secret_ws"
    ws.mkdir()
    raw = f"fatal: https://alice:ghp_secret123@github.com/org/repo.git failed at {ws / '1'}"
    sanitized = sanitize_error_text(raw, ws)
    assert "ghp_secret123" not in sanitized
    assert "secret_ws" not in sanitized
    assert "***@" in sanitized
    assert "<workspace>" in sanitized


def test_acquirer_clones_custom_branch_and_records_commit_sha(tmp_path):
    source = tmp_path / "source"
    expected_sha = _init_git_repo(source, branches=("main", "custom"))
    ws = tmp_path / "ws"

    acquirer = RepositoryAcquirer(workspace_root=ws, allow_local_paths=True)
    repo_path = acquirer.acquire(str(source), repository_id=10, branch="custom")

    assert (repo_path / "custom.py").exists()
    assert acquirer.get_commit_sha(repo_path) == expected_sha

    with pytest.raises(RuntimeError, match="Repository clone failed"):
        acquirer.acquire(str(source), repository_id=11, branch="does-not-exist")


def test_file_scanner_excludes_sensitive_files_and_enforces_limits(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "app.py").write_text("x = 1\n", encoding="utf-8")
    (repo / "big.py").write_text("a = '" + "x" * 200 + "'\n", encoding="utf-8")
    (repo / "extra.py").write_text("y = 2\n", encoding="utf-8")
    (repo / ".env").write_text("SECRET=1\n", encoding="utf-8")
    (repo / ".env.production").write_text("SECRET=2\n", encoding="utf-8")
    (repo / ".env.example").write_text("SECRET=placeholder\n", encoding="utf-8")
    (repo / "private.key").write_text("PRIVATE\n", encoding="utf-8")
    (repo / "credentials.json").write_text("{}\n", encoding="utf-8")

    scanner = FileScanner(max_file_size_bytes=100, max_file_count=2, max_total_bytes=500)
    files, skipped = scanner.scan_with_stats(repo)

    names = [f.name for f in files]
    assert ".env" not in names
    assert ".env.production" not in names
    assert "private.key" not in names
    assert "credentials.json" not in names
    assert ".env.example" in names
    assert len(files) <= 2

    reasons = {entry["reason"] for entry in skipped}
    assert "sensitive_file" in reasons
    assert "exceeds_max_file_size" in reasons


def test_processor_handles_binary_and_syntax_error_gracefully(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "good.py").write_text("import os\n\nclass A:\n    pass\n\ndef f():\n    return 1\n")
    (repo / "broken.py").write_text("def broken(:\n    pass\n", encoding="utf-8")
    (repo / "blob.bin").write_bytes(b"\x00\x01\x02binary")

    processor = RepositoryProcessor(workspace_root=tmp_path / "ws")
    monkeypatch.setattr(processor.repository_acquirer, "acquire", lambda *a, **kw: repo)
    monkeypatch.setattr(processor.repository_acquirer, "get_commit_sha", lambda *a, **kw: "a" * 40)

    result = processor.process_repository("https://github.com/org/repo.git", branch="main")
    analysis = result["analysis"]

    assert analysis["commit_sha"] == "a" * 40
    assert analysis["file_count"] == 2
    assert analysis["skipped_file_count"] == 1
    assert analysis["function_count"] == 1
    assert analysis["class_count"] == 1
    assert analysis["language_distribution"] == {"Python": 2}

    broken_summary = next(
        s for s in analysis["file_summaries"] if s["relative_path"] == "broken.py"
    )
    assert broken_summary["parse_error"] is not None
    assert "SyntaxError" in broken_summary["parse_error"]
