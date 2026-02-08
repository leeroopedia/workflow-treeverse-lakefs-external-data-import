# lakeFS External Data Import

> Import existing data from S3, GCS, or Azure Blob Storage into a lakeFS repository without copying the underlying data.

## Overview

### What is this?

This workflow brings existing data that lives in object storage (Amazon S3, Google Cloud Storage, Azure Blob Storage) under lakeFS version control. Instead of copying data, lakeFS creates metadata entries that reference the objects in-place, making the import fast and storage-efficient regardless of dataset size.

### Why use this?

When you adopt lakeFS for an existing data lake, you need a way to bring your current data under version control without duplicating terabytes of storage. Manual approaches require writing custom scripts to handle source mapping, progress monitoring, error recovery, and post-import validation. This workflow automates the entire process with a single command.

### When to use this?

Use this workflow when you need to:

- **Onboard an existing data lake** to lakeFS for the first time
- **Ingest data from external producers** into a versioned repository
- **Perform bulk data loading** from partner systems on a regular schedule
- **Migrate data between storage namespaces** while establishing version history

**Example use cases:**
- A data engineering team adopting lakeFS wants to import their existing S3 data lake (100TB+) without downtime or data duplication
- A scheduled ETL job deposits files in an S3 prefix, and you want to periodically import those files into lakeFS for versioning
- Multiple data producers write to separate cloud storage locations, and you want to unify them under a single versioned repository

---

## Quick Start

### Prerequisites

- Python 3.10+
- A running lakeFS server (v0.100+)
- lakeFS access credentials (access key ID and secret access key)
- External storage accessible from the lakeFS server

### Installation

```bash
git clone https://github.com/leeroopedia/workflow-treeverse-lakefs-external-data-import.git
cd workflow-treeverse-lakefs-external-data-import
pip install -r requirements.txt
```

### Basic Usage

```bash
# Set credentials
export LAKEFS_ENDPOINT="http://localhost:8000"
export LAKEFS_ACCESS_KEY_ID="your-access-key"
export LAKEFS_SECRET_ACCESS_KEY="your-secret-key"

# Run the import with default config
python scripts/run_import.py --config config/default.yaml

# Or override specific settings via CLI
python scripts/run_import.py \
    --config config/default.yaml \
    --repository my-repo \
    --branch import-2024 \
    --commit-message "Import Q4 data from S3"
```

---

## Project Structure

```
workflow-treeverse-lakefs-external-data-import/
├── README.md
├── requirements.txt
├── .gitignore
├── config/
│   └── default.yaml              # Pipeline configuration
├── src/
│   ├── __init__.py
│   ├── pipeline.py               # End-to-end pipeline orchestrator
│   ├── importers/
│   │   ├── __init__.py
│   │   ├── source_builder.py     # Build import source specifications
│   │   └── import_executor.py    # Execute and monitor the import
│   ├── validators/
│   │   ├── __init__.py
│   │   └── import_verifier.py    # Post-import data verification
│   └── utils/
│       ├── __init__.py
│       ├── config_loader.py      # YAML config with env var overrides
│       └── tagger.py             # Create lakeFS tags on import commits
├── scripts/
│   ├── run_import.py             # Main entry point
│   └── verify_import.py          # Standalone verification tool
└── tests/
    ├── __init__.py
    └── test_source_builder.py    # Unit tests for source builder
```

**Why this structure?** This is a data ingestion pipeline, so the code is organized by pipeline responsibility: `importers/` handles source preparation and execution, `validators/` handles post-import checks, and `utils/` provides shared infrastructure. The `config/` directory keeps pipeline parameters separate from code, and `scripts/` provides clear entry points.

---

## Configuration

The pipeline is configured via YAML files with environment variable overrides. Copy `config/default.yaml` and customize for your environment.

### Configuration Precedence

1. **CLI arguments** (highest priority)
2. **Environment variables** (`LAKEFS_ENDPOINT`, `LAKEFS_ACCESS_KEY_ID`, `LAKEFS_SECRET_ACCESS_KEY`)
3. **YAML config file**

### Key Parameters

