# Security

## Credentials

Keep `.env` out of version control. The Compose database password is required and must be generated for each installation. Store CourtListener credentials only in the API environment; they are not sent to the browser. Rotate credentials if they are accidentally committed or shared.

## Data handling

The API does not log or persist complete brief text. Saved audits retain a source-text hash, extracted citation strings, and bounded context windows that may contain sensitive material. Retention is controlled by `BRIEF_RETENTION_DAYS`. Use local extraction with `ENABLE_EXTERNAL_CITATION_LOOKUP=false` when citation strings must not leave the installation.

Uploaded documents are limited to UTF-8 TXT/Markdown and 2 MB in the browser. Treat imported opinions, user-provided text, and retrieved passages as untrusted input.

## Deployment scope

This release supports local single-user use. It does not implement authenticated multi-user access, CSRF/session protection, workspace isolation, comprehensive audit logging, or request rate limiting. Do not expose it as a shared public service. Production use requires these controls, an HTTPS reverse proxy, managed secrets, backup and recovery procedures, and a security review.

Report vulnerabilities using the process in [the security policy](../.github/SECURITY.md). Do not disclose vulnerability details or private legal material in public issues.
