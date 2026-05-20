# seekdb M0 — Hermes Memory Provider

[![Repository](https://img.shields.io/github/oceanbase/hermes-memory-m0)](https://github.com/oceanbase/hermes-memory-m0)

Long-term memory for [Hermes Agent](https://github.com/NousResearch/hermes-agent) via [seekdb M0](https://m0.seekdb.ai): hosted semantic memory with search, server-side capture, and CRUD. Stdlib HTTP only — no extra pip dependencies for this plugin.

## Requirements

- [Hermes Agent](https://github.com/NousResearch/hermes-agent) installed (`pip install` or `pip install -e .` from a checkout).
- M0 **Access Key** (`ak_...`) from [m0.seekdb.ai](https://m0.seekdb.ai).

## Install

```bash
hermes plugins install oceanbase/hermes-memory-m0
hermes memory setup          # select seekdb M0 (provider id: m0)
```

Or install from a local checkout (before the repo is on GitHub):

```bash
ln -sf /path/to/hermes-memory-m0 ~/.hermes/plugins/m0
hermes config set memory.provider m0
```

Manual config:

```bash
hermes config set memory.provider m0
echo 'M0_API_KEY=ak_...' >> "$HERMES_HOME/.env"
```

Optional: `M0_BASE_URL` in `.env` for a self-hosted endpoint (default `https://m0.seekdb.ai`).

## Obtaining an Access Key

```bash
curl -sS -X POST "https://m0.seekdb.ai/api/instances/" \
  -H "Content-Type: application/json" \
  -d '{"name":"my-hermes-memory"}'
```

Save `ak` from the response to `$HERMES_HOME/.env` as `M0_API_KEY=...` (never commit it).

## Config

| Source | Purpose |
|--------|---------|
| `$HERMES_HOME/.env` | `M0_API_KEY`; optional `M0_BASE_URL` |
| `$HERMES_HOME/m0.json` | `auto_recall`, `auto_capture`, `recall_limit`, `api_timeout`, `search_rewrite`, `base_url` |

### m0.json example

```json
{
  "auto_recall": true,
  "auto_capture": true,
  "recall_limit": 10,
  "api_timeout": 5.0,
  "search_rewrite": false
}
```

## Tools

| Tool | API |
|------|-----|
| `m0_search` | `POST /api/memories/search` |
| `m0_store` | `POST /api/memories/` |
| `m0_list` | `GET /api/memories/` |
| `m0_get` | `GET /api/memories/{id}` |
| `m0_update` | `PUT /api/memories/{id}` |
| `m0_delete` | `DELETE /api/memories/{id}` |

Turn sync uses `POST /api/memories/capture` when `auto_capture` is true.

## Plugin layout

Hermes loads this repo as `$HERMES_HOME/plugins/m0/` (from `plugin.yaml` `name: m0`). The repository root is the plugin root (`__init__.py` + `plugin.yaml`).

## Development & tests

Install Hermes in editable mode, then run tests from this repo:

```bash
pip install -e /path/to/hermes-agent
pip install pytest
cd /path/to/hermes-memory-m0
pytest tests/ -q
```

Optional live API tests (not run in CI):

```bash
export M0_INTEGRATION_TESTS=1
export M0_API_KEY=ak_...
pytest tests/test_m0_provider.py::TestM0LiveApiOptional -v
```

## See also

- [M0 API / SKILL](https://m0.seekdb.ai/SKILL.md)
- [Hermes Memory Provider plugins](https://hermes-agent.nousresearch.com/docs/developer-guide/memory-provider-plugin)

**Note:** This is the **hosted HTTP** M0 product. For a local [PowerMem](https://github.com/oceanbase/powermem) stack, use a separate `powermem` provider if available — only one external `memory.provider` can be active at a time.

## License

Apache License 2.0 — see [LICENSE](LICENSE).
