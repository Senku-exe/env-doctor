# env-doctor

**Zero-dependency `.env` parser, parity checker, and secret-pattern linter** built by [**Senku.exe**](https://github.com/Senku-exe).

## Features

- **Zero runtime dependencies** — pure Python `>=3.10` standard library.
- **Template parity & hygiene** — catches missing/extra keys, duplicate keys, empty values, syntax errors, and unclosed quotes.
- **Secret pattern linting** — offline `check-secrets` scanner for common accidentally committed token prefixes.
- **Key-only diff** — compares defined keys across two `.env` files without ever printing secret values.
- **CI-native output** — `--format {text,json,markdown}` plus a composite GitHub Action (`action.yml`).

## Quick Start

```bash
pip install -e .

env-doctor check .env --example .env.example --ignore-key LOCAL_DEBUG --format markdown
env-doctor check-secrets .env.example
env-doctor diff .env.staging .env.production
env-doctor sort .env.example --check
env-doctor generate-example .env --output .env.example
env-doctor stats .env --format json
```

## GitHub Action Usage

```yaml
- uses: Senku-exe/env-doctor@main
  with:
    env-file: .env
    example: .env.example
```

## License

MIT — see [LICENSE](LICENSE).