| Parameter | Description | Default |
|-----------|-------------|---------|
| `lakefs.endpoint` | lakeFS server URL | `http://localhost:8000` |
| `import.repository` | Target lakeFS repository | `my-repository` |
| `import.branch` | Branch to import into | `import-data` |
| `import.source_branch` | Branch to create import branch from | `main` |
| `import.sources[].type` | `common_prefix` (directory) or `object` (file) | — |
| `import.sources[].path` | External storage URI (e.g., `s3://bucket/prefix/`) | — |
| `import.sources[].destination` | Target path in lakeFS | — |
| `import.poll_interval_seconds` | Seconds between status checks | `2` |
| `import.timeout_seconds` | Max wait time (0 = unlimited) | `0` |
| `verify.enabled` | Run post-import verification | `true` |
| `verify.max_objects_to_check` | Objects to enumerate during verification | `100` |
| `tag.enabled` | Create a tag after import | `true` |
| `tag.name_pattern` | Tag name with `{date}`, `{time}` placeholders | `import-{date}-{time}` |

### Import Sources

Each source in the `import.sources` list specifies:

- **`type: common_prefix`** — imports all objects under a storage prefix (like a directory)
- **`type: object`** — imports a single object

```yaml
import:
  sources:
    # Import an entire prefix
    - type: "common_prefix"
      path: "s3://data-lake/raw/2024/"
      destination: "raw/2024/"

    # Import a single file
    - type: "object"
      path: "s3://data-lake/manifests/latest.json"
      destination: "manifests/latest.json"

    # Import from GCS
    - type: "common_prefix"
      path: "gs://partner-data/exports/"
      destination: "partner/exports/"

    # Import from Azure
    - type: "common_prefix"
      path: "https://account.blob.core.windows.net/container/data/"
      destination: "azure-data/"
```

---

## Detailed Usage

### Step-by-Step Guide

The pipeline executes five steps:

1. **Prepare Import Sources** — Validates and converts configured sources into lakeFS `ImportLocation` objects
2. **Initiate Import** — Creates the target branch (if needed) and submits the async import request to lakeFS
3. **Monitor Progress** — Polls the import status endpoint until completion, logging object counts
4. **Verify Imported Data** — Lists objects on the branch to confirm data is accessible
5. **Tag the Import** — Creates a lakeFS tag on the import commit for future reference

### Advanced Options

```bash
# Import without verification or tagging
python scripts/run_import.py --config config/default.yaml --no-verify --no-tag

# Set a timeout for large imports
python scripts/run_import.py --config config/default.yaml --timeout 3600

# Custom tag name
python scripts/run_import.py --config config/default.yaml --tag-name "prod-import-v2"

# Verbose debug logging
python scripts/run_import.py --config config/default.yaml -v

# Verify a previous import independently
python scripts/verify_import.py \
    --repository my-repo \
    --branch import-data \
    --prefix imported/ \
    --max-objects 500
```

### Programmatic Usage

```python
import lakefs
from src.importers.source_builder import ImportSourceBuilder
from src.importers.import_executor import ImportExecutor
from src.validators.import_verifier import ImportVerifier
from src.utils.tagger import create_import_tag

# Connect to lakeFS
client = lakefs.Client(
    host="http://localhost:8000",
    username="your-access-key",
    password="your-secret-key",
)

# Build import sources
builder = ImportSourceBuilder()
builder.add_prefix("s3://my-bucket/data/", "imported/data/")
builder.add_object("s3://my-bucket/metadata.json", "imported/metadata.json")
locations = builder.build()

# Execute import
executor = ImportExecutor(client, repository_id="my-repo", branch_id="import-branch")
result = executor.execute(
    locations=locations,
    commit_message="Import external dataset",
    commit_metadata={"source": "s3", "team": "data-eng"},
)

print(f"Imported {result.ingested_objects} objects in {result.duration_seconds:.1f}s")
print(f"Commit: {result.commit_id}")

# Verify
verifier = ImportVerifier(client, "my-repo", "import-branch")
verification = verifier.verify(prefix="imported/")
print(f"Verification: {'PASS' if verification.passed else 'FAIL'}")

# Tag
tag = create_import_tag(client, "my-repo", result.commit_id)
print(f"Tagged as: {tag}")
```

---

## Development

### Running Tests

```bash
pip install pytest
pytest tests/ -v
```

### Code Style

The project uses standard Python conventions with type hints on all function signatures.

---

## References

- [lakeFS Documentation — Import Data](https://docs.lakefs.io/howto/import.html)
- [lakeFS Python SDK](https://docs.lakefs.io/integrations/python.html)
- [lakeFS API Reference](https://docs.lakefs.io/reference/api.html)
- [lakeFS GitHub Repository](https://github.com/treeverse/lakeFS)

---

## License

Apache License 2.0
