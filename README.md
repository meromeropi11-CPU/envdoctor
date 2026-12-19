# EnvDoctor

Check your `.env` before it breaks production. One Python file, zero
dependencies, values are never printed.

EnvDoctor compares `.env` against `.env.example` and flags:

- variables missing from `.env` (the 2 a.m. deploy failure)
- placeholder values still in place (`your-key-here`)
- duplicates, empty values, malformed lines
- undocumented variables teammates don't know about
- **`.env` not covered by `.gitignore`** — one `git add .` from leaking
  every secret you own

## Usage

Requires Python 3.10+. Nothing to install.

```bash
python envdoctor.py .           # check current folder
python envdoctor.py . --json    # machine-readable report
echo $?                         # 1 = errors found (CI-friendly)
```

## Pricing

Free core (MIT) includes all checks above.

| Plan | Price | Includes |
|---|---|---|
| Free | $0 | All checks, JSON report, CI exit codes |
| **Pro** | **$19 launch** (first 50), then $29, one-time | Strict mode (warnings fail CI), priority support |
| Dev Safety Pack | $49 | Pro for Safe Router + CostCap + KeyGuard + EnvDoctor |

Payment via PayPal with instant license delivery. Licenses verify offline;
EnvDoctor never phones home.

## Tests

```bash
python -m unittest -v test_envdoctor
```

## License

MIT. See [LICENSE](LICENSE).
