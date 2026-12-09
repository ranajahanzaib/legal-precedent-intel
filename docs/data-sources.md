# Data sources

CourtListener / Free Law Project is the configured primary provider. The API uses the documented REST v4 citation-lookup endpoint. Set `COURTLISTENER_API_TOKEN` server-side; it is never passed to the browser. If no token is configured, local extraction still works, but upstream lookup may be rejected by the provider. The API surfaces that failure and does not fabricate a replacement result.

The product is independent and is not endorsed by or affiliated with CourtListener or Free Law Project. Review the provider's current terms for deployment and intended usage before operating a shared or commercial service.

No national dump is downloaded by install, build, or CI. A metadata-only check on 2026-12-09 verified the official June 30, 2026 object `opinion-clusters-2026-06-30.csv.bz2`, with HTTP 200, `Content-Length: 2457231057`, range support, and the S3 last-modified timestamp. See the manifest under `datasets/manifests/`. Its contents and header schema were not downloaded or validated; there is no SHA-256, record count, or verified court/date coverage yet.
