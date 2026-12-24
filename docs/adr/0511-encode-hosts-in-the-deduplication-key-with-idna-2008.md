# Encode hosts in the deduplication key with IDNA 2008

A host name with characters outside ASCII needs one ASCII form in the deduplication key. The key uses the `idna` package with UTS 46 and non-transitional processing, so `faß.de` and `fass.de` keep different keys; the built-in codec of Python, which follows the older RFC 3490, was rejected. A name that the encoder rejects stays an error, because a fallback spelling could lose the same distinction.

Governs [URL safety](../specification/url-safety/README.md), [URL identity](../specification/url-safety/url-identity.md) and `orchestrator/url_identity.py`.
