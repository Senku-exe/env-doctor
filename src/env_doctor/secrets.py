"""Offline regex linter for accidental secrets in committed .env templates."""

from __future__ import annotations

import re

from .parser import EnvEntry, EnvIssue

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("AWS_ACCESS_KEY", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GITHUB_TOKEN", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("PRIVATE_KEY_HEADER", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("STRIPE_LIVE_KEY", re.compile(r"\bsk_live_[A-Za-z0-9]{16,}\b")),
    ("SLACK_TOKEN", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
)


def scan_secrets(entries: list[EnvEntry]) -> list[EnvIssue]:
    """Scan parsed env entries for high-confidence secret patterns."""
    issues: list[EnvIssue] = []
    for entry in entries:
        for rule_name, pattern in SECRET_PATTERNS:
            if pattern.search(entry.value):
                issues.append(
                    EnvIssue(
                        f"SECRET_{rule_name}",
                        f"Line {entry.line_no}: key {entry.key!r} matches secret pattern {rule_name}.",
                        line_no=entry.line_no,
                        key=entry.key,
                    )
                )
    return issues
