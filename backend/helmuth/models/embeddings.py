from typing import Any

from helmuth.config import get_settings
from helmuth.models import budget
from helmuth.models.llm import create_client, provider_options, reported_cost, with_retries

BATCH_SIZE = 64


def _cost(usage: Any) -> float:
    if usage is None:
        return 0.0
    reported = reported_cost(usage)
    if reported is not None:
        return reported
    tokens = getattr(usage, "total_tokens", 0) or getattr(usage, "prompt_tokens", 0) or 0
    return tokens * get_settings().embed_price / 1_000_000


async def embed(texts: list[str]) -> list[list[float]]:
    settings = get_settings()
    client = create_client(settings.embed_base_url, settings.embed_api_key)
    extra_body = provider_options(settings.embed_base_url)
    vectors: list[list[float]] = []
    for start in range(0, len(texts), BATCH_SIZE):
        batch = texts[start : start + BATCH_SIZE]
        await budget.check_current()

        async def request(batch: list[str] = batch) -> Any:
            return await client.embeddings.create(
                model=settings.embed_model, input=batch, extra_body=extra_body
            )

        response = await with_retries(request)
        await budget.charge_current(_cost(response.usage))
        ordered = sorted(response.data, key=lambda item: item.index)
        vectors.extend(list(item.embedding) for item in ordered)
    return vectors
