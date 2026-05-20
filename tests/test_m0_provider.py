"""Tests for seekdb M0 memory provider (HTTP client mocked).

Requires Hermes Agent installed (``pip install -e /path/to/hermes-agent``).

Optional **live API** tests run only when both are set::

    export M0_INTEGRATION_TESTS=1
    export M0_API_KEY=ak_...

CI and default ``pytest`` runs stay mock-only (live class is skipped).
"""

from __future__ import annotations

import json
import os
import shutil
import time
import uuid
from typing import Optional

import pytest

from tests.conftest import REPO_ROOT, load_plugin_module

m0 = load_plugin_module()
M0MemoryProvider = m0.M0MemoryProvider
_load_m0_config = m0._load_m0_config
_save_m0_config = m0._save_m0_config


class FakeM0Client:
    """Replaces _M0Client — no network."""

    def __init__(self, api_key: str, base_url: str, timeout: float):
        self.api_key = api_key
        self.base_url = base_url
        self.timeout = timeout
        self.search_payload = {
            "memories": [{"id": 1, "content": "User prefers dark mode", "score": 0.91}],
            "rewritten_queries": None,
        }
        self.capture_calls: list = []
        self.deleted_ids: list = []

    def search(self, query, *, limit=10, rewrite=False, context=None):
        return dict(self.search_payload)

    def capture(self, messages):
        self.capture_calls.append(list(messages))
        return {"ok": True}

    def store(self, content, metadata=None):
        return self.capture(m0._capture_messages_for_content(content, metadata or {}))

    def list_memories(self):
        return [{"id": 1, "content": "alpha"}, {"id": 2, "content": "beta"}]

    def get_memory(self, memory_id):
        return {"id": memory_id, "content": "one memory", "metadata": {}}

    def update_memory(self, memory_id, content, metadata=None):
        return {"id": memory_id, "content": content}

    def delete_memory(self, memory_id):
        self.deleted_ids.append(memory_id)

    def health(self):
        return {"status": "ok"}

    def instance_status(self):
        return {"status": "ready", "memory_count": 2}


@pytest.fixture
def provider(monkeypatch, tmp_path):
    monkeypatch.setenv("M0_API_KEY", "ak_test_fake")
    monkeypatch.setattr(m0, "_M0Client", FakeM0Client)
    p = M0MemoryProvider()
    p.initialize("session-m0", hermes_home=str(tmp_path), platform="cli")
    return p


def test_is_available_false_without_key(monkeypatch):
    monkeypatch.delenv("M0_API_KEY", raising=False)
    p = M0MemoryProvider()
    assert p.is_available() is False


def test_load_save_m0_json(tmp_path):
    _save_m0_config({"recall_limit": 7, "auto_capture": False}, str(tmp_path))
    cfg = _load_m0_config(str(tmp_path))
    assert cfg["recall_limit"] == 7
    assert cfg["auto_capture"] is False
    assert cfg["auto_recall"] is True


def test_get_config_schema_has_key():
    p = M0MemoryProvider()
    keys = [x.get("key") for x in p.get_config_schema()]
    assert "api_key" in keys
    assert "base_url" in keys


def test_save_config_writes_base_url(tmp_path):
    p = M0MemoryProvider()
    p.save_config({"base_url": "https://example.test"}, str(tmp_path))
    cfg = _load_m0_config(str(tmp_path))
    assert cfg["base_url"] == "https://example.test"


def test_system_prompt_lists_tools(provider):
    text = provider.system_prompt_block()
    assert "m0_search" in text
    assert "m0_store" in text


def test_prefetch_formats_context(provider):
    out = provider.prefetch("dark mode preferences")
    assert "<m0-context>" in out
    assert "dark mode" in out


def test_prefetch_empty_when_auto_recall_off(monkeypatch, tmp_path):
    monkeypatch.setenv("M0_API_KEY", "ak_x")
    monkeypatch.setattr(m0, "_M0Client", FakeM0Client)
    _save_m0_config({"auto_recall": False}, str(tmp_path))
    p = M0MemoryProvider()
    p.initialize("s", hermes_home=str(tmp_path), platform="cli")
    assert p.prefetch("anything") == ""


def test_sync_turn_capture_background(provider):
    u = "x" * 50
    a = "y" * 50
    provider.sync_turn(u, a)
    if provider._sync_thread:
        provider._sync_thread.join(timeout=2.0)
    assert len(provider._client.capture_calls) == 1  # type: ignore[attr-defined]
    msgs = provider._client.capture_calls[0]  # type: ignore[attr-defined]
    assert msgs[0]["role"] == "user"
    assert msgs[1]["role"] == "assistant"


def test_sync_turn_skips_trivial_user(monkeypatch, tmp_path):
    monkeypatch.setenv("M0_API_KEY", "ak_x")
    monkeypatch.setattr(m0, "_M0Client", FakeM0Client)
    p = M0MemoryProvider()
    p.initialize("s", hermes_home=str(tmp_path), platform="cli")
    p.sync_turn("thanks", "assistant reply " * 5)
    if p._sync_thread:
        p._sync_thread.join(timeout=2.0)
    assert p._client.capture_calls == []  # type: ignore[attr-defined]


