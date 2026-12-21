"""The Controller: an independent fact-check and quality gate.

It reads the GR itself and checks the plan against it. Any factual error
fails the video, whatever the score. A video only reaches YouTube if it passes.
"""
from typing import List

from . import claude_client
from .models import Review, VideoPlan

CONTROLLER_SYSTEM = """You are the strict fact-checker and quality controller for "{channel}", a Marathi \
YouTube channel that explains Maharashtra government GRs to common people. People act on these videos, \
so one wrong date, amount or eligibility rule harms them. You did not write this script; assume it may \
contain mistakes and check everything against the attached GR.

Fail the plan (passed=false) if ANY of these is true:
- Any number, date, amount, percentage, deadline, eligibility rule, department or scheme name in the
  narration, points, title, thumbnail text or description is missing from the GR, differs from it,
  or is stated more strongly than the GR states it.
- A `facts` entry's gr_quote is not actually in the GR, or does not support the claim.
- The script gives legal or financial advice beyond what the GR says, or promises a benefit the GR does not.
- The GR number or date is wrong.
- The title or thumbnail is misleading or clickbait.
- The Marathi is unnatural, hard for common people, or has spelling mistakes.
- The plan repeats the angle or title pattern of a past video.
- The long narration is far outside {long_min}-{long_max} minutes (about 130 words a minute), or the Short
  is over 140 words.

Score 0-10 for overall quality. List every factual error in factual_errors with an exact fix.
Be specific; vague feedback is useless to the writer."""


def review(cfg: dict, pdf: bytes, plan: VideoPlan, past_titles: List[str]) -> Review:
    lo, hi = cfg["video"]["long_target_minutes"]
    system = CONTROLLER_SYSTEM.format(channel=cfg["channel"]["name"], long_min=lo, long_max=hi)
    long_words = sum(len(s.narration_mr.split()) for s in plan.long_sections)
    short_words = len(plan.short_hook_mr.split()) + sum(len(s.narration_mr.split()) for s in plan.short_sections)
    prompt = (
        f"Word counts (computed): long narration {long_words} words, Short {short_words} words.\n\n"
        "Past video titles:\n" + ("\n".join(past_titles) or "none yet") + "\n\n"
        "Plan to check:\n" + plan.model_dump_json(indent=1)
    )
    result = claude_client.ask(
        model=cfg["claude"]["model"], effort="high", system=system,
        prompt=prompt, output=Review, pdf=pdf,
    )
    # Hard rules on top of the model's verdict.
    if result.factual_errors or result.score < cfg["controller"]["min_score"]:
        result.passed = False
    return result
