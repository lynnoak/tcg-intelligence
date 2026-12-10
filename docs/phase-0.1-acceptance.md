# Phase 0.1 acceptance report

Status: **pending full test validation in the sandbox**. The project structure, disabled source registry, configuration, documentation, CI workflow, and requested dependencies are present. No source investigation or collection has been performed.

## Validation on 2026-12-10

- `git status` succeeded; there are no commits. The initial project files are untracked.
- `uv sync --locked` succeeded with an isolated temporary cache and offline mode: 110 packages resolved and 107 checked. The default cache returned Windows access denied when the sandbox attempted to acquire its lock.
- Python 3.12.16 and the offline environment check succeeded, including an in-memory DuckDB query and all four data directories.
- `uv run ruff check .` and `uv run ruff format --check .` succeeded with the temporary uv cache.
- The sandbox test run collected four tests: two passed, and two failed during pytest's `tmp_path` setup with permission denied when creating a lock. A fresh explicit base directory under both the system temporary directory and the workspace also failed. These errors occur before the affected application tests execute; they do not establish an application failure. A previous run outside this sandbox passed all four tests, but does not replace sandbox validation.
- No static type checker is configured. The original Phase 0.1 requirements did not require one.

## Sandbox cache and temporary files

For a previously synchronized environment, this session-scoped PowerShell setup avoids the inaccessible default uv cache without changing global configuration:

```powershell
$env:UV_CACHE_DIR = Join-Path $env:TEMP 'tcg-acceptance-uv-cache'
$env:UV_OFFLINE = '1'
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run pytest -v
```

Offline synchronization requires the dependencies to already be installed or available in that cache. The temporary-cache setting resolves the observed uv lock issue; it does not resolve pytest's directory permissions. No safe sandbox-local workaround for that issue was verified. Investigate sandbox temporary-directory ownership and access through the environment administrator without weakening system-wide security.

To validate in the normal local PowerShell environment, where the user has confirmed uv works, run:

```powershell
uv sync --locked
uv run python --version
uv run python scripts/check_environment.py
uv run ruff check .
uv run ruff format --check .
uv run pytest -v
```

The earlier sandbox diagnostic created a workspace directory named `.pytest-tmp-76593e4eebb24a20b4ed2556fffca1df`. Its removal was denied inside the sandbox. It is ignored by Git; check and remove it locally if it still exists. Do not follow links or remove unrelated files.

## Initial commit review

The ignore rules exclude virtual environments, `.env` and alternate `.env.*` files (except `.env.example`), common caches, pytest temporary directories, build and distribution output, local databases, and data-directory contents except their `.gitkeep` files. Sample data is also ignored until explicitly approved.

The current untracked file list contains the intended project files and placeholders; the example notebook contains labeled synthetic data and no output. A simple scan of those files found no common literal credential markers. This scan is not a guarantee that every possible secret would be detected, and ignore rules do not prevent force-adding files. Review the staged diff and file list before committing.

Recommended initial commit message: `Initialize Phase 0.1 project environment`. Phase 0.2 should begin only after acceptance and explicit authorization.
