"""
Load and merge YAML configuration with environment variable overrides.

Configuration precedence (highest to lowest):
  1. Command-line arguments (handled by argparse in scripts/)
  2. Environment variables (LAKEFS_ENDPOINT, LAKEFS_ACCESS_KEY_ID, LAKEFS_SECRET_ACCESS_KEY)
  3. YAML config file (config/default.yaml or custom path)
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any, Dict

import yaml

logger = logging.getLogger(__name__)


def load_config(config_path: str) -> Dict[str, Any]:
    """Load YAML configuration and apply environment variable overrides.

    Args:
        config_path: Path to the YAML configuration file.

    Returns:
        Merged configuration dictionary.

    Raises:
        FileNotFoundError: If the config file does not exist.
        yaml.YAMLError: If the config file is not valid YAML.
    """
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")

    logger.info("Loading configuration from %s", config_path)
    with open(path) as f:
        config = yaml.safe_load(f)

    if config is None:
        config = {}

    _apply_env_overrides(config)
    return config


def _apply_env_overrides(config: Dict[str, Any]) -> None:
    """Override config values with environment variables where set."""
    lakefs_config = config.setdefault("lakefs", {})

    env_endpoint = os.environ.get("LAKEFS_ENDPOINT")
    if env_endpoint:
        lakefs_config["endpoint"] = env_endpoint
        logger.debug("Using LAKEFS_ENDPOINT from environment")

    env_access_key = os.environ.get("LAKEFS_ACCESS_KEY_ID")
    if env_access_key:
        lakefs_config["access_key_id"] = env_access_key
        logger.debug("Using LAKEFS_ACCESS_KEY_ID from environment")

    env_secret_key = os.environ.get("LAKEFS_SECRET_ACCESS_KEY")
    if env_secret_key:
        lakefs_config["secret_access_key"] = env_secret_key
        logger.debug("Using LAKEFS_SECRET_ACCESS_KEY from environment")
