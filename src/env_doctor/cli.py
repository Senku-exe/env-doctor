"""Command-line interface for env-doctor."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from . import __version__
from .parser import check_duplicates_and_empty, check_parity, parse_env_file
from .secrets import scan_secrets


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="env-doctor",
        description="Zero-dependency .env parser, parity checker, and secret-pattern linter.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="Check a .env file against a .env.example template.")
    check.add_argument("env_file", help="Path to actual .env file.")
    check.add_argument("--example", required=True, help="Path to .env.example template.")
    check.add_argument("--allow-extra", action="store_true", help="Ignore extra keys not in template.")
    check.add_argument("--allow-empty", action="store_true", help="Allow empty values in .env file.")
    check.add_argument("--ignore-key", action="append", default=[], help="Ignore specific key name(s) during check.")
    check.add_argument("--format", choices=("text", "json", "markdown"), default="text", help="Output format.")

    sec = sub.add_parser("check-secrets", help="Scan .env files for high-confidence secret patterns.")
    sec.add_argument("env_files", nargs="+", help="Paths to .env files to scan.")
    sec.add_argument("--format", choices=("text", "json"), default="text", help="Output format.")

    diff_p = sub.add_parser("diff", help="Show key-level diff between two .env files without printing values.")
    diff_p.add_argument("left", help="First .env file.")
    diff_p.add_argument("right", help="Second .env file.")
    diff_p.add_argument("--format", choices=("text", "json"), default="text", help="Output format.")

    sort_p = sub.add_parser("sort", help="Output keys sorted alphabetically or verify sort order.")
    sort_p.add_argument("env_file", help="Path to .env file.")
    sort_p.add_argument("--check", action="store_true", help="Exit 1 if file is not sorted by key.")

    gen_p = sub.add_parser("generate-example", help="Generate a redacted .env.example template from a .env file.")
    gen_p.add_argument("env_file", help="Path to source .env file.")
    gen_p.add_argument("--output", default=None, help="Optional output path (defaults to stdout).")

    stats_p = sub.add_parser("stats", help="Print key count, empty count, quoted count, and duplicate count.")
    stats_p.add_argument("env_file", help="Path to .env file.")
    stats_p.add_argument("--format", choices=("text", "json"), default="text", help="Output format.")

    fmt_p = sub.add_parser("check-format", help="Check .env formatting rules (trailing spaces, lowercase keys).")
    fmt_p.add_argument("env_file", help="Path to .env file.")

    get_p = sub.add_parser("get", help="Look up a single key value from a .env file.")
    get_p.add_argument("env_file", help="Path to .env file.")
    get_p.add_argument("key", help="Environment variable key name.")

    exp_p = sub.add_parser("export-json", help="Export a .env file as sorted JSON.")
    exp_p.add_argument("env_file", help="Path to .env file.")

    keys_p = sub.add_parser("keys", help="List unique keys defined in a .env file.")
    keys_p.add_argument("env_file", help="Path to .env file.")
    keys_p.add_argument("--format", choices=("text", "json"), default="text", help="Output format.")

    hk_p = sub.add_parser("has-key", help="Exit 0 if a key is defined in a .env file, else 1.")
    hk_p.add_argument("env_file", help="Path to .env file.")
    hk_p.add_argument("key", help="Key name to check.")
    hk_p.add_argument("--format", choices=("text", "json"), default="text", help="Output format.")

    cc_p = sub.add_parser("comment-count", help="Count comment lines (#...) in a .env file.")
    cc_p.add_argument("env_file", help="Path to .env file.")

    bc_p = sub.add_parser("blank-count", help="Count blank lines in a .env file.")
    bc_p.add_argument("env_file", help="Path to .env file.")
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

        ignored = set(args.ignore_key)
        if ignored:
            actual = [e for e in actual if e.key not in ignored]
            example = [e for e in example if e.key not in ignored]
        issues = (
            actual_issues
            + example_issues
            + check_duplicates_and_empty(actual, allow_empty=args.allow_empty)
            + check_parity(actual, example, allow_extra=args.allow_extra)
        )
        if not issues:
            if args.format == "json":
                print(json.dumps({"ok": True, "issues": [], "keys": len(actual)}, indent=2))
            elif args.format == "markdown":
                print(f"### env-doctor: PASS\n\n`{args.env_file}` matches `{args.example}` ({len(actual)} keys).")
            else:
                print(f"OK: {args.env_file} matches {args.example} ({len(actual)} keys).")
            return 0
        if args.format == "json":
            print(json.dumps({"ok": False, "issues": [i.to_dict() for i in issues]}, indent=2))
        elif args.format == "markdown":
            lines = ["### env-doctor: FAIL", "", "| Code | Key | Message |", "| :--- | :--- | :--- |"]
            for issue in issues:
                lines.append(f"| `{issue.code}` | `{issue.key or '-'}` | {issue.message} |")
            print("\n".join(lines))
        else:
            for issue in issues:
                print(f"[{issue.code}] {issue.message}", file=sys.stderr)
        return 1

    if args.command == "check-secrets":
        all_issues = []
        for path in args.env_files:
            try:
                entries, parse_issues = parse_env_file(path)
            except FileNotFoundError as exc:
                print(f"error: {exc}", file=sys.stderr)
                return 2
            all_issues.extend(parse_issues + scan_secrets(entries))
        if not all_issues:
            if args.format == "json":
                print(json.dumps({"ok": True, "issues": [], "files": len(args.env_files)}, indent=2))
            else:
                print(f"OK: no secret patterns detected across {len(args.env_files)} file(s).")
            return 0
        if args.format == "json":
            print(json.dumps({"ok": False, "issues": [i.to_dict() for i in all_issues]}, indent=2))
        else:
            for issue in all_issues:
                print(f"[{issue.code}] {issue.message}", file=sys.stderr)
        return 1

    if args.command == "diff":
        try:
            left_entries, _ = parse_env_file(args.left)
            right_entries, _ = parse_env_file(args.right)
        except FileNotFoundError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        left_keys = {e.key for e in left_entries}
        right_keys = {e.key for e in right_entries}
        only_left = sorted(left_keys - right_keys)
        only_right = sorted(right_keys - left_keys)
        if not only_left and not only_right:
            if args.format == "json":
                print(json.dumps({"match": True, "only_left": [], "only_right": []}, indent=2))
            else:
                print(f"OK: {args.left} and {args.right} define the exact same {len(left_keys)} key(s).")
            return 0
        if args.format == "json":
            print(json.dumps({"match": False, "only_left": only_left, "only_right": only_right}, indent=2))
        else:
            for key in only_left:
                print(f"- {key} (only in {args.left})")
            for key in only_right:
                print(f"+ {key} (only in {args.right})")
        return 1

    if args.command == "sort":
        try:
            entries, parse_issues = parse_env_file(args.env_file)
        except FileNotFoundError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        if parse_issues:
            for issue in parse_issues:
                print(f"[{issue.code}] {issue.message}", file=sys.stderr)
            return 1
        keys = [e.key for e in entries]
        sorted_entries = sorted(entries, key=lambda e: e.key)
        if args.check:
            if keys == [e.key for e in sorted_entries]:
                print(f"OK: {args.env_file} is sorted ({len(entries)} keys).")
                return 0
            print(f"UNSORTED: {args.env_file} keys are not in alphabetical order.", file=sys.stderr)
            return 1
        for entry in sorted_entries:
            val = f'"{entry.value}"' if entry.quoted else entry.value
            print(f"{entry.key}={val}")
        return 0

    if args.command == "generate-example":
        try:
            entries, parse_issues = parse_env_file(args.env_file)
        except FileNotFoundError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        if parse_issues:
            for issue in parse_issues:
                print(f"[{issue.code}] {issue.message}", file=sys.stderr)
            return 1
        seen: set[str] = set()
        lines: list[str] = []
        for entry in entries:
            if entry.key not in seen:
                seen.add(entry.key)
                lines.append(f"{entry.key}=")
        content = "\n".join(lines) + ("\n" if lines else "")
        if args.output:
            Path(args.output).write_text(content, encoding="utf-8")
            print(f"Wrote redacted template ({len(lines)} keys) -> {args.output}")
        else:
            print(content, end="")
        return 0

    if args.command == "stats":
        try:
            entries, parse_issues = parse_env_file(args.env_file)
        except FileNotFoundError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        keys = [e.key for e in entries]
        payload = {
            "file": args.env_file,
            "total_entries": len(entries),
            "unique_keys": len(set(keys)),
            "duplicate_keys": len(keys) - len(set(keys)),
            "empty_values": sum(1 for e in entries if e.value == ""),
            "quoted_values": sum(1 for e in entries if e.quoted),
            "syntax_issues": len(parse_issues),
        }
        if args.format == "json":
            print(json.dumps(payload, indent=2, sort_keys=True))
        else:
            for k, v in payload.items():
                print(f"{k}: {v}")
        return 0

    if args.command == "check-format":
        path = Path(args.env_file)
        if not path.exists():
            print(f"error: {path} not found", file=sys.stderr)
            return 2
        problems: list[str] = []
        for idx, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if line != line.rstrip(" \t"):
                problems.append(f"Line {idx}: trailing whitespace.")
            stripped = line.strip()
            if stripped and not stripped.startswith("#") and "=" in stripped:
                key = stripped.split("=", 1)[0].removeprefix("export ").strip()
                if key != key.upper():
                    problems.append(f"Line {idx}: non-uppercase key {key!r}.")
        if not problems:
            print(f"OK: {path} passed format checks.")
            return 0
        for msg in problems:
            print(msg, file=sys.stderr)
        return 1

    if args.command == "get":
        try:
            entries, _ = parse_env_file(args.env_file)
        except FileNotFoundError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        values = {e.key: e.value for e in entries}
        if args.key not in values:
            print(f"error: key {args.key!r} not found", file=sys.stderr)
            return 1
        print(values[args.key])
        return 0

    if args.command == "export-json":
        try:
            entries, parse_issues = parse_env_file(args.env_file)
        except FileNotFoundError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        if parse_issues:
            for issue in parse_issues:
                print(f"[{issue.code}] {issue.message}", file=sys.stderr)
            return 1
        data = {e.key: e.value for e in entries}
        print(json.dumps(data, indent=2, sort_keys=True))
        return 0

    if args.command == "keys":
        try:
            entries, _ = parse_env_file(args.env_file)
        except FileNotFoundError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        keys = sorted({e.key for e in entries})
        if args.format == "json":
            print(json.dumps(keys, indent=2))
        else:
            for key in keys:
                print(key)
        return 0

    if args.command == "has-key":
        try:
            entries, _ = parse_env_file(args.env_file)
        except FileNotFoundError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        found = any(e.key == args.key for e in entries)
        if args.format == "json":
            print(json.dumps({"key": args.key, "present": found}, indent=2))
        return 0 if found else 1

    if args.command == "comment-count":
        path = Path(args.env_file)
        if not path.exists():
            print(f"error: {path} not found", file=sys.stderr)
            return 2
        count = sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip().startswith("#"))
        print(count)
        return 0

    if args.command == "blank-count":
        path = Path(args.env_file)
        if not path.exists():
            print(f"error: {path} not found", file=sys.stderr)
            return 2
        count = sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip() == "")
        print(count)
        return 0
    return 2
