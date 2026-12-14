# Agent instructions

## Project

This Home Assistant integration monitors Google Antigravity subscription quotas and rate limits and exposes usage and reset information as sensors.

## Working in this repository

- Read `README.md` before changing the transport or quota handling; it describes the setup flow and the 0.x migration.
- Never call Google APIs or handle Antigravity OAuth credentials directly: that violates the Antigravity Terms of Service. Read quotas only through the official CLI (`agy usage --json`).
- Before changing CI, check [pschmitt/ci-workflows](https://github.com/pschmitt/ci-workflows) for reusable components and preserve this repository's existing checks.

## Validation

- Run `uvx ruff check .` and `uvx ruff format --check .` for Python changes.
- CI runs Hassfest and the shared Ruff checks; it currently has no test job.
