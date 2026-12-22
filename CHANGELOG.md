# Changelog

All notable changes to **env-doctor** are documented in this file.

## [0.5.0] - 2026-12-23

### Added
- `keys`, `has-key`, `comment-count`, and `blank-count` subcommands.
- `--format json` on `check-secrets`, `diff`, `keys`, and `has-key`, plus `--version` flag.

## [0.4.0] - 2026-12-22

### Added
- `env-doctor check-format <file>` checking trailing whitespace and uppercase keys.
- `env-doctor get <file> <key>` single-key lookup command.
- `env-doctor export-json <file>` exporting parsed variables as sorted JSON.
- `CONTRIBUTING.md`, `SECURITY.md`, and SPDX `pyproject.toml` metadata.

## [0.3.0] - 2026-12-22

### Added
- `env-doctor sort <file> [--check]` for canonical alphabetical key ordering.
- `env-doctor generate-example <file> [--output PATH]` to create redacted `.env.example` templates.
- `env-doctor stats <file> --format {text,json}` summarizing entry, duplicate, empty, and quoted counts.
- Repeatable `--ignore-key` filter on `env-doctor check`.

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
