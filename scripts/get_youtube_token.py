"""Run once on your own computer to let the autopilot upload to your channel.

1. In Google Cloud Console, create an OAuth client of type "Desktop app"
   and download its JSON as client_secret.json next to this file.
2. pip install google-auth-oauthlib
3. python scripts/get_youtube_token.py
4. Sign in with the Google account that owns the channel and allow access.
5. Copy the three values it prints into the repo's GitHub secrets.
"""
import json
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly"]

secret = Path(__file__).with_name("client_secret.json")
flow = InstalledAppFlow.from_client_secrets_file(str(secret), SCOPES)
creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")
info = json.loads(secret.read_text())["installed"]
print("\nAdd these as GitHub secrets (Settings > Secrets and variables > Actions):\n")
print("YT_CLIENT_ID     =", info["client_id"])
print("YT_CLIENT_SECRET =", info["client_secret"])
print("YT_REFRESH_TOKEN =", creds.refresh_token)
