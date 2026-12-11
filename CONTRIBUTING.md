# Contributing

## Setup

```bash
uv sync
uv run python -m pytest
```

With Zotero running, `ZOTERO_LIVE=1 uv run python -m pytest tests/test_live.py` also runs the live tests (about 40 s; set `ZOTERO_LIVE_QUERY` to a term that matches an item with fulltext).

## Scope

The project is intentionally narrow:

- read-only
- local-first
- citekey-native
- optimized for bounded fulltext retrieval

If you want to propose a broader feature, open an issue first.
