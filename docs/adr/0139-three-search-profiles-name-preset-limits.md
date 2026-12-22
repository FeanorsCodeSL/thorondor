# Three search profiles name preset limits

The limits of a search are `token_budget`, `max_urls` and `max_passages`. The profiles `quick`, `research` and `deep` give an agent one word for a set of all three, whose values the operator sets, and a limit named in the request wins over the profile. The reason for this choice was not recorded.

Governs [Search](../specification/search/README.md), [Response assembly](../specification/search/response-assembly.md), `orchestrator/pipeline.py` and `orchestrator/settings.py`.
