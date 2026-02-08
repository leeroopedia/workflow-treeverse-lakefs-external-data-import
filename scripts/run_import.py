#!/usr/bin/env python3
"""
Run the lakeFS External Data Import pipeline.

Usage:
    python scripts/run_import.py --config config/default.yaml
    python scripts/run_import.py --config config/default.yaml --repository my-repo --branch import-branch
    python scripts/run_import.py --help

Environment variables:
    LAKEFS_ENDPOINT          - lakeFS server URL (e.g., http://localhost:8000)
    LAKEFS_ACCESS_KEY_ID     - lakeFS access key
    LAKEFS_SECRET_ACCESS_KEY - lakeFS secret access key
"""

import argparse
import logging
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.utils.config_loader import load_config
from src.pipeline import run_pipeline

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
        help="Override the target repository name",
    )
    parser.add_argument(
        "--branch",
        help="Override the target branch name",
    )
    parser.add_argument(
        "--source-branch",
        help="Override the source branch to create the import branch from",
    )
    parser.add_argument(
        "--commit-message",
        help="Override the import commit message",
    )
    parser.add_argument(
        "--no-verify",
        action="store_true",
        help="Skip post-import data verification",
    )
    parser.add_argument(
        "--no-tag",
        action="store_true",
        help="Skip creating a tag after import",
    )
    parser.add_argument(
        "--tag-name",
        help="Override the tag name pattern",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=None,
        help="Maximum seconds to wait for import completion (0 = no limit)",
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

    logger.info("lakeFS External Data Import Pipeline")
    logger.info("=" * 50)

    config = load_config(args.config)

    # Apply CLI overrides
    import_config = config.setdefault("import", {})
    if args.repository:
        import_config["repository"] = args.repository
    if args.branch:
        import_config["branch"] = args.branch
    if args.source_branch:
        import_config["source_branch"] = args.source_branch
    if args.commit_message:
        import_config.setdefault("commit", {})["message"] = args.commit_message
    if args.timeout is not None:
        import_config["timeout_seconds"] = args.timeout

    if args.no_verify:
        config.setdefault("verify", {})["enabled"] = False
    if args.no_tag:
        config.setdefault("tag", {})["enabled"] = False
    if args.tag_name:
        config.setdefault("tag", {})["name_pattern"] = args.tag_name

    try:
        result = run_pipeline(config)
        logger.info("=" * 50)
        logger.info("Import completed successfully!")
        logger.info("  Repository: %s", result.import_result.repository)
        logger.info("  Branch:     %s", result.import_result.branch)
        logger.info("  Commit:     %s", result.import_result.commit_id)
        logger.info("  Objects:    %s", result.import_result.ingested_objects)
        logger.info("  Duration:   %.1fs", result.import_result.duration_seconds)
        if result.tag_name:
            logger.info("  Tag:        %s", result.tag_name)
        if result.verification:
            logger.info(
                "  Verified:   %s (%d objects checked)",
                "PASS" if result.verification.passed else "FAIL",
                result.verification.checked_objects,
            )
        return 0
    except FileNotFoundError as e:
        logger.error("Configuration error: %s", e)
        return 1
    except ValueError as e:
        logger.error("Validation error: %s", e)
        return 1
    except TimeoutError as e:
        logger.error("Timeout: %s", e)
        return 2
    except RuntimeError as e:
        logger.error("Import failed: %s", e)
        return 3
    except Exception as e:
        logger.error("Unexpected error: %s", e, exc_info=True)
        return 4


if __name__ == "__main__":
    sys.exit(main())
