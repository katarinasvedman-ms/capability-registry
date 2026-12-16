"""Native MAF Responses client for an identity-injecting sandbox gateway proxy."""

from __future__ import annotations

import re
from urllib.parse import urlsplit


def gateway_responses_client(base_url, model, *, http_client=None):
    endpoint = urlsplit(base_url)
    if (
        endpoint.scheme != "https"
        or not re.fullmatch(
            r"[a-z0-9-]+(?:\.[a-z0-9-]+)*\.ai\.gateway\.azure\.com", endpoint.netloc
        )
        or endpoint.path != "/default/models/openai/v1"
        or endpoint.query
        or endpoint.fragment
        or not isinstance(model, str)
        or not model.strip()
    ):
        raise ValueError("An exact approved Azure AI Gateway model base and alias are required")
    from agent_framework.openai import OpenAIChatClient
    from openai import AsyncOpenAI

    client = AsyncOpenAI(
        base_url=base_url,
        api_key="proxy-injected",
        max_retries=0,
        timeout=60,
        http_client=http_client,
    )
    return OpenAIChatClient(model=model, async_client=client)
