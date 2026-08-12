"""Clipboard text transforms: CSV and flashcards."""

from __future__ import annotations

import csv
import io
import re
from typing import Literal

from pydantic import BaseModel, Field

from config import create_llm_client

Mode = Literal["csv", "flashcards"]


class Flashcard(BaseModel):
    question: str
    answer: str


class FlashcardSet(BaseModel):
    cards: list[Flashcard] = Field(..., min_length=3, max_length=3)


class CsvResponse(BaseModel):
    csv_data: str = Field(..., description="Valid CSV with header row")


def to_csv(text: str) -> str:
    llm = create_llm_client()
    resp: CsvResponse = llm["client"].chat.completions.create(
        model=llm["model"],
        response_model=CsvResponse,
        messages=[
            {
                "role": "system",
                "content": (
                    "Convert messy clipboard text into clean CSV. "
                    "Include a header row. Use comma separators. "
                    "Output raw CSV only in csv_data field, no markdown fences."
                ),
            },
            {"role": "user", "content": text[:8000]},
        ],
    )
    # Validate it parses
    try:
        list(csv.reader(io.StringIO(resp.csv_data.strip())))
    except csv.Error:
        return resp.csv_data.strip()
    return resp.csv_data.strip()


def to_flashcards(text: str) -> str:
    llm = create_llm_client()
    resp: FlashcardSet = llm["client"].chat.completions.create(
        model=llm["model"],
        response_model=FlashcardSet,
        messages=[
            {
                "role": "system",
                "content": (
                    "Generate exactly 3 flashcard Q/A pairs from the input text. "
                    "Questions should test key concepts. Answers concise but complete."
                ),
            },
            {"role": "user", "content": text[:6000]},
        ],
    )
    lines: list[str] = []
    for i, card in enumerate(resp.cards, 1):
        lines.append(f"Q{i}: {card.question.strip()}")
        lines.append(f"A{i}: {card.answer.strip()}")
        lines.append("")
    return "\n".join(lines).strip()


def run(text: str, mode: Mode = "csv") -> str:
    """Handler entry point."""
    if mode == "flashcards":
        return to_flashcards(text)
    return to_csv(text)


def validate_csv_output(text: str) -> bool:
    try:
        rows = list(csv.reader(io.StringIO(text.strip())))
        return len(rows) >= 1 and len(rows[0]) >= 1
    except csv.Error:
        return False


def validate_flashcards_output(text: str) -> bool:
    q_count = len(re.findall(r"^Q\d+:", text, re.M))
    a_count = len(re.findall(r"^A\d+:", text, re.M))
    return q_count == 3 and a_count == 3
