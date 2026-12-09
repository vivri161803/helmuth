from pydantic import BaseModel

from helmuth.models import judge, prompts
from helmuth.pipeline.chunking import Chunk


class ExtractedDecision(BaseModel):
    statement: str
    rationale: str
    alternatives: list[str]
    entities: list[str]
    quote: str


class Extraction(BaseModel):
    decisions: list[ExtractedDecision]


async def extract(chunk: Chunk) -> list[ExtractedDecision]:
    result = await judge.call(Extraction, prompts.extraction(chunk.section_path, chunk.text))
    return [decision for decision in result.decisions if decision.statement.strip()]


async def extract_from_change(text: str) -> list[ExtractedDecision]:
    result = await judge.call(Extraction, prompts.change_extraction(text))
    return [decision for decision in result.decisions if decision.statement.strip()]
