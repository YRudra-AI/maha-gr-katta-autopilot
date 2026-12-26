"""Finds recent GRs on the official Maharashtra government GR site.

The listing parser is generic (it looks for links to GR PDFs and the text of
their table row). Run `python -m autopilot.fetch_gr --probe` (or the Probe
workflow) to save a snapshot of the site, so the parser can be tuned to it.
"""
import argparse
import hashlib
import re
import sys
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import List
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

LISTING_URL = "https://gr.maharashtra.gov.in/gr"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; GR-explainer-bot/1.0)"}
TIMEOUT = 60

# GR file names are a 17-18 digit "unique code" whose first 8 digits are the date.
GR_CODE = re.compile(r"(\d{16,20})")
# The site (since 24 Dec 2026) links PDFs as /gr/<code>/mr and /gr/<code>/en; we want the Marathi one.
# Real codes have 18 digits; the listing also shows an old 21-digit entry whose PDF is missing (404).
GR_LINK = re.compile(r"/gr/20\d{16}/mr/?$")
ROW_DATE = re.compile(r"^(\d{2})-(\d{2})-(\d{4})$")


@dataclass
class GR:
    id: str
    title: str
    department: str
    date: str
    pdf_url: str


def _row_text(link) -> str:
    row = link.find_parent("tr") or link.parent
    return " ".join(row.get_text(" ", strip=True).split())


def parse_listing(html: str, base_url: str = LISTING_URL) -> List[GR]:
    soup = BeautifulSoup(html, "html.parser")
    found, seen = [], set()
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if ".pdf" not in href.lower() and not GR_LINK.search(href):
            continue
        url = urljoin(base_url, href)
        m = GR_CODE.search(href)
        gr_id = m.group(1) if m else hashlib.sha1(url.encode()).hexdigest()[:16]
        if gr_id in seen:
            continue
        seen.add(gr_id)
        row = a.find_parent("tr")
        cells = [c.get_text(" ", strip=True) for c in row.find_all("td") if a not in c.find_all("a")] if row else []
        title = max(cells, key=len) if cells else _row_text(a)
        department = cells[1] if len(cells) > 2 else ""
        printed = next((d for d in map(ROW_DATE.match, cells) if d), None)
        if printed:
            date = "".join(reversed(printed.groups()))
        else:
            date = gr_id[:8] if m else ""
        found.append(GR(gr_id, title, department, date, url))
    return found


def list_recent() -> List[GR]:
    resp = requests.get(LISTING_URL, headers=HEADERS, timeout=TIMEOUT)
    resp.raise_for_status()
    grs = parse_listing(resp.text, resp.url)
    if not grs:
        # The listing always shows recent GRs, so none means the site layout changed: fail loudly.
        raise RuntimeError(f"No GR links found at {resp.url}; the site layout may have changed")
    return grs


def download_pdf(gr: GR) -> bytes:
    resp = requests.get(gr.pdf_url, headers=HEADERS, timeout=TIMEOUT)
    resp.raise_for_status()
    if not resp.content.startswith(b"%PDF"):
        raise ValueError(f"Not a PDF: {gr.pdf_url}")
    return resp.content


def probe(out_dir: Path) -> None:
    """Save what the site returns so the parser can be tuned."""
    out_dir.mkdir(parents=True, exist_ok=True)
    resp = requests.get(LISTING_URL, headers=HEADERS, timeout=TIMEOUT)
    (out_dir / "listing.status.txt").write_text(
        f"{resp.status_code} {resp.url}\n" + "\n".join(f"{k}: {v}" for k, v in resp.headers.items()),
        encoding="utf-8",
    )
    (out_dir / "listing.html").write_text(resp.text, encoding="utf-8")
    grs = parse_listing(resp.text, resp.url)
    lines = [f"{g.id}\t{g.date}\t{g.department}\t{g.title}\t{g.pdf_url}" for g in grs]
    (out_dir / "parsed.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"status {resp.status_code}, {len(resp.text)} bytes, {len(grs)} GR links parsed")
    if grs:
        pdf = download_pdf(grs[0])
        (out_dir / "sample.pdf").write_bytes(pdf)
        print(f"sample PDF {len(pdf)} bytes from {grs[0].pdf_url}")


def fill_inbox(inbox: Path, max_pdfs: int = 10, keep_days: int = 7) -> None:
    """Download new, not-yet-covered GRs into inbox/<date>/ for the daily Claude task."""
    import json
    import shutil
    from datetime import date, timedelta

    state_path = Path(__file__).resolve().parent.parent / "brain" / "state.json"
    seen = set()
    if state_path.exists():
        seen = set(json.loads(state_path.read_text(encoding="utf-8")).get("seen_gr_ids", []))
    inbox.mkdir(parents=True, exist_ok=True)
    for old in inbox.iterdir():
        try:
            if old.is_dir() and date.fromisoformat(old.name) < date.today() - timedelta(days=keep_days):
                shutil.rmtree(old)
        except ValueError:
            pass
    already = {p.stem for p in inbox.glob("*/*.pdf")}
    new = [g for g in list_recent() if g.id not in seen and g.id not in already][:max_pdfs]
    day = inbox / date.today().isoformat()
    day.mkdir(exist_ok=True)
    index_path = day / "index.json"
    index = json.loads(index_path.read_text(encoding="utf-8")) if index_path.exists() else []
    for g in new:
        try:
            (day / f"{g.id}.pdf").write_bytes(download_pdf(g))
            index.append(asdict(g))
        except Exception as e:  # noqa: BLE001
            print(f"skip {g.pdf_url}: {e}")
    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(new)} new GRs saved to {day}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", metavar="DIR", help="save a snapshot of the GR site to DIR")
    ap.add_argument("--inbox", metavar="DIR", help="download new GR PDFs into DIR/<date>/")
    args = ap.parse_args()
    if args.inbox:
        fill_inbox(Path(args.inbox))
    elif args.probe:
        probe(Path(args.probe))
    else:
        for g in list_recent():
            print(asdict(g))
    sys.exit(0)
