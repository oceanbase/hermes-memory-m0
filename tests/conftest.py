"""Load the plugin module from the repository root (Hermes must be installed)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
_PLUGIN_MODULE_NAME = "hermes_memory_m0_plugin"


def load_plugin_module():
    """Import ``__init__.py`` at repo root as a standalone module."""
    if _PLUGIN_MODULE_NAME in sys.modules:
        return sys.modules[_PLUGIN_MODULE_NAME]
    init = REPO_ROOT / "__init__.py"
    spec = importlib.util.spec_from_file_location(_PLUGIN_MODULE_NAME, init)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load plugin from {init}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[_PLUGIN_MODULE_NAME] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="session")
def m0():
    """Loaded plugin module (session-scoped)."""
    return load_plugin_module()


@pytest.fixture
def plugin_module(m0):
    return m0
