# Daily Claude task: pick a GR, write the script, fact-check it

This file is the instruction for the scheduled Claude task that runs every day at 11:00 IST
(after the "Fetch new GRs" workflow fills `inbox/`). Claude does the thinking here; GitHub Actions
then makes and uploads the videos when `plans/<date>/review.json` is pushed.

## Steps

1. `git pull`. Read `config/channel.yaml`, `brain/state.json`, `autopilot/models.py`,
   `autopilot/writer.py` (WRITER_SYSTEM = the writing rules) and `autopilot/controller.py`
   (CONTROLLER_SYSTEM = the checking rules). Run `pip install -q pydantic pyyaml` if needed.
2. Today's folder is `plans/<today's date in IST, YYYY-MM-DD>/`. If it already has `review.json`, stop.
3. Candidates: every `inbox/*/index.json` entry whose `id` is not in `brain/state.json` `seen_gr_ids`
   and not in any `plans/*/meta.json`. If there are none, stop and say "No new GR today".
4. Rank candidates by usefulness to common people (schemes, benefits, eligibility, deadlines, fees,
   farmers, students, jobs, health). Skip internal admin orders (single-officer postings, budget
   re-allocations, building sanctions). Add the ids you judged not useful to `seen_gr_ids`.
5. For the best candidate, read the PDF by turning every page into an image
   (`pdftoppm -r 80 -png <pdf> /tmp/gr/p`) and looking at each page. Do NOT use `pdftotext`:
   these PDFs use an old font encoding and the text comes out scrambled.
6. Write `plan.json` as a `VideoPlan` (see `autopilot/models.py`), following every rule in
   WRITER_SYSTEM. Long narration about 520 to 1,000 words; Short under 140 words.
   Every number, date, amount, eligibility rule, deadline and department goes in `facts`
   with the exact supporting GR words.
7. Controller: check the plan independently. Use a fresh subagent that gets only the page
   images, `plan.json`, the past titles and CONTROLLER_SYSTEM, and returns a `Review` JSON.
   Write it to `review.json`. It passes only with `passed: true`, no `factual_errors`,
   and `score` at least `controller.min_score`.
8. If it fails, fix every issue and check again (at most 2 rewrites). If it still fails, add the
   GR to `brain/state.json` `skipped` with the reason and go back to step 5 with the next candidate
   (at most 3 GRs a day). If none passes, do not create `review.json`; stop and report why.
9. Write `meta.json`: `{"gr_id": "<id>", "pdf_url": "<pdf_url from index.json>"}`.
10. Validate:
    `python -c "from autopilot.models import VideoPlan, Review; import pathlib as p; d=p.Path('plans/<date>'); VideoPlan.model_validate_json((d/'plan.json').read_text()); r=Review.model_validate_json((d/'review.json').read_text()); assert r.passed"`
11. Commit `plans/<date>/` and `brain/state.json` with message `plan: <date> <gr_id>` and push to `main`.
    The push starts the "Make and upload videos" workflow.
12. Report in one short paragraph: the GR chosen, the title, the Controller score, or why nothing was posted.
