# Security

Keep provider credentials in the API environment only. Browser requests target the API; no token is embedded in frontend configuration. Brief text is not logged or stored by these handlers. This prototype does not provide authenticated multi-user deployment, CSRF/session controls, workspace isolation, audit logging, or rate limiting. Do not expose it as a shared public service without adding and reviewing those controls. Run behind HTTPS and set a strong secret if expanding auth.