def test_on_memory_write_store(provider):
    provider.on_memory_write("add", "MEMORY.md", "remember this important fact for later")
    if provider._write_thread:
        provider._write_thread.join(timeout=2.0)
    assert len(provider._client.capture_calls) == 1  # type: ignore[attr-defined]


def test_tool_search(provider):
    raw = provider.handle_tool_call("m0_search", {"query": "prefs", "limit": 3})
    data = json.loads(raw)
    assert data["count"] == 1
    assert "dark mode" in data["results"][0]["content"]


def test_tool_store(provider):
    raw = provider.handle_tool_call("m0_store", {"content": "hello m0 explicit memory"})
    data = json.loads(raw)
    assert data["saved"] is True
    assert data.get("via") == "capture"
    assert len(provider._client.capture_calls) == 1  # type: ignore[attr-defined]


def test_tool_list(provider):
    raw = provider.handle_tool_call("m0_list", {})
    data = json.loads(raw)
    assert data["count"] == 2


def test_tool_get(provider):
    raw = provider.handle_tool_call("m0_get", {"id": 9})
    data = json.loads(raw)
    assert data["id"] == 9


def test_tool_update(provider):
    raw = provider.handle_tool_call(
        "m0_update", {"id": 1, "content": "updated text", "metadata": {"k": "v"}}
    )
    data = json.loads(raw)
    assert data["updated"] is True


def test_tool_delete(provider):
    raw = provider.handle_tool_call("m0_delete", {"id": 3})
    data = json.loads(raw)
    assert data["deleted"] is True
    assert provider._client.deleted_ids == [3]  # type: ignore[attr-defined]


def test_tool_errors(provider):
    err = json.loads(provider.handle_tool_call("m0_search", {}))
    assert "error" in err
    err2 = json.loads(provider.handle_tool_call("m0_store", {"content": ""}))
    assert "error" in err2


def test_handle_unknown_tool(provider):
    err = json.loads(provider.handle_tool_call("m0_nope", {}))
    assert "error" in err


def test_not_configured_returns_error(monkeypatch, tmp_path):
    monkeypatch.delenv("M0_API_KEY", raising=False)
    monkeypatch.setattr(m0, "_M0Client", FakeM0Client)
    p = M0MemoryProvider()
    p.initialize("s", hermes_home=str(tmp_path), platform="cli")
    err = json.loads(p.handle_tool_call("m0_search", {"query": "x"}))
    assert "error" in err


def test_get_tool_schemas_count():
    p = M0MemoryProvider()
    assert len(p.get_tool_schemas()) == 6


def test_run_doctor_ok(provider):
    result = provider.run_doctor()
    assert result["provider"] == "m0"
    assert result["ok"] is True
    assert result.get("instance_status")
    assert any(c["name"] == "api_key" and c["ok"] for c in result["checks"])


def test_run_doctor_missing_key(monkeypatch, tmp_path):
    monkeypatch.delenv("M0_API_KEY", raising=False)
    p = M0MemoryProvider()
    p.initialize("s", hermes_home=str(tmp_path), platform="cli")
    result = p.run_doctor()
    assert result["ok"] is False
    assert "M0_API_KEY" in (result.get("error") or "")


def test_register_memory_provider():
    class FakeCtx:
        def __init__(self):
            self.provider = None

        def register_memory_provider(self, provider):
            self.provider = provider

    ctx = FakeCtx()
    m0.register(ctx)
    assert ctx.provider is not None
    assert ctx.provider.name == "m0"


def test_cli_register_cli_exposes_subcommands():
    import argparse
    import sys
    from pathlib import Path

    repo = Path(__file__).resolve().parent.parent
    if str(repo) not in sys.path:
        sys.path.insert(0, str(repo))
    import cli as m0_cli

    parser = argparse.ArgumentParser()
    root = parser.add_subparsers(dest="cmd")
    m0_cli.register_cli(root.add_parser("m0"))
    args = parser.parse_args(["m0", "doctor"])
    assert args.m0_command == "doctor"


def test_load_memory_provider_from_user_plugins_dir(tmp_path, monkeypatch):
    pytest.importorskip("plugins.memory")
    plugin_dir = tmp_path / "plugins" / "m0"
    plugin_dir.mkdir(parents=True)
    shutil.copy(REPO_ROOT / "__init__.py", plugin_dir / "__init__.py")
    shutil.copy(REPO_ROOT / "plugin.yaml", plugin_dir / "plugin.yaml")
    monkeypatch.setattr(
        "plugins.memory._get_user_plugins_dir",
        lambda: tmp_path / "plugins",
    )
    from plugins.memory import load_memory_provider

    p = load_memory_provider("m0")
    assert p is not None
    assert p.name == "m0"


# ---------------------------------------------------------------------------
# Optional: real m0.seekdb.ai HTTP (opt-in — CI must not set M0_INTEGRATION_TESTS)
# ---------------------------------------------------------------------------


