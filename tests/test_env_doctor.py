"""Unit tests for env-doctor."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from env_doctor.cli import main
from env_doctor.parser import check_duplicates_and_empty, check_parity, parse_env_text


class TestParserAndParity(unittest.TestCase):
    def test_parse_valid_and_comments(self) -> None:
        text = '# comment\nexport API_URL="https://example.com"\nDEBUG=true\n'
        entries, issues = parse_env_text(text)
        self.assertEqual(issues, [])
        self.assertEqual([(e.key, e.value, e.quoted) for e in entries], [("API_URL", "https://example.com", True), ("DEBUG", "true", False)])

    def test_parse_syntax_errors(self) -> None:
        _, issues = parse_env_text("BADLINE\n123=val\nFOO=\"unclosed\n")
        codes = [i.code for i in issues]
        self.assertEqual(codes, ["SYNTAX_ERROR", "INVALID_KEY", "UNCLOSED_QUOTE"])

    def test_parity_check(self) -> None:
        actual, _ = parse_env_text("A=1\nEXTRA=2\n")
        example, _ = parse_env_text("A=\nB=\n")
        codes = [i.code for i in check_parity(actual, example)]
        self.assertEqual(codes, ["MISSING_KEY", "EXTRA_KEY"])
        codes_allow = [i.code for i in check_parity(actual, example, allow_extra=True)]
        self.assertEqual(codes_allow, ["MISSING_KEY"])

    def test_cli_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_f = Path(tmp) / ".env"
            ex_f = Path(tmp) / ".env.example"
            env_f.write_text("PORT=8080\nHOST=localhost\n", encoding="utf-8")
            ex_f.write_text("PORT=\nHOST=\n", encoding="utf-8")
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["check", str(env_f), "--example", str(ex_f)]), 0)
            self.assertIn("OK:", out.getvalue())

            env_f.write_text("PORT=8080\n", encoding="utf-8")
            err = io.StringIO()
            with redirect_stderr(err):
                self.assertEqual(main(["check", str(env_f), "--example", str(ex_f)]), 1)
            self.assertIn("MISSING_KEY", err.getvalue())

    def test_duplicates_and_empty_checks(self) -> None:
        entries, _ = parse_env_text("A=1\nA=2\nEMPTY=\n")
        codes = [i.code for i in check_duplicates_and_empty(entries)]
        self.assertEqual(codes, ["DUPLICATE_KEY", "EMPTY_VALUE"])
        codes_allow = [i.code for i in check_duplicates_and_empty(entries, allow_empty=True)]
        self.assertEqual(codes_allow, ["DUPLICATE_KEY"])

    def test_check_secrets_command(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            clean = Path(tmp) / "clean.env"
            clean.write_text("APP_NAME=demo\nAPI_KEY=replace-me\n", encoding="utf-8")
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["check-secrets", str(clean)]), 0)
            out_j = io.StringIO()
            with redirect_stdout(out_j):
                self.assertEqual(main(["check-secrets", str(clean), "--format", "json"]), 0)
            self.assertTrue(json.loads(out_j.getvalue())["ok"])

            leaked = Path(tmp) / "leaked.env"
            # Construct synthetic token dynamically to avoid static secret scanner noise.
            fake_key = "AKIA" + ("0123456789ABCDEF")
            leaked.write_text(f"AWS_ACCESS_KEY_ID={fake_key}\n", encoding="utf-8")
            err = io.StringIO()
            with redirect_stderr(err):
                self.assertEqual(main(["check-secrets", str(leaked)]), 1)
            self.assertIn("SECRET_AWS_ACCESS_KEY", err.getvalue())

    def test_check_json_and_markdown_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_f = Path(tmp) / ".env"
            ex_f = Path(tmp) / ".env.example"
            env_f.write_text("PORT=8080\n", encoding="utf-8")
            ex_f.write_text("PORT=\nHOST=\n", encoding="utf-8")

            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["check", str(env_f), "--example", str(ex_f), "--format", "json"]), 1)
            data = json.loads(out.getvalue())
            self.assertFalse(data["ok"])
            self.assertEqual(data["issues"][0]["code"], "MISSING_KEY")

            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["check", str(env_f), "--example", str(ex_f), "--format", "markdown"]), 1)
            self.assertIn("### env-doctor: FAIL", out.getvalue())

    def test_diff_command_never_prints_values(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            left = Path(tmp) / "a.env"
            right = Path(tmp) / "b.env"
            left.write_text("SHARED=s1\nOLD_KEY=super-secret-left\n", encoding="utf-8")
            right.write_text("SHARED=s2\nNEW_KEY=super-secret-right\n", encoding="utf-8")
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["diff", str(left), str(right)]), 1)
            text = out.getvalue()
            self.assertIn("- OLD_KEY", text)
            self.assertIn("+ NEW_KEY", text)
            self.assertNotIn("super-secret-left", text)
            self.assertNotIn("super-secret-right", text)
            out_j = io.StringIO()
            with redirect_stdout(out_j):
                self.assertEqual(main(["diff", str(left), str(right), "--format", "json"]), 1)
            payload = json.loads(out_j.getvalue())
            self.assertEqual(payload["only_left"], ["OLD_KEY"])
            self.assertEqual(payload["only_right"], ["NEW_KEY"])

    def test_sort_command(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_f = Path(tmp) / "unsorted.env"
            env_f.write_text("ZEBRA=1\nALPHA=2\n", encoding="utf-8")
            with redirect_stderr(io.StringIO()):
                self.assertEqual(main(["sort", str(env_f), "--check"]), 1)
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["sort", str(env_f)]), 0)
            self.assertEqual(out.getvalue().strip().splitlines(), ["ALPHA=2", "ZEBRA=1"])

    def test_generate_example_redacts_values(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / ".env"
            dest = Path(tmp) / ".env.example"
            src.write_text("DB_PASS=topsecret\nAPI_URL=https://example.com\nDB_PASS=dup\n", encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["generate-example", str(src), "--output", str(dest)]), 0)
            text = dest.read_text(encoding="utf-8")
            self.assertEqual(text, "DB_PASS=\nAPI_URL=\n")
            self.assertNotIn("topsecret", text)

    def test_stats_command(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_f = Path(tmp) / "stats.env"
            env_f.write_text('A="1"\nB=\nA=2\n', encoding="utf-8")
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["stats", str(env_f), "--format", "json"]), 0)
            data = json.loads(out.getvalue())
            self.assertEqual(data["total_entries"], 3)
            self.assertEqual(data["unique_keys"], 2)
            self.assertEqual(data["duplicate_keys"], 1)
            self.assertEqual(data["empty_values"], 1)
            self.assertEqual(data["quoted_values"], 1)

    def test_ignore_key_flag(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_f = Path(tmp) / ".env"
            ex_f = Path(tmp) / ".env.example"
            env_f.write_text("PORT=8080\nLOCAL_DEBUG=1\n", encoding="utf-8")
            ex_f.write_text("PORT=\nOPTIONAL_TOKEN=\n", encoding="utf-8")
            with redirect_stderr(io.StringIO()):
                self.assertEqual(main(["check", str(env_f), "--example", str(ex_f)]), 1)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(
                    main(
                        [
                            "check",
                            str(env_f),
                            "--example",
                            str(ex_f),
                            "--ignore-key",
                            "LOCAL_DEBUG",
                            "--ignore-key",
                            "OPTIONAL_TOKEN",
                        ]
                    ),
                    0,
                )

    def test_check_format_command(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            clean = Path(tmp) / "clean.env"
            clean.write_text("PORT=8080\nHOST=localhost\n", encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["check-format", str(clean)]), 0)

            bad = Path(tmp) / "bad.env"
            bad.write_text("port=8080  \n", encoding="utf-8")
            err = io.StringIO()
            with redirect_stderr(err):
                self.assertEqual(main(["check-format", str(bad)]), 1)
            self.assertIn("trailing whitespace", err.getvalue())
            self.assertIn("non-uppercase key", err.getvalue())

    def test_get_command(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_f = Path(tmp) / "app.env"
            env_f.write_text('HOST="127.0.0.1"\nPORT=9000\n', encoding="utf-8")
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["get", str(env_f), "HOST"]), 0)
            self.assertEqual(out.getvalue().strip(), "127.0.0.1")
            with redirect_stderr(io.StringIO()):
                self.assertEqual(main(["get", str(env_f), "MISSING"]), 1)

    def test_export_json_command(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_f = Path(tmp) / "app.env"
            env_f.write_text("B=two\nA=one\n", encoding="utf-8")
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["export-json", str(env_f)]), 0)
            self.assertEqual(json.loads(out.getvalue()), {"A": "one", "B": "two"})

    def test_keys_command(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_f = Path(tmp) / "app.env"
            env_f.write_text("Z=1\nA=2\nZ=3\n", encoding="utf-8")
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["keys", str(env_f)]), 0)
            self.assertEqual(out.getvalue().strip().splitlines(), ["A", "Z"])
            out_j = io.StringIO()
            with redirect_stdout(out_j):
                self.assertEqual(main(["keys", str(env_f), "--format", "json"]), 0)
            self.assertEqual(json.loads(out_j.getvalue()), ["A", "Z"])

    def test_has_key_command(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_f = Path(tmp) / "app.env"
            env_f.write_text("API_KEY=demo\n", encoding="utf-8")
            self.assertEqual(main(["has-key", str(env_f), "API_KEY"]), 0)
            self.assertEqual(main(["has-key", str(env_f), "NO_SUCH_KEY"]), 1)
            out_j = io.StringIO()
            with redirect_stdout(out_j):
                self.assertEqual(main(["has-key", str(env_f), "API_KEY", "--format", "json"]), 0)
            self.assertTrue(json.loads(out_j.getvalue())["present"])

    def test_comment_count_command(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_f = Path(tmp) / "c.env"
            env_f.write_text("# header\nA=1\n  # note\n", encoding="utf-8")
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["comment-count", str(env_f)]), 0)
            self.assertEqual(out.getvalue().strip(), "2")

    def test_version_flag(self) -> None:
        out = io.StringIO()
        with self.assertRaises(SystemExit) as ctx, redirect_stdout(out):
            main(["--version"])
        self.assertEqual(ctx.exception.code, 0)
        self.assertIn("env-doctor", out.getvalue())

    def test_blank_count_command(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env_f = Path(tmp) / "b.env"
            env_f.write_text("A=1\n\nB=2\n   \n", encoding="utf-8")
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["blank-count", str(env_f)]), 0)
            self.assertEqual(out.getvalue().strip(), "2")


if __name__ == "__main__":
    unittest.main()
