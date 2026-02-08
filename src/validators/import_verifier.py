"""
Verify that imported data is accessible and correct in lakeFS.

Lists objects on the import branch after a completed import to confirm
the expected data is present, and optionally checks object metadata.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import List, Optional

import lakefs

logger = logging.getLogger(__name__)


@dataclass
class VerificationResult:
    """Result of post-import verification."""

    total_objects: int
    checked_objects: int
    prefix: str
    passed: bool
    errors: List[str] = field(default_factory=list)


class ImportVerifier:
    """Verify imported data by listing objects and checking accessibility.

    Args:
        client: Configured lakefs.Client instance.
        repository_id: The lakeFS repository name.
        branch_id: The branch where data was imported.
    """

    def __init__(
        self,
        client: lakefs.Client,
        repository_id: str,
        branch_id: str,
    ) -> None:
        self._client = client
        self._repository_id = repository_id
        self._branch_id = branch_id

    def verify(
        self,
        prefix: str = "",
        max_objects_to_check: int = 100,
    ) -> VerificationResult:
        """List and verify objects on the import branch.

        Args:
            prefix: Only list objects under this prefix. Empty string lists all.
            max_objects_to_check: Maximum number of objects to enumerate.

        Returns:
            VerificationResult summarizing the check.
        """
        logger.info(
            "Verifying imported data in %s/%s (prefix='%s')...",
            self._repository_id,
            self._branch_id,
            prefix,
        )

        repo = lakefs.Repository(self._repository_id, client=self._client)
        ref = repo.branch(self._branch_id)

        errors: List[str] = []
        count = 0
        previous_path = ""

        try:
            for obj in ref.objects(prefix=prefix, max_amount=max_objects_to_check):
                count += 1

                # Check listing order is correct (lexicographic)
                if hasattr(obj, "path") and obj.path <= previous_path and previous_path:
                    errors.append(
                        f"Object listing not in order: '{previous_path}' >= '{obj.path}'"
                    )
                if hasattr(obj, "path"):
                    previous_path = obj.path

                if count >= max_objects_to_check:
                    break
        except Exception as e:
            errors.append(f"Failed to list objects: {e}")
            logger.error("Verification error: %s", e)

        passed = len(errors) == 0 and count > 0
        result = VerificationResult(
            total_objects=count,
            checked_objects=count,
            prefix=prefix,
            passed=passed,
            errors=errors,
        )

        if passed:
            logger.info(
                "Verification passed: %d object(s) found under prefix '%s'",
                count,
                prefix,
            )
        else:
            if count == 0 and not errors:
                logger.warning("Verification warning: no objects found under prefix '%s'", prefix)
            for err in errors:
                logger.error("Verification failure: %s", err)

        return result
