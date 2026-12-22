# Treat a declared canonical URL as information only

A page can declare any canonical URL, on its own site or on another one, so the declaration is untrusted input. Thorondor keeps it as provenance: it is never followed, never becomes the target of a safety check and does not change a deduplication key. Trusting it for safety, or for deduplication across origins, was rejected because the page that declares it is not trusted.

Governs [URL safety](../specification/url-safety/README.md), [URL identity](../specification/url-safety/url-identity.md) and `orchestrator/url_identity.py`.
