# Remove only `utm_` parameters from the deduplication key

Tracking parameters make one page look like several. The deduplication key removes the query parameters whose name starts with `utm_` and keeps every other one unchanged, `gclid` and `ref` included. The removed set is documented exactly and the policy carries the version `thorondor.url-dedup.v1`, so that the set does not grow silently.

Governs [URL safety](../specification/url-safety/README.md), [URL identity](../specification/url-safety/url-identity.md) and `orchestrator/url_identity.py`.
