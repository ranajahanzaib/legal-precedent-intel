# Privacy

The API does not persist complete brief text. When PostgreSQL is configured, an audit stores a SHA-256 hash of the submitted text plus extracted citation strings and bounded context windows; context can still contain sensitive text. Audit rows receive an expiry based on `BRIEF_RETENTION_DAYS`, and a daily Celery task removes expired audits. Decisions are stored with the audit.

When external resolution is enabled, the API sends only individual extracted citation strings to CourtListener, not the brief or its context. Set `ENABLE_EXTERNAL_CITATION_LOOKUP=false` to keep all analysis local. The frontend displays this scope before use. No analytics integration is included. Uploaded files are read in the browser and are subject to the same local API processing.

Local single-user operation is the only supported authorization mode. Multi-user workspace isolation and authenticated access are not implemented; do not expose persistent audits to shared users.
