"""Picks the day's GR and writes the Marathi video plan (long video + Short)."""
import json
from typing import List, Optional

from . import claude_client
from .models import Pick, Review, VideoPlan

WRITER_SYSTEM = """You write scripts for the YouTube channel "{channel}", which explains Maharashtra \
government GRs (शासन निर्णय) to common people in simple, warm, spoken Marathi.

Audience: {audience}.

Rules:
- Every fact must come from the attached GR. Never guess numbers, dates, amounts, eligibility or deadlines.
  If the GR does not say something, do not say it. Say "GR मध्ये याचा उल्लेख नाही" if people will wonder.
- Use everyday Marathi a 10th-pass villager understands. Explain official words in brackets the first time.
- Speak to the viewer directly ("तुम्हाला", "आपल्याला"). Short sentences. No English unless it is a common word.
- Write numbers so a voice reads them correctly: "५,००० रुपये" -> "पाच हजार रुपये"; dates in words in narration,
  digits are fine in on-screen points.
- Long video: about {long_min} to {long_max} minutes of narration (roughly 130 spoken words per minute).
  Order: hook with the single most useful point, what the GR says, who benefits / who it applies to,
  what to do now (steps, documents, office), important dates, short closing asking people to share
  with someone who needs it and to subscribe.
- Short: under 140 spoken words, the one most useful point, ends with "पूर्ण माहिती चॅनेलवरील व्हिडिओमध्ये".
- Titles are honest and specific. No fake urgency, no "मोठी बातमी" style clickbait.
- The description must give the GR number, date, department, and say viewers should read the official
  GR on gr.maharashtra.gov.in before acting.
- List every number, date, amount, eligibility rule, deadline and department you mention in `facts`,
  each with the exact supporting words from the GR.
- Make each video different from past videos: vary the hook and structure; never reuse a past title pattern."""


def _system(cfg: dict) -> str:
    ch = cfg["channel"]
    lo, hi = cfg["video"]["long_target_minutes"]
    return WRITER_SYSTEM.format(channel=ch["name"], audience=ch["audience"], long_min=lo, long_max=hi)


def pick(cfg: dict, candidates: List[dict], perf_notes: str) -> Pick:
    listing = "\n".join(f"{i}. [{c.get('department', '')}] {c['title']}" for i, c in enumerate(candidates))
    prompt = (
        "These GRs were published recently. Rank the ones most useful for common people to know about "
        "(schemes, benefits, subsidies, eligibility changes, deadlines, fees, exams, jobs, farmers, "
        "health, education). Leave out internal admin orders such as single-officer transfers or "
        "budget re-allocations between offices.\n\n"
        f"What has worked on the channel so far:\n{perf_notes}\n\nCandidates:\n{listing}"
    )
    return claude_client.ask(
        model=cfg["claude"]["model"], effort="medium", system=_system(cfg),
        prompt=prompt, output=Pick, max_tokens=8000,
    )


def write(cfg: dict, pdf: bytes, past_titles: List[str], perf_notes: str,
          previous: Optional[VideoPlan] = None, review: Optional[Review] = None) -> VideoPlan:
    parts = [
        "Read the attached GR and write the full video plan for it.",
        "Past video titles (do not repeat their angle or wording):\n" + ("\n".join(past_titles) or "none yet"),
        "What has worked on the channel so far:\n" + perf_notes,
    ]
    if previous is not None and review is not None:
        parts.append(
            "Your previous plan was REJECTED by the fact-checker. Fix every issue below and return the "
            "whole corrected plan.\n\nPrevious plan:\n"
            + previous.model_dump_json(indent=1)
            + "\n\nReview:\n" + review.model_dump_json(indent=1)
        )
    return claude_client.ask(
        model=cfg["claude"]["model"], effort=cfg["claude"]["effort"], system=_system(cfg),
        prompt="\n\n".join(parts), output=VideoPlan, pdf=pdf,
    )


def plan_text(plan: VideoPlan) -> str:
    return json.dumps(plan.model_dump(), ensure_ascii=False, indent=1)
