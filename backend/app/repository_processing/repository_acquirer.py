import ipaddress
import os
import re
import shutil
import socket
import subprocess
from pathlib import Path
from urllib.parse import urlparse

from app.config import (
    REPOSITORY_ALLOW_LOCAL_PATHS,
    REPOSITORY_ALLOWED_HOSTS,
    REPOSITORY_ALLOWED_SCHEMES,
    REPOSITORY_CLONE_DEPTH,
    REPOSITORY_CLONE_TIMEOUT_SECONDS,
)

# Safe branch-name pattern: alphanumeric start, forbids spaces, control chars,
# leading '-', git revision operators (~^:?*[\), and shell metacharacters.
_BRANCH_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/\-]{0,254}$")
_ATTEMPT_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_\-]{0,63}$")
_CREDENTIAL_URL_PATTERN = re.compile(r"(https?://)[^@\s/]+@", re.IGNORECASE)


def validate_attempt_id(attempt_id: str) -> str:
    """Validate an attempt identifier used for attempt-scoped workspace isolation."""
    if not isinstance(attempt_id, str) or not _ATTEMPT_ID_PATTERN.fullmatch(attempt_id):
        raise ValueError("Invalid processing attempt ID")
    return attempt_id


def validate_branch_name(branch: str) -> str:
    """Validate a Git branch name strictly to prevent option injection or bad refs."""
    if not isinstance(branch, str):
        raise ValueError("Branch name must be a string")

    cleaned = branch.strip()
    if not cleaned:
        raise ValueError("Branch name cannot be empty")
    if (
        cleaned.startswith("-")
        or cleaned.startswith(".")
        or cleaned.endswith("/")
        or cleaned.endswith(".")
        or cleaned.endswith(".lock")
        or ".." in cleaned
        or "//" in cleaned
        or "@{" in cleaned
        or not _BRANCH_PATTERN.match(cleaned)
    ):
        raise ValueError(f"Invalid branch name: '{cleaned}'")
    return cleaned


def _is_disallowed_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def sanitize_error_text(text: str, workspace_root: Path | None = None) -> str:
    """Remove embedded credentials and local workspace paths from error output."""
    sanitized = _CREDENTIAL_URL_PATTERN.sub(r"\1***@", text)
    if workspace_root is not None:
        root_str = str(workspace_root.resolve())
        sanitized = sanitized.replace(root_str, "<workspace>")
    return sanitized.strip()[:500]


