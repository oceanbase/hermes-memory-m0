"""CLI commands for the seekdb M0 memory provider (``hermes m0``)."""

from __future__ import annotations

import json
import sys
import uuid


def _print_json(payload: dict) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def _load_provider():
    """Load the active m0 provider from Hermes discovery."""
    from plugins.memory import load_memory_provider

    provider = load_memory_provider("m0")
    if provider is None:
        raise RuntimeError(
            "seekdb M0 provider not found. Install with: "
            "hermes plugins install oceanbase/hermes-memory-m0"
        )
    provider.initialize(
        f"cli-m0-{uuid.uuid4().hex[:8]}",
        platform="cli",
        agent_identity="hermes",
    )
    return provider


def m0_command(args) -> None:
    sub = getattr(args, "m0_command", None)
    if sub not in {"status", "doctor", "search", "store"}:
        print("Usage: hermes m0 <status|doctor|search|store>")
        sys.exit(2)
        return

    try:
        provider = _load_provider()
    except Exception as exc:
        print(f"Failed to initialize seekdb M0 provider: {exc}")
        sys.exit(1)
        return

    try:
        if sub in {"status", "doctor"}:
            result = provider.run_doctor()
            _print_json(result)
            if not result.get("ok", False):
                sys.exit(1)
            return

        if sub == "search":
            payload = {"query": args.query, "limit": getattr(args, "limit", 10)}
            if getattr(args, "rewrite", False):
                payload["rewrite"] = True
            raw = provider.handle_tool_call("m0_search", payload)
            result = json.loads(raw)
            _print_json(result)
            if isinstance(result, dict) and result.get("error"):
                sys.exit(1)
            return

        if sub == "store":
            payload = {"content": args.content}
            md_raw = (getattr(args, "metadata", None) or "").strip()
            if md_raw:
                md = json.loads(md_raw)
                if not isinstance(md, dict):
                    raise ValueError("metadata must be a JSON object")
                payload["metadata"] = md
            raw = provider.handle_tool_call("m0_store", payload)
            result = json.loads(raw)
            _print_json(result)
            if isinstance(result, dict) and result.get("error"):
                sys.exit(1)
            return
    except Exception as exc:
        print(f"seekdb M0 command failed: {exc}")
        sys.exit(1)
    finally:
        provider.shutdown()


def register_cli(subparser) -> None:
    """Build the ``hermes m0`` argparse tree."""
    subs = subparser.add_subparsers(dest="m0_command")

    status_parser = subs.add_parser(
        "status",
        help="Health + instance status (read-only)",
    )
    status_parser.set_defaults(func=m0_command)

    doctor_parser = subs.add_parser(
        "doctor",
        help="Same as status — read-only diagnostics",
    )
    doctor_parser.set_defaults(func=m0_command)

    search_parser = subs.add_parser("search", help="Semantic search over M0 memories")
    search_parser.add_argument("query", help="Search query")
    search_parser.add_argument(
        "--limit",
        type=int,
        default=10,
        help="Max results (1–50, default 10)",
    )
    search_parser.add_argument(
        "--rewrite",
        action="store_true",
        help="Ask server to rewrite query (slower)",
    )
    search_parser.set_defaults(func=m0_command)

    store_parser = subs.add_parser("store", help="Store one explicit memory")
    store_parser.add_argument("content", help="Memory text to store")
    store_parser.add_argument(
        "--metadata",
        type=str,
        default="",
        help='Optional JSON metadata object, e.g. \'{"source":"manual"}\'',
    )
    store_parser.set_defaults(func=m0_command)
