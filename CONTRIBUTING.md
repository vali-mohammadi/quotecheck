# Contributing

Issues and pull requests are welcome.

## Before you start

- For anything larger than a small fix, open an issue first so we can agree on the change.
- The rule that a quote counts only if it is in the source word for word lives in `src/quotecheck/check.py`. Do not loosen it. A change to it needs a test.

## Run the checks

```bash
uv sync
uv run ruff check .
uv run ruff format --check .
uv run pytest       # no API key, no download
uv run quotecheck demo
```

## Changing a result

The numbers in the README come from `results/test/table.md`. If a change affects them, run `uv run quotecheck eval`, commit the new files, and update the README from them. The method is in `docs/method.md`.
