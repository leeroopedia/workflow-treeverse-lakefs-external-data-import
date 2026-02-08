"""
Execute the lakeFS import operation and monitor progress.

Wraps the lakeFS Python SDK's ImportManager to provide a structured import
execution with progress monitoring, timeout support, and error handling.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import timedelta
from typing import Dict, List, Optional

import lakefs
import lakefs_sdk
from lakefs.import_manager import ImportManager

logger = logging.getLogger(__name__)


@dataclass
class ImportResult:
    """Result of a completed import operation."""

    import_id: str
    completed: bool
    ingested_objects: Optional[int]
    commit_id: Optional[str]
    commit_message: str
    branch: str
    repository: str
    duration_seconds: float


class ImportExecutor:
    """Executes the lakeFS import workflow: create branch, start import, monitor, return result.

    Args:
        client: Configured lakefs.Client instance.
        repository_id: Target lakeFS repository name.
        branch_id: Target branch for the import.
        source_branch: Branch to create the import branch from (default: "main").
    """

    def __init__(
        self,
        client: lakefs.Client,
        repository_id: str,
        branch_id: str,
        source_branch: str = "main",
    ) -> None:
        self._client = client
        self._repository_id = repository_id
        self._branch_id = branch_id
        self._source_branch = source_branch

    def _ensure_branch(self) -> None:
        """Create the import branch if it does not exist."""
        repo = lakefs.Repository(self._repository_id, client=self._client)
        branch = repo.branch(self._branch_id)
        try:
            branch.create(source_reference=self._source_branch, exist_ok=True)
            logger.info(
                "Branch '%s' ready (source: '%s')",
                self._branch_id,
                self._source_branch,
            )
        except Exception as e:
            logger.error("Failed to create branch '%s': %s", self._branch_id, e)
            raise

    def execute(
        self,
        locations: List[lakefs_sdk.ImportLocation],
        commit_message: str = "Import external data",
        commit_metadata: Optional[Dict[str, str]] = None,
        poll_interval_seconds: float = 2.0,
        timeout_seconds: float = 0,
    ) -> ImportResult:
        """Run the full import: create branch, start import, poll until done.

        Args:
            locations: List of ImportLocation sources to import.
            commit_message: Message for the import commit.
            commit_metadata: Optional key-value metadata for the commit.
            poll_interval_seconds: Seconds between status polls.
            timeout_seconds: Maximum wait time. 0 means no limit.

        Returns:
            ImportResult with details of the completed import.

        Raises:
            TimeoutError: If the import exceeds timeout_seconds.
            RuntimeError: If the import fails server-side.
        """
        self._ensure_branch()

        repo = lakefs.Repository(self._repository_id, client=self._client)
        branch = repo.branch(self._branch_id)

        logger.info(
            "Starting import into %s/%s with %d source(s)...",
            self._repository_id,
            self._branch_id,
            len(locations),
        )

        mgr: ImportManager = branch.import_data(
            commit_message=commit_message,
            metadata=commit_metadata,
        )

        for loc in locations:
            if loc.type == "common_prefix":
                mgr.prefix(object_store_uri=loc.path, destination=loc.destination)
            else:
                mgr.object(object_store_uri=loc.path, destination=loc.destination)

        start_time = time.monotonic()
        import_id = mgr.start()
        logger.info("Import started with ID: %s", import_id)

        poll_interval = timedelta(seconds=poll_interval_seconds)
        while True:
            time.sleep(poll_interval.total_seconds())
            elapsed = time.monotonic() - start_time

            if timeout_seconds > 0 and elapsed > timeout_seconds:
                logger.warning("Import timed out after %.1fs, attempting cancel...", elapsed)
                try:
                    mgr.cancel()
                except Exception:
                    pass
                raise TimeoutError(
                    f"Import {import_id} did not complete within {timeout_seconds}s"
                )

            status = mgr.status()
            ingested = status.ingested_objects if status.ingested_objects else 0
            logger.info("Import progress: %d objects ingested (%.1fs elapsed)", ingested, elapsed)

            if status.error:
                raise RuntimeError(
                    f"Import {import_id} failed: {status.error.message}"
                )

            if status.completed:
                duration = time.monotonic() - start_time
                commit_id = status.commit.id if status.commit else None
                logger.info(
                    "Import completed in %.1fs. Commit: %s, Objects: %d",
                    duration,
                    commit_id,
                    ingested,
                )
                return ImportResult(
                    import_id=import_id,
                    completed=True,
                    ingested_objects=ingested,
                    commit_id=commit_id,
                    commit_message=commit_message,
                    branch=self._branch_id,
                    repository=self._repository_id,
                    duration_seconds=duration,
                )
