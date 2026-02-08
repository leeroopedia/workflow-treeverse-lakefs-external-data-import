"""Tests for the ImportSourceBuilder."""

import pytest

from src.importers.source_builder import ImportSourceBuilder


class TestImportSourceBuilder:
    def test_add_prefix(self):
        builder = ImportSourceBuilder()
        builder.add_prefix("s3://bucket/data/", "imported/data/")
        assert builder.source_count == 1
        locations = builder.build()
        assert len(locations) == 1
        assert locations[0].type == "common_prefix"
        assert locations[0].path == "s3://bucket/data/"
        assert locations[0].destination == "imported/data/"

    def test_add_object(self):
        builder = ImportSourceBuilder()
        builder.add_object("s3://bucket/file.csv", "imported/file.csv")
        locations = builder.build()
        assert len(locations) == 1
        assert locations[0].type == "object"

    def test_chaining(self):
        builder = ImportSourceBuilder()
        locations = (
            builder
            .add_prefix("s3://bucket/dir1/", "dest1/")
            .add_prefix("s3://bucket/dir2/", "dest2/")
            .add_object("s3://bucket/file.csv", "dest/file.csv")
            .build()
        )
        assert len(locations) == 3

    def test_from_config(self):
        config = [
            {"type": "common_prefix", "path": "s3://b/data/", "destination": "imported/"},
            {"type": "object", "path": "s3://b/file.txt", "destination": "file.txt"},
        ]
        builder = ImportSourceBuilder()
        locations = builder.from_config(config).build()
        assert len(locations) == 2
        assert locations[0].type == "common_prefix"
        assert locations[1].type == "object"

    def test_empty_sources_raises(self):
        builder = ImportSourceBuilder()
        with pytest.raises(ValueError, match="No import sources configured"):
            builder.build()

    def test_invalid_type_raises(self):
        builder = ImportSourceBuilder()
        builder._sources.append(
            type("FakeSource", (), {"type": "invalid", "path": "s3://b/", "destination": "d/", "validate": lambda self: (_ for _ in ()).throw(ValueError("Invalid import type 'invalid'"))})()
        )
        with pytest.raises(ValueError):
            builder.build()

    def test_empty_path_raises(self):
        builder = ImportSourceBuilder()
        builder._sources.append(
            type("FakeSource", (), {"type": "common_prefix", "path": "", "destination": "d/", "validate": lambda self: (_ for _ in ()).throw(ValueError("Import source path must not be empty"))})()
        )
        with pytest.raises(ValueError, match="path must not be empty"):
            builder.build()
