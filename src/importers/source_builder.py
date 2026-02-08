"""
Build import source configurations from YAML config or programmatic input.

Translates user-defined import sources into the lakefs_sdk.ImportLocation
structures required by the lakeFS import API.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import List, Optional

import lakefs_sdk

logger = logging.getLogger(__name__)

VALID_TYPES = {"common_prefix", "object"}
VALID_SCHEMES = {"s3://", "gs://", "https://", "local://"}


@dataclass
class ImportSource:
    """A single import source specification."""

    type: str
    path: str
    destination: str

    def validate(self) -> None:
        """Validate that the import source has correct fields.

        Raises:
            ValueError: If type is invalid or path/destination are empty.
        """
        if self.type not in VALID_TYPES:
            raise ValueError(
                f"Invalid import type '{self.type}'. "
                f"Must be one of: {', '.join(sorted(VALID_TYPES))}"
            )
        if not self.path:
            raise ValueError("Import source path must not be empty")
        if not self.destination:
            raise ValueError("Import destination must not be empty")
        if not any(self.path.startswith(scheme) for scheme in VALID_SCHEMES):
            logger.warning(
                "Import path '%s' does not start with a recognized scheme (%s). "
                "Ensure the path is accessible from the lakeFS server.",
                self.path,
                ", ".join(sorted(VALID_SCHEMES)),
            )


@dataclass
class ImportSourceBuilder:
    """Builds a list of import locations from configuration or programmatic input.

    Example:
        builder = ImportSourceBuilder()
        builder.add_prefix("s3://bucket/data/", "imported/data/")
        builder.add_object("s3://bucket/file.csv", "imported/file.csv")
        locations = builder.build()
    """

    _sources: List[ImportSource] = field(default_factory=list)

    def add_prefix(self, path: str, destination: str) -> ImportSourceBuilder:
        """Add a common_prefix (directory-level) import source.

        Args:
            path: External storage URI (e.g., s3://bucket/prefix/).
            destination: Target path within the lakeFS branch.

        Returns:
            Self, for method chaining.
        """
        self._sources.append(
            ImportSource(type="common_prefix", path=path, destination=destination)
        )
        return self

    def add_object(self, path: str, destination: str) -> ImportSourceBuilder:
        """Add a single object import source.

        Args:
            path: External storage URI for the object.
            destination: Target path within the lakeFS branch.

        Returns:
            Self, for method chaining.
        """
        self._sources.append(
            ImportSource(type="object", path=path, destination=destination)
        )
        return self

    def from_config(self, sources_config: List[dict]) -> ImportSourceBuilder:
        """Load import sources from a YAML config list.

        Args:
            sources_config: List of dicts with 'type', 'path', 'destination' keys.

        Returns:
            Self, for method chaining.
        """
        for src in sources_config:
            self._sources.append(
                ImportSource(
                    type=src["type"],
                    path=src["path"],
                    destination=src["destination"],
                )
            )
        return self

    def validate(self) -> None:
        """Validate all configured import sources.

        Raises:
            ValueError: If no sources are configured or any source is invalid.
        """
        if not self._sources:
            raise ValueError("No import sources configured")
        for i, source in enumerate(self._sources):
            try:
                source.validate()
            except ValueError as e:
                raise ValueError(f"Source [{i}]: {e}") from e

    def build(self) -> List[lakefs_sdk.ImportLocation]:
        """Validate and convert sources to lakefs_sdk.ImportLocation objects.

        Returns:
            List of ImportLocation objects ready for the import API.

        Raises:
            ValueError: If validation fails.
        """
        self.validate()
        locations = []
        for source in self._sources:
            locations.append(
                lakefs_sdk.ImportLocation(
                    type=source.type,
                    path=source.path,
                    destination=source.destination,
                )
            )
            logger.info(
                "Import source: type=%s path=%s -> %s",
                source.type,
                source.path,
                source.destination,
            )
        logger.info("Prepared %d import source(s)", len(locations))
        return locations

    @property
    def source_count(self) -> int:
        """Number of configured import sources."""
        return len(self._sources)
