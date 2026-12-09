# Data sources

CourtListener / Free Law Project is the configured primary provider. The API uses the documented REST v4 citation-lookup endpoint. Set `COURTLISTENER_API_TOKEN` server-side; it is never passed to the browser. If no token is configured, local extraction still works, but upstream lookup may be rejected by the provider. The API surfaces that failure and does not fabricate a replacement result.

The product is independent and is not endorsed by or affiliated with CourtListener or Free Law Project. Review the provider's current terms for deployment and intended usage before operating a shared or commercial service.

No national dump is downloaded during installation, builds, or CI. The official June 30, 2026 object `opinion-clusters-2026-06-30.csv.bz2` was checked using HTTP metadata: it returned status 200, a content length of 2,457,231,057 bytes, and range support. The object has not been downloaded or parsed, so its schema, SHA-256, record count, and court/date coverage are unknown. The metadata record is in `datasets/manifests/`.
