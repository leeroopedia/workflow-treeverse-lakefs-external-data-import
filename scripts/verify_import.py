#!/usr/bin/env python3
"""
Verify previously imported data in a lakeFS branch.

Use this script to check that imported data is accessible and correctly listed
without re-running the import. Useful for post-hoc validation or debugging.

Usage:
    python scripts/verify_import.py --repository my-repo --branch import-data
    python scripts/verify_import.py --repository my-repo --branch import-data --prefix imported/
    python scripts/verify_import.py --help

Environment variables:
    LAKEFS_ENDPOINT          - lakeFS server URL (e.g., http://localhost:8000)
    LAKEFS_ACCESS_KEY_ID     - lakeFS access key
    LAKEFS_SECRET_ACCESS_KEY - lakeFS secret access key
"""

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.utils.config_loader import load_config
from src.validators.import_verifier import ImportVerifier

import lakefs

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--config",
        default="config/default.yaml",
        help="Path to YAML configuration file (default: config/default.yaml)",
    )
    parser.add_argument(
        "--repository",
        required=True,
        help="lakeFS repository name",
    )
    parser.add_argument(
        "--branch",
        required=True,
        help="Branch to verify",
    )
    parser.add_argument(
        "--prefix",
        default="",
        help="Only verify objects under this prefix",
    )
    parser.add_argument(
        "--max-objects",
        type=int,
        default=100,
        help="Maximum number of objects to check (default: 100)",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Enable debug logging",
    )

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    config = load_config(args.config)
    lakefs_config = config.get("lakefs", {})

    client_kwargs = {}
    if lakefs_config.get("endpoint"):
        client_kwargs["host"] = lakefs_config["endpoint"]
    if lakefs_config.get("access_key_id"):
        client_kwargs["username"] = lakefs_config["access_key_id"]
    if lakefs_config.get("secret_access_key"):
        client_kwargs["password"] = lakefs_config["secret_access_key"]

    client = lakefs.Client(**client_kwargs)

    verifier = ImportVerifier(
        client=client,
        repository_id=args.repository,
        branch_id=args.branch,
    )

    result = verifier.verify(
        prefix=args.prefix,
        max_objects_to_check=args.max_objects,
    )

    logger.info("Verification result:")
    logger.info("  Objects found: %d", result.total_objects)
    logger.info("  Prefix: '%s'", result.prefix)
    logger.info("  Status: %s", "PASS" if result.passed else "FAIL")

    if result.errors:
        for err in result.errors:
            logger.error("  Error: %s", err)
        return 1

    if result.total_objects == 0:
        logger.warning("No objects found. Check that the import completed and the prefix is correct.")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
