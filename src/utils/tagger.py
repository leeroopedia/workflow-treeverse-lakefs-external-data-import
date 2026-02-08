"""
Create lakeFS tags to mark import points.

Tags provide stable, human-readable references to specific commits,
making it easy to track when data was imported and from where.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

import lakefs

logger = logging.getLogger(__name__)


def create_import_tag(
    client: lakefs.Client,
    repository_id: str,
    commit_id: str,
    tag_name_pattern: str = "import-{date}-{time}",
    branch: str = "",
) -> str:
    """Create a tag on the import commit.

    Args:
        client: Configured lakefs.Client instance.
        repository_id: The lakeFS repository name.
        commit_id: The commit reference to tag.
        tag_name_pattern: Pattern for the tag name. Supports placeholders:
            {date} - current date as YYYYMMDD
            {time} - current time as HHMMSS
            {repository} - repository name
            {branch} - branch name
        branch: Branch name, used for the {branch} placeholder.

    Returns:
        The created tag name.
    """
    now = datetime.now(timezone.utc)
    tag_name = tag_name_pattern.format(
        date=now.strftime("%Y%m%d"),
        time=now.strftime("%H%M%S"),
        repository=repository_id,
        branch=branch,
    )

    logger.info("Creating tag '%s' on commit %s...", tag_name, commit_id)

    repo = lakefs.Repository(repository_id, client=client)
    tag = repo.tag(tag_name)
    tag.create(commit_id, exist_ok=False)

    logger.info("Tag '%s' created successfully", tag_name)
    return tag_name
