# Datasets

No judicial corpus is bundled. The manifest [`2026-06-30-opinion-clusters.metadata.json`](manifests/2026-06-30-opinion-clusters.metadata.json) records a metadata-only check of the official CourtListener S3 object. The June 30 cluster export exists, is 2,457,231,057 bytes, and supports HTTP ranges. It has not been downloaded; SHA-256, schema validation, record counts, and court/date coverage remain unknown. The S3 ETag is multipart and must not be presented as a SHA-256 checksum.

Fixtures for deterministic unit tests are constructed text snippets, not judicial opinions. No demo opinion dataset or legal evaluation set is provided.
