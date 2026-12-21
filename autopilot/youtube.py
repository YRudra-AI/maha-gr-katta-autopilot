"""Uploads to YouTube and reads view counts, with an OAuth refresh token stored as a secret."""
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List
from zoneinfo import ZoneInfo

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly"]


def _service():
    creds = Credentials(
        token=None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        token_uri="https://oauth2.googleapis.com/token",
        scopes=SCOPES,
    )
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def publish_at(cfg: dict, hhmm: str) -> str:
    """Today's (or tomorrow's, if already past) publish time, as UTC ISO 8601."""
    tz = ZoneInfo(cfg["schedule"]["timezone"])
    now = datetime.now(tz)
    h, m = (int(x) for x in hhmm.split(":"))
    when = now.replace(hour=h, minute=m, second=0, microsecond=0)
    if when <= now + timedelta(minutes=15):
        when += timedelta(days=1)
    return when.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")


def upload(cfg: dict, video: Path, *, title: str, description: str, tags: List[str],
           when_utc: str, thumbnail: Path = None) -> str:
    yt = _service()
    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:4900],
            "tags": tags[:30],
            "categoryId": cfg["youtube"]["category_id"],
            "defaultLanguage": "mr",
            "defaultAudioLanguage": "mr",
        },
        "status": {
            "privacyStatus": "private",   # required for scheduled publishing
            "publishAt": when_utc,
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": cfg["youtube"]["contains_synthetic_media"],
        },
    }
    media = MediaFileUpload(str(video), mimetype="video/mp4", resumable=True, chunksize=8 * 1024 * 1024)
    request = yt.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        _, response = request.next_chunk()
    video_id = response["id"]
    if thumbnail is not None:
        try:
            yt.thumbnails().set(videoId=video_id, media_body=MediaFileUpload(str(thumbnail))).execute()
        except HttpError as e:  # custom thumbnails need a verified channel
            print(f"Thumbnail not set: {e}")
    return video_id


def views(video_ids: List[str]) -> Dict[str, int]:
    yt = _service()
    result = {}
    for i in range(0, len(video_ids), 50):
        resp = yt.videos().list(part="statistics", id=",".join(video_ids[i:i + 50])).execute()
        for item in resp.get("items", []):
            result[item["id"]] = int(item["statistics"].get("viewCount", 0))
    return result


def whoami() -> str:
    """Confirms the stored login works: returns the channel it can upload to."""
    resp = _service().channels().list(part="snippet", mine=True).execute()
    items = resp.get("items", [])
    return ", ".join(f"{i['snippet']['title']} ({i['id']})" for i in items) or "no channel on this account"
