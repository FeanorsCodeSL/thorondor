# Read the blocked categories and addresses from the environment

The orchestrator reads its address policy from `URL_SAFETY_*`, and the egress proxy reads its own copy from `PROXY_*`, so that the two can be tuned apart. In both, the blocked categories, the special addresses and the IPv6 networks that embed IPv4 addresses are configuration, and the code fixes only the set of category names and what each name means. The reason for this choice was not recorded.

Governs [URL safety](../specification/url-safety/README.md), [Address policy](../specification/url-safety/address-policy.md), `orchestrator/url_safety.py` and `ssrf-proxy/proxy.py`.
