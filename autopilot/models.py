"""Structured shapes that Claude returns. Pydantic validates every response."""
from typing import List, Literal

from pydantic import BaseModel, Field


class Fact(BaseModel):
    claim_mr: str = Field(description="The fact as said in the script, in Marathi")
    gr_quote: str = Field(description="The exact words from the GR that support this fact, copied as written")
    kind: Literal["date", "amount", "eligibility", "deadline", "department", "process", "other"]


class Section(BaseModel):
    heading_mr: str = Field(description="Short on-screen heading, max 6 words")
    narration_mr: str = Field(description="What the voice says in this section, simple spoken Marathi")
    points_mr: List[str] = Field(description="1 to 3 short on-screen points, max 8 words each")


class VideoPlan(BaseModel):
    gr_number: str = Field(description="GR number / sanket kramank exactly as printed")
    gr_date: str = Field(description="GR date as printed, e.g. 18 डिसेंबर 2026")
    department_mr: str
    title_mr: str = Field(description="YouTube title in Marathi, max 90 characters, honest, no clickbait")
    thumbnail_text_mr: str = Field(description="2 to 5 big words for the thumbnail")
    description_mr: str = Field(description="YouTube description in Marathi, 3 to 6 short paragraphs")
    tags: List[str]
    long_sections: List[Section] = Field(description="Hook, what the GR says, who benefits, how to apply / what to do, important dates, closing")
    short_hook_mr: str = Field(description="First line of the Short, grabs attention in 3 seconds")
    short_sections: List[Section] = Field(description="2 to 4 sections; whole Short narration under 140 words")
    facts: List[Fact] = Field(description="Every number, date, amount, eligibility rule, deadline and department named in the script")


class Issue(BaseModel):
    problem: str
    fix: str


class Review(BaseModel):
    passed: bool
    score: int = Field(description="0 to 10")
    factual_errors: List[Issue]
    other_issues: List[Issue]
    summary: str


class Candidate(BaseModel):
    index: int
    usefulness: int = Field(description="0 to 10, how useful this GR is to common people")
    reason: str


class Pick(BaseModel):
    ranked: List[Candidate] = Field(description="Candidates ranked best first; leave out pure internal admin orders")
