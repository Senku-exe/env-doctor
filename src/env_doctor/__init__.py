"""env-doctor: Zero-dependency .env parser, parity checker, and secret linter."""

from .parser import EnvEntry, EnvIssue, check_parity, parse_env_file, parse_env_text

__all__ = [
    "EnvEntry",
    "EnvIssue",
    "check_parity",
    "parse_env_file",
    "parse_env_text",
]
__version__ = "0.5.0"
