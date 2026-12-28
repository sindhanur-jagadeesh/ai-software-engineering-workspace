# Security Considerations

This backend is designed to ingest and statically analyze untrusted Git repositories without executing repository code.

## Implemented Protections

### URL Validation & SSRF Mitigation
- Default allowed URL scheme is `https` only (`REPOSITORY_ALLOWED_SCHEMES`).
- URLs with embedded credentials (`user:pass@host`) are rejected.
- Default host allowlist restricts remote cloning to public Git hosts (`github.com`, `gitlab.com`, `bitbucket.org`, configurable via `REPOSITORY_ALLOWED_HOSTS`).
- Localhost, `.local` domains, IP literals in private/loopback/link-local/multicast/reserved/unspecified ranges, and DNS resolutions pointing to those ranges are rejected.
- Arbitrary local filesystem repository paths are disabled by default (`REPOSITORY_ALLOW_LOCAL_PATHS=false`) and should only be enabled for controlled local development or test fixtures.

### Safe Git Execution
- Git commands are executed using explicit argument lists with `shell=False`.
- Option terminator `--` separates flags from repository URLs and destination paths.
- Branch names are strictly validated against an allowlist regex rejecting leading `-`, `..`, `//`, `@{`, `.lock`, spaces, and control characters.
- Hardened clone options disable symlink creation (`core.symlinks=false`), disable hooks (`core.hooksPath=os.devnull`), disable recursive submodules (`--no-recurse-submodules`), disable HTTP redirects (`http.followRedirects=false`), and restrict `protocol.file.allow`.
- Environment passed to Git sets `GIT_TERMINAL_PROMPT=0`, `GIT_ASKPASS=""`, `GIT_CONFIG_NOSYSTEM=1`, and restricted `GIT_ALLOW_PROTOCOL`.
- Shallow cloning (`REPOSITORY_CLONE_DEPTH=1`) and explicit subprocess timeouts (`REPOSITORY_CLONE_TIMEOUT_SECONDS=60`) limit resource consumption. Partial directories are removed safely on failure or timeout.

### Workspace Containment & Scanning Limits
- Each repository processing attempt is isolated in `<REPOSITORY_WORKSPACE_ROOT>/<repository_id>/attempts/<attempt_id>`, preventing stale or superseded attempts from deleting or modifying another attempt's workspace. `attempt_id` is validated against a strict safe regex.
- Resolved destination paths and scanned file paths are verified to stay strictly within their respective roots, and symlink path components are rejected before resolution or deletion.
- Docker Compose binds the API port exclusively to `127.0.0.1:8000:8000` by default since authentication is not yet implemented.
- Symlinks (both files and parent directory components) are skipped to prevent escaping the repository root.
- Excluded directories include `.git`, `__pycache__`, `node_modules`, `.venv`, `venv`, `env`, `build`, `dist`, caches, and coverage artifacts.
- Sensitive filenames (`.env`, `.env.*` except `.env.example`, `id_rsa`, `id_ed25519`, `credentials.json`, `secrets.json`, `.npmrc`, `.pypirc`, `.netrc`) and key/certificate extensions (`.pem`, `.key`, `.p12`, `.pfx`, `.jks`, `.kdbx`, `.ppk`, `.keystore`) are skipped.
- Binary files (null-byte heuristic) and non-UTF-8 files are skipped safely; Python `SyntaxError` is captured as per-file metadata without failing the entire run.
- Configurable bounds protect CPU/disk/database usage: `MAX_FILE_SIZE_BYTES`, `MAX_FILE_COUNT`, `MAX_TOTAL_REPO_BYTES`, `MAX_FILE_SUMMARIES_STORED`, and `MAX_SYMBOLS_PER_FILE`.

### Error Sanitization & Secret Handling
- Error messages returned by Git or persisted to `processing_error` strip embedded URL credentials and replace the local workspace root path with `<workspace>`.
- Raw file contents and secrets are never persisted in PostgreSQL.
- `.gitignore` and `.dockerignore` exclude `.env` files, cloned repositories, local databases, caches, and coverage artifacts.

### Test Database Safety
- `backend/app/tests/test_database.py` validates `TEST_DATABASE_URL` before any destructive `drop_all()` call.
- Tests fail closed if `TEST_DATABASE_URL` is missing, matches `DATABASE_URL`, uses an unsupported scheme, or targets a database whose name does not indicate a test database (or `:memory:` for SQLite).

## Known Security Limitations

- **No authentication or authorization yet**: This local demonstration API does **not** implement user authentication, API keys, tenant isolation, or rate limiting. **Do not expose this service to the public internet** without adding authentication, authorization, TLS termination, and request rate limiting.
- **DNS rebinding window**: Resolving DNS before invoking `git clone` reduces SSRF exposure, but a determined attacker controlling DNS could attempt rebinding between validation and clone. Production deployments ingesting untrusted URLs should additionally enforce egress firewall rules or a dedicated network-isolated proxy.
- **Synchronous resource footprint**: Large concurrent clones share the API process; production workloads should move cloning/analysis into isolated worker containers with cgroup CPU/memory/disk quotas.
