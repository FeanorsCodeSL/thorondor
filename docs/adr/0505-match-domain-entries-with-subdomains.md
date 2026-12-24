# Match a domain entry with the host and its subdomains

Operators and callers block or permit sites by host name. Both sides are brought to one form, in lower case, without a trailing dot and with IP literals in their standard spelling, and an entry matches its host and every subdomain. Comparing the exact strings was rejected, because `evil.com.` and `sub.evil.com` then pass a list that contains `evil.com`, and so does another spelling of a listed IP address.

Governs [URL safety](../specification/url-safety/README.md), [Domain lists](../specification/url-safety/domain-lists.md), `orchestrator/normalize.py`, `orchestrator/selection.py` and `orchestrator/pipeline_seams.py`.
