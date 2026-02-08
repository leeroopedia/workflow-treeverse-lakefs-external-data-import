"""
End-to-end import pipeline orchestrator.

Coordinates the five workflow steps:
  1. Prepare import sources
  2. Initiate import
  3. Monitor import progress
  4. Verify imported data
  5. Tag the import commit
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

import lakefs

from src.importers.source_builder import ImportSourceBuilder
from src.importers.import_executor import ImportExecutor, ImportResult
from src.validators.import_verifier import ImportVerifier, VerificationResult
from src.utils.tagger import create_import_tag

logger = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    """Full result of the import pipeline."""

    import_result: ImportResult
    verification: Optional[VerificationResult] = None
    tag_name: Optional[str] = None


def run_pipeline(config: Dict[str, Any]) -> PipelineResult:
    """Execute the full external data import pipeline.

    Args:
        config: Merged configuration dictionary (from config_loader).

    Returns:
        PipelineResult containing import, verification, and tag details.

    Raises:
        ValueError: If configuration is invalid.
        RuntimeError: If the import fails.
        TimeoutError: If the import exceeds the configured timeout.
    """
    lakefs_config = config.get("lakefs", {})
    import_config = config.get("import", {})
    verify_config = config.get("verify", {})
    tag_config = config.get("tag", {})

    # --- Initialize lakeFS client ---
    client_kwargs = {}
    if lakefs_config.get("endpoint"):
        client_kwargs["host"] = lakefs_config["endpoint"]
    if lakefs_config.get("access_key_id"):
        client_kwargs["username"] = lakefs_config["access_key_id"]
    if lakefs_config.get("secret_access_key"):
        client_kwargs["password"] = lakefs_config["secret_access_key"]

    client = lakefs.Client(**client_kwargs)
    logger.info("Connected to lakeFS at %s", lakefs_config.get("endpoint", "(default)"))

    repository_id = import_config["repository"]
    branch_id = import_config["branch"]
    source_branch = import_config.get("source_branch", "main")
    commit_config = import_config.get("commit", {})

    # --- Step 1: Prepare import sources ---
    logger.info("Step 1/5: Preparing import sources...")
    builder = ImportSourceBuilder()
    builder.from_config(import_config.get("sources", []))
    locations = builder.build()

    # --- Steps 2 & 3: Initiate import and monitor progress ---
    logger.info("Step 2-3/5: Starting import and monitoring progress...")
    executor = ImportExecutor(
        client=client,
        repository_id=repository_id,
        branch_id=branch_id,
        source_branch=source_branch,
    )
    import_result = executor.execute(
        locations=locations,
        commit_message=commit_config.get("message", "Import external data"),
        commit_metadata=commit_config.get("metadata"),
        poll_interval_seconds=import_config.get("poll_interval_seconds", 2),
        timeout_seconds=import_config.get("timeout_seconds", 0),
    )

    # --- Step 4: Verify imported data ---
    verification = None
    if verify_config.get("enabled", True):
        logger.info("Step 4/5: Verifying imported data...")
        verifier = ImportVerifier(
            client=client,
            repository_id=repository_id,
            branch_id=branch_id,
        )
        verification = verifier.verify(
            prefix=verify_config.get("prefix", ""),
            max_objects_to_check=verify_config.get("max_objects_to_check", 100),
        )
        if not verification.passed:
            logger.warning(
                "Verification completed with issues: %s", verification.errors
            )
    else:
        logger.info("Step 4/5: Verification skipped (disabled in config)")

    # --- Step 5: Tag the import ---
    tag_name = None
    if tag_config.get("enabled", True) and import_result.commit_id:
        logger.info("Step 5/5: Creating import tag...")
        tag_name = create_import_tag(
            client=client,
            repository_id=repository_id,
            commit_id=import_result.commit_id,
            tag_name_pattern=tag_config.get("name_pattern", "import-{date}-{time}"),
            branch=branch_id,
        )
    else:
        logger.info("Step 5/5: Tagging skipped (disabled or no commit ID)")

    result = PipelineResult(
        import_result=import_result,
        verification=verification,
        tag_name=tag_name,
    )

    logger.info("Pipeline completed successfully!")
    logger.info(
        "Summary: %d objects imported, commit=%s, tag=%s",
        import_result.ingested_objects or 0,
        import_result.commit_id,
        tag_name,
    )

    return result
