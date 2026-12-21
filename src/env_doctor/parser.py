"""Strict .env parsing and parity checking using Python's standard library."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

KEY_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


@dataclass(frozen=True)
class EnvEntry:
    """Single key/value assignment parsed from a .env file."""

    key: str
    value: str
    line_no: int
    quoted: bool = False


@dataclass(frozen=True)
class EnvIssue:
    """Validation or parity finding emitted by env-doctor."""

    code: str
    message: str
    line_no: int | None = None
    key: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "code": self.code,
            "message": self.message,
            "line_no": self.line_no,
            "key": self.key,
        }


def parse_env_text(text: str) -> tuple[list[EnvEntry], list[EnvIssue]]:
    """Parse .env file text into entries and syntax issues."""
    entries: list[EnvEntry] = []
    issues: list[EnvIssue] = []

    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if "=" not in line:
            issues.append(EnvIssue("SYNTAX_ERROR", f"Line {line_no}: missing '=' delimiter.", line_no=line_no))
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        if not KEY_PATTERN.match(key):
            issues.append(EnvIssue("INVALID_KEY", f"Line {line_no}: invalid key name {key!r}.", line_no=line_no, key=key))
            continue

        value = value.strip()
        quoted = False
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            quoted = True
            value = value[1:-1]
        elif value.startswith(("'", '"')):
            issues.append(EnvIssue("UNCLOSED_QUOTE", f"Line {line_no}: unclosed quote for {key!r}.", line_no=line_no, key=key))
            continue

        entries.append(EnvEntry(key=key, value=value, line_no=line_no, quoted=quoted))

    return entries, issues


def parse_env_file(path: str | Path) -> tuple[list[EnvEntry], list[EnvIssue]]:
    """Read and parse a .env file from disk."""
    file_path = Path(path)
    return parse_env_text(file_path.read_text(encoding="utf-8"))


def check_parity(
    actual: list[EnvEntry],
    example: list[EnvEntry],
    *,
    allow_extra: bool = False,
) -> list[EnvIssue]:
    """Compare keys in an actual .env file against a .env.example template."""
    actual_keys = {e.key for e in actual}
    example_keys = {e.key for e in example}
    issues: list[EnvIssue] = []

    for key in sorted(example_keys - actual_keys):
        issues.append(EnvIssue("MISSING_KEY", f"Missing required key {key!r} from template.", key=key))
    if not allow_extra:
        for key in sorted(actual_keys - example_keys):
            issues.append(EnvIssue("EXTRA_KEY", f"Undocumented extra key {key!r} not in template.", key=key))
    return issues


def check_duplicates_and_empty(entries: list[EnvEntry], *, allow_empty: bool = False) -> list[EnvIssue]:
    """Detect duplicate keys and optionally empty values in a parsed env file."""
    seen: dict[str, int] = {}
    issues: list[EnvIssue] = []
    for entry in entries:
        if entry.key in seen:
            issues.append(
                EnvIssue(
                    "DUPLICATE_KEY",
                    f"Line {entry.line_no}: duplicate key {entry.key!r} (first defined on line {seen[entry.key]}).",
                    line_no=entry.line_no,
                    key=entry.key,
                )
            )
        else:
            seen[entry.key] = entry.line_no
        if not allow_empty and entry.value == "":
            issues.append(
                EnvIssue(
                    "EMPTY_VALUE",
                    f"Line {entry.line_no}: empty value for key {entry.key!r}.",
                    line_no=entry.line_no,
                    key=entry.key,
                )
            )
    return issues
