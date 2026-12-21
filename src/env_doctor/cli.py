"""Command-line interface for env-doctor."""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from .parser import check_duplicates_and_empty, check_parity, parse_env_file


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="env-doctor",
        description="Zero-dependency .env parser, parity checker, and secret-pattern linter.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="Check a .env file against a .env.example template.")
    check.add_argument("env_file", help="Path to actual .env file.")
    check.add_argument("--example", required=True, help="Path to .env.example template.")
    check.add_argument("--allow-extra", action="store_true", help="Ignore extra keys not in template.")
    check.add_argument("--allow-empty", action="store_true", help="Allow empty values in .env file.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "check":
        try:
            actual, actual_issues = parse_env_file(args.env_file)
            example, example_issues = parse_env_file(args.example)
        except FileNotFoundError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2

        issues = (
            actual_issues
            + example_issues
            + check_duplicates_and_empty(actual, allow_empty=args.allow_empty)
            + check_parity(actual, example, allow_extra=args.allow_extra)
        )
        if not issues:
            print(f"OK: {args.env_file} matches {args.example} ({len(actual)} keys).")
            return 0
        for issue in issues:
            print(f"[{issue.code}] {issue.message}", file=sys.stderr)
        return 1
    return 2