class RepositoryAcquirer:
    def __init__(
        self,
        workspace_root: Path,
        allowed_schemes: tuple[str, ...] = REPOSITORY_ALLOWED_SCHEMES,
        allowed_hosts: tuple[str, ...] | None = REPOSITORY_ALLOWED_HOSTS,
        allow_local_paths: bool = REPOSITORY_ALLOW_LOCAL_PATHS,
        clone_depth: int | None = REPOSITORY_CLONE_DEPTH,
        clone_timeout_seconds: int = REPOSITORY_CLONE_TIMEOUT_SECONDS,
    ):
        self.workspace_root = Path(workspace_root)
        self.allowed_schemes = tuple(s.lower() for s in allowed_schemes)
        self.allowed_hosts = (
            tuple(h.lower() for h in allowed_hosts) if allowed_hosts is not None else None
        )
        self.allow_local_paths = allow_local_paths
        self.clone_depth = clone_depth
        self.clone_timeout_seconds = clone_timeout_seconds

    def _validate_repository_id(self, repository_id: int) -> None:
        if isinstance(repository_id, bool) or not isinstance(repository_id, int):
            raise ValueError("Repository ID must be an integer")
        if repository_id < 1:
            raise ValueError("Repository ID must be a positive integer")

    def _assert_within_workspace(self, repository_path: Path) -> None:
        workspace_root = self.workspace_root.resolve()
        # Reject symlinked segments between workspace_root and target before resolving.
        candidate = repository_path
        while candidate != self.workspace_root and candidate != candidate.parent:
            if candidate.is_symlink():
                raise ValueError("Repository destination cannot traverse symlinks")
            candidate = candidate.parent

        resolved_path = repository_path.resolve()
        if resolved_path != workspace_root and workspace_root not in resolved_path.parents:
            raise ValueError("Repository destination escapes the workspace root")

    def _validate_remote_host(self, hostname: str) -> None:
        host = hostname.lower().rstrip(".")
        if not host:
            raise ValueError("Repository URL must include a valid hostname")
        if host in {"localhost", "localhost.localdomain"} or host.endswith(".local"):
            raise ValueError("Repository host is not allowed")

        if self.allowed_hosts and host not in self.allowed_hosts:
            raise ValueError(
                f"Disallowed repository host: '{host}'. "
                f"Allowed hosts: {', '.join(self.allowed_hosts)}"
            )

        # Check IP literals directly.
        try:
            ip_obj = ipaddress.ip_address(host)
        except ValueError:
            ip_obj = None

        if ip_obj is not None:
            if _is_disallowed_ip(ip_obj):
                raise ValueError("Repository URL cannot target private or internal IP addresses")
            return

        # Resolve DNS and verify no returned address points to an internal/private network.
        try:
            addr_info = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
        except socket.gaierror as exc:
            raise ValueError(f"Unable to resolve repository host: '{host}'") from exc

        for entry in addr_info:
            raw_ip = entry[4][0]
            try:
                resolved_ip = ipaddress.ip_address(raw_ip)
            except ValueError:
                continue
            if _is_disallowed_ip(resolved_ip):
                raise ValueError("Repository URL resolves to a disallowed private network address")

    def _is_local_path_source(self, repository_url: str) -> bool:
        parsed = urlparse(repository_url)
        # Windows drive letters (e.g. C:\repo) parse as a 1-character scheme.
        if parsed.scheme and len(parsed.scheme) > 1:
            return False
        return Path(repository_url).exists()

    def _validate_repository_source(self, repository_url: str) -> bool:
        if not isinstance(repository_url, str) or not repository_url.strip():
            raise ValueError("Repository URL cannot be empty")
        if repository_url.strip().startswith("-"):
            raise ValueError("Repository URL cannot start with '-'")

        if self._is_local_path_source(repository_url):
            if not self.allow_local_paths:
                raise ValueError(
                    "Local filesystem repository paths are disabled. "
                    "Use an allowed remote HTTPS URL."
                )
            local_path = Path(repository_url)
            if not local_path.is_dir():
                raise ValueError("Local repository path must be a directory")
            return True

        parsed_url = urlparse(repository_url)
        scheme = parsed_url.scheme.lower()

        if scheme not in self.allowed_schemes:
            raise ValueError(
                f"Unsupported repository URL scheme: '{scheme}'. "
                f"Allowed schemes: {', '.join(self.allowed_schemes)}"
            )

        if parsed_url.username or parsed_url.password:
            raise ValueError("Repository URLs containing embedded credentials are not allowed")

        if not parsed_url.hostname:
            raise ValueError("Invalid repository URL: missing hostname")

        self._validate_remote_host(parsed_url.hostname)
        return False

    def _validate_clone_depth(self) -> None:
        if self.clone_depth is None:
            return
        if isinstance(self.clone_depth, bool) or not isinstance(self.clone_depth, int):
            raise ValueError("Clone depth must be an integer")
        if self.clone_depth < 1:
            raise ValueError("Clone depth must be a positive integer")

    def _validate_timeout(self) -> None:
        if (
            isinstance(self.clone_timeout_seconds, bool)
            or not isinstance(self.clone_timeout_seconds, int)
            or self.clone_timeout_seconds < 1
        ):
            raise ValueError("Clone timeout must be a positive integer")

    def _build_git_env(self, *, is_local: bool) -> dict[str, str]:
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": os.environ.get("HOME", os.environ.get("USERPROFILE", "")),
            "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_ASKPASS": "",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_ALLOW_PROTOCOL": "file:https:http" if is_local else ":".join(self.allowed_schemes),
        }
        return {
            k: v for k, v in env.items() if v != "" or k in {"GIT_ASKPASS", "GIT_TERMINAL_PROMPT"}
        }

    def _build_clone_command(
        self,
        repository_url: str,
        repository_path: Path,
        branch: str | None = None,
        *,
        is_local: bool = False,
    ) -> list[str]:
        command = [
            "git",
            "clone",
            "-c",
            "core.symlinks=false",
            "-c",
            f"core.hooksPath={os.devnull}",
            "-c",
            f"protocol.file.allow={'always' if is_local else 'never'}",
            "-c",
            "http.followRedirects=false",
            "--no-recurse-submodules",
        ]

        if self.clone_depth is not None:
            command.extend(["--depth", str(self.clone_depth)])

        if branch is not None:
            command.extend(["--single-branch", "--branch", branch])

        command.extend(["--", repository_url, str(repository_path)])
        return command

    def safe_remove_workspace_path(self, repository_path: Path) -> None:
        """Delete a repository workspace directory only if strictly inside workspace_root."""
        workspace_root = self.workspace_root.resolve()
        # Never follow a symlink target when deleting workspace artifacts.
        if repository_path.is_symlink():
            raise ValueError("Refusing to remove symlink workspace path")
        target = repository_path.resolve()
        if target == workspace_root or workspace_root not in target.parents:
            raise ValueError("Refusing to remove path outside workspace root")
        if target.exists():
            shutil.rmtree(target)

    def cleanup_stale_attempts(self, repository_id: int, keep_attempt_id: str) -> None:
        """Best-effort removal of superseded attempt dirs, leaving keep_attempt_id untouched."""
        self._validate_repository_id(repository_id)
        keep_id = validate_attempt_id(keep_attempt_id)
        attempts_dir = self.workspace_root / str(repository_id) / "attempts"
        if not attempts_dir.exists() or attempts_dir.is_symlink():
            return
        self._assert_within_workspace(attempts_dir)
        for child in attempts_dir.iterdir():
            if child.name == keep_id or child.is_symlink():
                continue
            try:
                self.safe_remove_workspace_path(child)
            except (OSError, ValueError):
                continue

    def _clone(
        self,
        repository_url: str,
        repository_path: Path,
        branch: str | None = None,
        *,
        is_local: bool = False,
    ) -> None:
        command = self._build_clone_command(
            repository_url,
            repository_path,
            branch=branch,
            is_local=is_local,
        )
        env = self._build_git_env(is_local=is_local)

        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=self.clone_timeout_seconds,
                env=env,
                shell=False,
            )
        except subprocess.TimeoutExpired as exc:
            if repository_path.exists():
                self.safe_remove_workspace_path(repository_path)
            raise RuntimeError(
                f"Repository clone timed out after {self.clone_timeout_seconds}s"
            ) from exc

        if result.returncode != 0:
            if repository_path.exists():
                self.safe_remove_workspace_path(repository_path)
            stderr = sanitize_error_text(result.stderr, self.workspace_root)
            safe_url = sanitize_error_text(repository_url)
            raise RuntimeError(f"Repository clone failed for {safe_url}: {stderr}")

    def get_commit_sha(self, repository_path: Path) -> str | None:
        """Resolve HEAD commit SHA for a cloned repository without shell execution."""
        try:
            result = subprocess.run(
                ["git", "-C", str(repository_path), "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                timeout=10,
                env=self._build_git_env(is_local=True),
                shell=False,
            )
        except (subprocess.SubprocessError, OSError):
            return None

        if result.returncode != 0:
            return None
        sha = result.stdout.strip()
        if re.fullmatch(r"[0-9a-fA-F]{40,64}", sha):
            return sha.lower()
        return None

    def acquire(
        self,
        repository_url: str,
        repository_id: int | None = None,
        branch: str | None = None,
        attempt_id: str | None = None,
    ) -> Path:
        is_local = self._validate_repository_source(repository_url)
        self._validate_clone_depth()
        self._validate_timeout()

        validated_branch = validate_branch_name(branch) if branch is not None else None
        validated_attempt_id = validate_attempt_id(attempt_id) if attempt_id is not None else None

        if repository_id is not None:
            self._validate_repository_id(repository_id)
            if validated_attempt_id is not None:
                # Isolate each processing attempt in its own directory so stale or
                # superseded attempts can never collide with or delete an active clone.
                repository_path = (
                    self.workspace_root / str(repository_id) / "attempts" / validated_attempt_id
                )
            else:
                repository_path = self.workspace_root / str(repository_id)
        else:
            parsed_url = urlparse(repository_url)
            repository_name = Path(parsed_url.path).stem
            if not repository_name:
                raise ValueError("Invalid repository URL")
            repository_path = self.workspace_root / repository_name

        self._assert_within_workspace(repository_path)

        if repository_path.exists():
            raise FileExistsError(f"Repository destination already exists: {repository_path}")

        repository_path.parent.mkdir(parents=True, exist_ok=True)
        self._assert_within_workspace(repository_path.parent)
        self._clone(
            repository_url,
            repository_path,
            branch=validated_branch,
            is_local=is_local,
        )
        return repository_path
