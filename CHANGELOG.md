# Changelog

All notable changes to **env-doctor** are documented in this file.

## [0.2.0] - 2026-12-21

### Added
- Duplicate key and empty value checks (`--allow-empty`).
- Offline `check-secrets` linter for common credential patterns.
- `--format {text,json,markdown}` output on `check`.
- Key-only `diff` command that never prints secret values.
- Composite GitHub Action (`action.yml`).

## [0.1.0] - 2026-12-21

### Added
- Initial zero-dependency `.env` parser, parity checker, CLI, CI, and tests.
