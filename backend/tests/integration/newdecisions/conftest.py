import datetime as dt
from dataclasses import dataclass, field
from typing import Any

import pytest

from ..baseline.conftest import decision_payload
from ..replay import conftest as replay_conftest
from ..replay.conftest import ReplayModels

fake_specs = replay_conftest.fake_specs
system_headers = replay_conftest.system_headers
repository = replay_conftest.repository
jira = replay_conftest.jira
stack = replay_conftest.stack

REDIS_STATEMENT = "Use Redis as cache"
REDIS_QUOTE = "Redis"
REJECTED_MARKER = "Rejected by the team"
CACHE_AXIS = 5
CACHE_MARKERS = ("redis", "cache", "performance")


def _cache_vector(vector: list[float], text: str) -> list[float]:
    if not any(marker in text.lower() for marker in CACHE_MARKERS):
        return vector
    unique = next(index for index, value in enumerate(vector) if index > CACHE_AXIS and value)
    shifted = [0.0] * len(vector)
    shifted[CACHE_AXIS] = 0.8
    shifted[unique] = 0.6
    return shifted


@dataclass
class NewDecisionModels(ReplayModels):
    confirm_prompts: list[str] = field(default_factory=list)

    async def call(self, schema: Any, prompt: str) -> Any:
        fields = schema.model_fields
        if not {"decisions", "verdicts", "area"} & set(fields):
            self.judge_calls.append(prompt)
            self.confirm_prompts.append(prompt)
            adopted = REJECTED_MARKER not in prompt
            answer: dict[str, Any] = {}
            for name, info in fields.items():
                if info.annotation is bool:
                    answer[name] = adopted
                elif info.annotation is str:
                    answer[name] = "Judged from the change text"
                elif info.annotation is float:
                    answer[name] = 0.9
            return schema.model_validate(answer)
        result = await super().call(schema, prompt)
        if "verdicts" in fields and f"from the change: {REDIS_STATEMENT}" in prompt:
            neutral = [
                {**verdict.model_dump(), "nli": "neutral", "proposes_alternative": False}
                for verdict in result.verdicts
            ]
            return schema.model_validate({"verdicts": neutral})
        return result

    async def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = await super().embed(texts)
        return [_cache_vector(vector, text) for vector, text in zip(vectors, texts, strict=True)]


@pytest.fixture
def models(monkeypatch: pytest.MonkeyPatch) -> NewDecisionModels:
    fake = NewDecisionModels(
        extractions=[
            (
                "PostgreSQL as the primary database",
                [
                    decision_payload(
                        replay_conftest.POSTGRES_STATEMENT, replay_conftest.POSTGRES_QUOTE
                    )
                ],
            ),
            (
                "MongoDB",
                [decision_payload(replay_conftest.MONGO_STATEMENT, "MongoDB")],
            ),
            ("Redis", [decision_payload(REDIS_STATEMENT, REDIS_QUOTE)]),
        ]
    )
    monkeypatch.setattr("helmuth.models.judge.call", fake.call)
    monkeypatch.setattr("helmuth.models.embeddings.embed", fake.embed)
    return fake


def moment(year: int, month: int, day: int) -> dt.datetime:
    return dt.datetime(year, month, day, 9, tzinfo=dt.UTC)
