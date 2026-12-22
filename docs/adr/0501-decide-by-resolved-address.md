# Decide by resolved address and refuse a host when any address is blocked

SearXNG returns URLs that anyone can publish, so a result can point at a loopback, private, link-local or metadata address. The orchestrator resolves the host of a URL, compares every address with the blocked categories and the blocked special addresses, reads the numeric spellings of IPv4 as addresses, and refuses the host when one address matches. The security review that asked for this rule rejected the domain blocklist as the control, because a name that resolves to an internal address, and another spelling of the same address, do not match a host in a list.

Governs [URL safety](../specification/url-safety/README.md), [Address policy](../specification/url-safety/address-policy.md), [Egress proxy](../specification/url-safety/egress-proxy.md), `orchestrator/url_safety.py` and `ssrf-proxy/proxy.py`.
