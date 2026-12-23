# Read the blocked categories and addresses from the environment

The orchestrator reads its address policy from `URL_SAFETY_*`. The blocked categories, the special addresses and the IPv6 networks that embed IPv4 addresses are configuration, and the code fixes only the set of category names and what each name means. The reason for this choice was not recorded.

Governs [URL safety](../specification/url-safety/README.md), [Address policy](../specification/url-safety/address-policy.md) and `orchestrator/url_safety.py`.
