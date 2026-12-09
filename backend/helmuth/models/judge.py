from typing import Any

from pydantic import BaseModel, ValidationError

from helmuth.config import get_settings
from helmuth.models import budget
from helmuth.models.llm import (
    ModelUnavailable,
    create_client,
    provider_options,
    reported_cost,
    with_retries,
)

OUTPUT_ATTEMPTS = 2


def _strict(node: Any) -> Any:
    if isinstance(node, dict):
        strict = {key: _strict(value) for key, value in node.items() if key != "default"}
        if strict.get("type") == "object" and "properties" in strict:
            strict["additionalProperties"] = False
            strict["required"] = list(strict["properties"])
        return strict
    if isinstance(node, list):
        return [_strict(item) for item in node]
    return node


def json_schema(schema: type[BaseModel]) -> dict[str, Any]:
    return {"name": schema.__name__, "strict": True, "schema": _strict(schema.model_json_schema())}


def _cost(usage: Any) -> float:
    if usage is None:
        return 0.0
    reported = reported_cost(usage)
    if reported is not None:
        return reported
    settings = get_settings()
    prompt_tokens = getattr(usage, "prompt_tokens", 0) or 0
    completion_tokens = getattr(usage, "completion_tokens", 0) or 0
    return (
        prompt_tokens * settings.judge_price_in + completion_tokens * settings.judge_price_out
    ) / 1_000_000


async def call[SchemaT: BaseModel](schema: type[SchemaT], prompt: str) -> SchemaT:
    settings = get_settings()
    client = create_client(settings.judge_base_url, settings.judge_api_key)
    response_format: Any = {"type": "json_schema", "json_schema": json_schema(schema)}
    extra_body = provider_options(settings.judge_base_url)
    for _ in range(OUTPUT_ATTEMPTS):
        await budget.check_current()
        response = await with_retries(
            lambda: client.chat.completions.create(
                model=settings.judge_model,
                messages=[{"role": "user", "content": prompt}],
                response_format=response_format,
                temperature=0,
                extra_body=extra_body,
            )
        )
        await budget.charge_current(_cost(response.usage))
        content = response.choices[0].message.content if response.choices else None
        if not content:
            continue
        try:
            return schema.model_validate_json(content)
        except ValidationError:
            continue
    raise ModelUnavailable("The judge returned an invalid answer")
