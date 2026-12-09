# Security

Keep provider credentials in the API environment only. Browser requests target the API; no token is embedded in frontend configuration. Complete brief text is not logged or persisted, though citation context windows are stored with audit records until retention cleanup. Uploaded document parsing is limited to UTF-8 TXT/Markdown and a 2 MB file size in the browser.

This local single-user build does not provide authenticated multi-user deployment, CSRF/session controls, workspace isolation, comprehensive audit logs, or rate limiting. Do not expose it as a shared public service. The default Compose database credentials are for loopback development only. Use HTTPS and replace all development credentials before any deployment, then implement and review authentication and authorization controls.
