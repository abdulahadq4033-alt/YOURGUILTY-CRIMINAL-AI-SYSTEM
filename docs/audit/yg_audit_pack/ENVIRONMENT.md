# Development Environment Audit

**Status:** PENDING REVALIDATION. Values below are historical observations from the AUD-001 handoff, not guaranteed current state.

## Historical observations

- Windows development environment.
- `uv` and CPython 3.12 were available through the audited shell.
- Node.js/npm/pnpm/npx were available.
- Docker CLI was present, but daemon access could not be verified because the audit shell encountered a permissions issue reading Docker configuration.
- Several planned tools/packages were not found on PATH or were not installed at audit time, including Ruff, pytest, import-linter, Semgrep, FFmpeg, Tesseract, FastAPI, LangGraph, and Qdrant client. Recheck before installing.
- Required environment variables were not present in the audited shell at that time. Never put secret values in this report.

## Revalidation checklist

- [ ] `uv --version`
- [ ] `uv python list` and confirm Python 3.12 interpreter
- [ ] `python --version` (use the selected interpreter, not a Windows Store alias)
- [ ] `node --version`, `npm --version`, `pnpm --version`
- [ ] `docker version` and `docker info` (record daemon availability separately)
- [ ] Check tool availability: `ruff --version`, `pytest --version`, `lint-imports --version`
- [ ] Check optional system tools only when their phase is reached: `ffmpeg -version`, `tesseract --version`
- [ ] Record installed Python package versions from the project environment
- [ ] Record whether required environment variable names are configured; never record their values

## Evidence template

| Check | Command | Observed result | Version | Pass/Fail/Blocked | Evidence |
|---|---|---|---|---|---|
| Python | | | | | |
| uv | | | | | |
| Node | | | | | |
| Docker daemon | | | | | |
| Ruff | | | | | |
| pytest | | | | | |
| import-linter | | | | | |
