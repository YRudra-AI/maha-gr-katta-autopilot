"""Daily autopilot run for महा GR कट्टा.

  python -m autopilot.main                 # full run: find GR, write, check, make, upload
  python -m autopilot.main --dry-run       # everything except the upload
  python -m autopilot.main --pdf gr.pdf    # use a GR PDF you give it instead of fetching
  python -m autopilot.main --stats         # refresh view counts into the brain
"""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from . import brain, controller, fetch_gr, video, writer, youtube
from .config import OUT_DIR, load


def log(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


def candidates_from_site(state: dict, cfg: dict) -> list:
    grs = [g for g in fetch_gr.list_recent() if g.id not in state["seen_gr_ids"]]
    log(f"{len(grs)} new GRs on the site")
    if not grs:
        return []
    ranked = writer.pick(cfg, [g.__dict__ for g in grs[:60]], brain.performance_notes(state)).ranked
    ordered = [grs[c.index] for c in ranked if 0 <= c.index < len(grs) and c.usefulness >= 5]
    keep = {g.id for g in ordered}
    for g in grs[:60]:  # GRs judged not useful are not reconsidered tomorrow
        if g.id not in keep:
            state["seen_gr_ids"].append(g.id)
    for c in ranked[:5]:
        log(f"  candidate {c.index} usefulness {c.usefulness}: {c.reason}")
    return ordered


def make_plan(cfg: dict, state: dict, pdf: bytes, report: list):
    """Write, check, and rewrite until the Controller passes the plan, or give up."""
    titles = brain.past_titles(state)
    notes = brain.performance_notes(state)
    plan = writer.write(cfg, pdf, titles, notes)
    for attempt in range(cfg["controller"]["max_rewrites"] + 1):
        rev = controller.review(cfg, pdf, plan, titles)
        report.append(f"Controller attempt {attempt + 1}: score {rev.score}, passed {rev.passed}. {rev.summary}")
        for e in rev.factual_errors:
            report.append(f"  factual error: {e.problem} -> {e.fix}")
        for e in rev.other_issues:
            report.append(f"  issue: {e.problem} -> {e.fix}")
        if rev.passed:
            return plan, rev
        if attempt < cfg["controller"]["max_rewrites"]:
            plan = writer.write(cfg, pdf, titles, notes, previous=plan, review=rev)
    return None, rev


def run(args) -> int:
    cfg = load()
    state = brain.load()
    stamp = datetime.now().strftime("%Y-%m-%d")
    out = OUT_DIR / stamp
    out.mkdir(parents=True, exist_ok=True)
    report = [f"# Run {stamp}"]

    if args.pdf:
        sources = [(Path(args.pdf).stem, Path(args.pdf).read_bytes(), "")]
    else:
        sources = None
        cands = candidates_from_site(state, cfg)[: cfg["controller"]["max_grs_per_day"]]

    def iter_sources():
        if sources is not None:
            yield from sources
            return
        for g in cands:
            try:
                yield g.id, fetch_gr.download_pdf(g), g.pdf_url
            except Exception as e:  # noqa: BLE001
                report.append(f"Could not download {g.pdf_url}: {e}")
                state["skipped"].append({"gr_id": g.id, "reason": f"download: {e}", "at": brain.now_iso()})

    result = None
    for gr_id, pdf, pdf_url in iter_sources():
        log(f"Working on GR {gr_id}")
        report.append(f"\n## GR {gr_id} {pdf_url}")
        if gr_id not in state["seen_gr_ids"]:
            state["seen_gr_ids"].append(gr_id)
        plan, rev = make_plan(cfg, state, pdf, report)
        if plan is None:
            state["skipped"].append({"gr_id": gr_id, "reason": f"controller score {rev.score}", "at": brain.now_iso()})
            log("Controller rejected this GR; trying the next one")
            continue
        result = (gr_id, pdf_url, plan)
        break

    if result is None:
        report.append("\nNo video today: no GR passed the Controller.")
        _finish(state, out, report, ok=False)
        return 0

    gr_id, pdf_url, plan = result
    (out / "plan.json").write_text(writer.plan_text(plan), encoding="utf-8")
    log("Plan passed. Making videos")
    files = video.build(plan, cfg, out)
    report.append(f"\nLong video {files['long_seconds']:.0f}s, Short {files['short_seconds']:.0f}s")

    if files["short_seconds"] > cfg["video"]["short_max_seconds"] + 2:
        report.append("Short is too long for YouTube Shorts; it will be uploaded as a normal video.")

    tags = list(dict.fromkeys(cfg["youtube"]["default_tags"] + plan.tags))
    record = {"gr_id": gr_id, "gr_number": plan.gr_number, "title": plan.title_mr, "pdf_url": pdf_url,
              "made_at": brain.now_iso(), "views": None}

    if args.dry_run:
        report.append("Dry run: nothing uploaded.")
    else:
        long_id = youtube.upload(
            cfg, files["long"], title=plan.title_mr, description=plan.description_mr, tags=tags,
            when_utc=youtube.publish_at(cfg, cfg["schedule"]["publish_time"]), thumbnail=files["thumbnail"],
        )
        short_title = f"{plan.title_mr[:85]} #Shorts"
        short_desc = plan.description_mr + f"\n\nपूर्ण व्हिडिओ: https://youtu.be/{long_id}"
        short_id = youtube.upload(
            cfg, files["short"], title=short_title, description=short_desc, tags=tags,
            when_utc=youtube.publish_at(cfg, cfg["schedule"]["short_publish_time"]),
        )
        record.update({"youtube_id": long_id, "short_id": short_id})
        report.append(f"Uploaded and scheduled: https://youtu.be/{long_id} and https://youtu.be/{short_id}")

    state["videos"].append(record)
    _finish(state, out, report, ok=True)
    return 0


def _finish(state: dict, out: Path, report: list, ok: bool) -> None:
    state["runs"].append({"at": brain.now_iso(), "ok": ok})
    state["runs"] = state["runs"][-90:]
    brain.save(state)
    text = "\n".join(report) + "\n"
    (out / "report.md").write_text(text, encoding="utf-8")
    print(text)


def publish_plan(plan_path: str, dry_run: bool) -> int:
    """Make and upload videos from a plan the daily Claude task already wrote and checked.

    The plan folder must hold plan.json, review.json (the Controller's verdict) and meta.json
    ({"gr_id": ..., "pdf_url": ...}). Nothing is made unless review.json says passed.
    """
    from .models import Review, VideoPlan

    cfg = load()
    state = brain.load()
    folder = Path(plan_path).parent if plan_path.endswith(".json") else Path(plan_path)
    if (folder / "published.json").exists():
        print(f"{folder} already published")
        return 0
    plan = VideoPlan.model_validate_json((folder / "plan.json").read_text(encoding="utf-8"))
    review = Review.model_validate_json((folder / "review.json").read_text(encoding="utf-8"))
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    if not review.passed or review.factual_errors or review.score < cfg["controller"]["min_score"]:
        print(f"Controller did not pass {folder}; nothing made.")
        return 0

    out = OUT_DIR / folder.name
    files = video.build(plan, cfg, out)
    (out / "plan.json").write_text(writer.plan_text(plan), encoding="utf-8")
    report = [f"# Publish {folder.name}", f"GR {meta.get('gr_id')} {meta.get('pdf_url', '')}",
              f"Controller score {review.score}. {review.summary}",
              f"Long video {files['long_seconds']:.0f}s, Short {files['short_seconds']:.0f}s"]
    tags = list(dict.fromkeys(cfg["youtube"]["default_tags"] + plan.tags))
    record = {"gr_id": meta.get("gr_id"), "gr_number": plan.gr_number, "title": plan.title_mr,
              "pdf_url": meta.get("pdf_url"), "made_at": brain.now_iso(), "views": None}
    import os
    if not dry_run and (os.environ.get("VOICE_PROVIDER") or cfg["voice"]["provider"]) == "silent":
        report.append("Voice is 'silent' (no voice key yet), so nothing was uploaded.")
        dry_run = True
    if dry_run:
        report.append("Dry run: nothing uploaded.")
    else:
        long_id = youtube.upload(
            cfg, files["long"], title=plan.title_mr, description=plan.description_mr, tags=tags,
            when_utc=youtube.publish_at(cfg, cfg["schedule"]["publish_time"]), thumbnail=files["thumbnail"],
        )
        short_id = youtube.upload(
            cfg, files["short"], title=f"{plan.title_mr[:85]} #Shorts",
            description=plan.description_mr + f"\n\nपूर्ण व्हिडिओ: https://youtu.be/{long_id}", tags=tags,
            when_utc=youtube.publish_at(cfg, cfg["schedule"]["short_publish_time"]),
        )
        record.update({"youtube_id": long_id, "short_id": short_id})
        report.append(f"Uploaded and scheduled: https://youtu.be/{long_id} and https://youtu.be/{short_id}")
        (folder / "published.json").write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        state["videos"].append(record)
    if meta.get("gr_id") and meta["gr_id"] not in state["seen_gr_ids"]:
        state["seen_gr_ids"].append(meta["gr_id"])
    _finish(state, out, report, ok=True)
    return 0


def stats() -> int:
    state = brain.load()
    ids = [v["youtube_id"] for v in state["videos"] if v.get("youtube_id")]
    if not ids:
        print("No published videos yet.")
        return 0
    counts = youtube.views(ids)
    for v in state["videos"]:
        if v.get("youtube_id") in counts:
            v["views"] = counts[v["youtube_id"]]
    brain.save(state)
    print(json.dumps(counts, indent=1))
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--pdf")
    ap.add_argument("--stats", action="store_true")
    ap.add_argument("--plan", help="publish a plan folder written by the daily Claude task")
    ap.add_argument("--check-youtube", action="store_true", help="check the YouTube login secrets")
    a = ap.parse_args()
    if a.check_youtube:
        print("YouTube login OK, channel:", youtube.whoami())
        sys.exit(0)
    if a.stats:
        sys.exit(stats())
    if a.plan:
        sys.exit(publish_plan(a.plan, a.dry_run))
    sys.exit(run(a))