def _m0_live_tests_enabled() -> bool:
    flag = os.environ.get("M0_INTEGRATION_TESTS", "").strip().lower()
    if flag not in ("1", "true", "yes", "on"):
        return False
    key = (os.environ.get("M0_API_KEY") or "").strip()
    return bool(key) and key.startswith("ak_")


needs_m0_live = pytest.mark.skipif(
    not _m0_live_tests_enabled(),
    reason="Live seekdb M0: set M0_INTEGRATION_TESTS=1 and M0_API_KEY (skipped in CI).",
)


def _extract_memory_id(resp: object) -> Optional[int]:
    if not isinstance(resp, dict):
        return None
    for key in ("id", "memory_id"):
        try:
            if resp.get(key) is not None:
                return int(resp[key])
        except (TypeError, ValueError):
            pass
    inner = resp.get("data")
    if isinstance(inner, dict):
        return _extract_memory_id(inner)
    return None


def _search_hits_with_marker(client, marker: str, *, attempts: int = 8, delay_s: float = 0.75):
    last_memories: list = []
    for _ in range(attempts):
        data = client.search(marker, limit=15, rewrite=False, context=[])
        last_memories = data.get("memories") if isinstance(data, dict) else []
        if not isinstance(last_memories, list):
            last_memories = m0._parse_memory_list_payload(data)
        for item in last_memories:
            if not isinstance(item, dict):
                continue
            text = str(item.get("content") or item.get("memory") or "")
            if marker in text:
                return item, last_memories
        time.sleep(delay_s)
    return None, last_memories


@needs_m0_live
class TestM0LiveApiOptional:
    """Hits production (or M0_BASE_URL) — requires explicit env opt-in."""

    @pytest.fixture
    def live_client(self):
        key = (os.environ.get("M0_API_KEY") or "").strip()
        base = (os.environ.get("M0_BASE_URL") or "").strip() or m0._DEFAULT_BASE_URL
        return m0._M0Client(key, base, 45.0)

    def test_instance_status(self, live_client):
        st = live_client.instance_status()
        assert st.get("status") == "ready"

    def test_capture_search_delete_roundtrip(self, live_client):
        marker = f"hermes_m0_live_{uuid.uuid4().hex}"
        mem_id: Optional[int] = None
        try:
            messages = m0._capture_messages_for_content(
                f"User pytest preference to remember: {marker}",
                {"source": "hermes_pytest"},
            )
            cap = live_client.capture(messages)
            assert isinstance(cap, dict), cap

            hit, _mems = _search_hits_with_marker(live_client, marker, attempts=12, delay_s=1.0)
            if hit is None:
                pytest.skip(
                    "capture OK but search did not return marker (indexing delay or server skipped extract)"
                )

            mem_id = _extract_memory_id(hit)
            if mem_id is None:
                try:
                    mem_id = int(hit["id"])
                except (TypeError, ValueError, KeyError):
                    pytest.fail("could not resolve memory id for cleanup")

            live_client.delete_memory(mem_id)
            mem_id = None
            time.sleep(1.0)
            hit2, _ = _search_hits_with_marker(live_client, marker, attempts=6, delay_s=1.0)
            assert hit2 is None, "memory still searchable after delete"
        finally:
            if mem_id is not None:
                try:
                    live_client.delete_memory(mem_id)
                except Exception:
                    pass

    def test_provider_tools_live(self, monkeypatch, tmp_path):
        key = (os.environ.get("M0_API_KEY") or "").strip()
        monkeypatch.setenv("M0_API_KEY", key)
        _save_m0_config(
            {"auto_capture": False, "auto_recall": False, "api_timeout": 45.0},
            str(tmp_path),
        )
        p = M0MemoryProvider()
        p.initialize("pytest-live", hermes_home=str(tmp_path), platform="cli")
        marker = f"hermes_m0_tool_{uuid.uuid4().hex}"
        mem_id: Optional[int] = None
        try:
            add_raw = p.handle_tool_call(
                "m0_store",
                {
                    "content": f"User pytest tool preference: {marker}",
                    "metadata": {"source": "hermes_pytest"},
                },
            )
            add_data = json.loads(add_raw)
            assert "error" not in add_data, add_raw
            assert add_data.get("via") == "capture"
            mem_id = _extract_memory_id(add_data.get("response"))

            search_raw = p.handle_tool_call("m0_search", {"query": marker, "limit": 10})
            search_data = json.loads(search_raw)
            assert "error" not in search_data, search_raw
            results = search_data.get("results") or []
            texts = [str(r.get("content") or "") for r in results]
            if not any(marker in t for t in texts):
                pytest.skip("m0_store via capture OK but search empty (server indexing)")

            if mem_id is None and results:
                try:
                    mem_id = int(results[0].get("id"))
                except (TypeError, ValueError):
                    pass
            if mem_id is not None:
                del_raw = p.handle_tool_call("m0_delete", {"id": mem_id})
                assert "error" not in json.loads(del_raw)
        finally:
            p.shutdown()
            if mem_id is not None:
                try:
                    base = (os.environ.get("M0_BASE_URL") or "").strip() or m0._DEFAULT_BASE_URL
                    m0._M0Client(key, base, 15.0).delete_memory(mem_id)
                except Exception:
                    pass
