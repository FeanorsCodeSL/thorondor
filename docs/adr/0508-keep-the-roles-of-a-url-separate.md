# Keep the roles of a URL separate

One page has a requested URL, a final URL, a URL to show, a URL to check and a key that finds duplicates. Each purpose needs its own form, so each is a value of its own. One aggressive normalizer for safety, fetching, display, deduplication and caching was rejected, and with it the merging of `www` and apex hosts.

Governs [URL safety](../specification/url-safety/README.md), [URL identity](../specification/url-safety/url-identity.md) and `orchestrator/url_identity.py`.
