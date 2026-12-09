# Ingestion

Large-scale corpus ingestion is not enabled in this release. The runtime makes on-demand citation lookup only. The requested 5,000-opinion Ninth Circuit corpus is not bundled or counted as indexed.

A future bulk importer must discover the exact snapshot object, verify content length and checksum, stream BZ2/CSV data, checkpoint progress, quarantine rejects, and publish a new manifest atomically. It must not invalidate a previously published snapshot on failure. Never download the national full-text archive as a default setup action.
