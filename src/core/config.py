"""
Centralized configuration management for AeroNet Lite.

Loads config.json from the project root and provides a cached singleton
so that config is only read from disk once per process.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Dict

logger = logging.getLogger(__name__)

# Project root: two levels up from src/core/config.py
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
_CONFIG_PATH = _PROJECT_ROOT / "config.json"

_DEFAULT_CONFIG: Dict[str, Any] = {
    "version": "2.0.0",
    "grid_dimensions": [10, 10],
    "drone_budget": 5000,
    "num_deliveries": 10,
    "csp_thresholds": {
        "residential_hub_dist": 3,
        "hub_charging_dist": 2,
        "hospital_medical_pickup_dist": 1,
    },
    "routing_params": {
        "default_cost": 1.0,
        "commercial_discount": 0.8,
        "heuristic": "manhattan",
    },
    "simulation_defaults": {
        "initial_deliveries": 5,
        "max_steps": 20,
    },
}

_config: Dict[str, Any] = {}


def load_config(path: Path = _CONFIG_PATH) -> Dict[str, Any]:
    """
    Load simulation configuration from *path* (default: project root config.json).

    Falls back to built-in defaults when the file is absent or malformed so
    that the application can run without any configuration file in CI/testing
    environments.

    Args:
        path: Absolute path to a JSON configuration file.

    Returns:
        A dictionary with the merged configuration values.
    """
    try:
        with open(path, "r", encoding="utf-8") as fh:
            cfg = json.load(fh)
        logger.debug("Configuration loaded from %s", path)
        return cfg
    except FileNotFoundError:
        logger.warning("config.json not found at %s — using built-in defaults.", path)
    except json.JSONDecodeError as exc:
        logger.error(
            "config.json is malformed (%s) — using built-in defaults.", exc
        )
    return dict(_DEFAULT_CONFIG)


def get_config() -> Dict[str, Any]:
    """
    Return the cached configuration, loading it from disk on first call.

    This is the preferred entry-point throughout the application. Subsequent
    calls are O(1) dictionary lookups.

    Returns:
        The application configuration dictionary.
    """
    global _config
    if not _config:
        _config = load_config()
    return _config


def get(key: str, default: Any = None) -> Any:
    """
    Convenience helper for top-level config keys.

    Example::

        budget = config.get("drone_budget", 5000)

    Args:
        key:     Top-level configuration key.
        default: Value returned when the key does not exist.

    Returns:
        The value for *key*, or *default*.
    """
    return get_config().get(key, default)
