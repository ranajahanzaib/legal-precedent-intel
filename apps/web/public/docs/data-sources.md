# Data sources

CourtListener / Free Law Project is the configured primary provider. The API uses the documented REST v4 citation-lookup endpoint. Set `COURTLISTENER_API_TOKEN` server-side; it is never passed to the browser. If no token is configured, local extraction still works, but upstream lookup may be rejected by the provider. The API surfaces that failure and does not fabricate a replacement result.

The product is independent and is not endorsed by or affiliated with CourtListener or Free Law Project. Review the provider's current terms for deployment and intended usage before operating a shared or commercial service.

No national dump is downloaded by install, build, or CI. The June 30, 2026 snapshot date is a requested target only; availability, object name, bytes, schema, and checksum are not verified, and no snapshot is claimed as present.
