# महा GR कट्टा autopilot

**How it runs (no API key):** at 10:00 IST the "Fetch new GRs" workflow saves new GR PDFs to
`inbox/`. A daily Claude scheduled task (instructions in `DAILY_TASK.md`) picks a GR, writes the
script and fact-checks it, then pushes `plans/<date>/`. That push starts "Make and upload videos".
The older all-in-GitHub route (`Daily video`, needs `ANTHROPIC_API_KEY`) is kept for manual use.

Every day this repo finds a new Maharashtra government GR, explains it in simple Marathi,
fact-checks the script against the GR, makes a long video, a Short and a thumbnail, and
schedules them on YouTube. It runs on GitHub Actions, so no computer needs to stay on.

## How a daily run works

1. **Find new GRs** on gr.maharashtra.gov.in (`autopilot/fetch_gr.py`).
2. **Pick** the GR most useful to common people (Claude ranks them).
3. **Write** the Marathi plan: long script, Short script, title, description, thumbnail text,
   and a list of every fact with the exact GR words behind it (`autopilot/writer.py`).
4. **Controller** (`autopilot/controller.py`) reads the GR independently and fails the plan on any
   factual error or a score under 8/10. The writer gets 2 rewrites; then the next GR is tried.
   If nothing passes, nothing is posted that day.
5. **Voice** in Marathi (ElevenLabs v3 or Google Chirp 3 HD), **slides and captions**, assembled with ffmpeg.
6. **Upload** both videos as scheduled (long at 18:00 IST, Short at 19:30 IST).
7. **Brain** (`brain/state.json`) records covered GRs and views, and feeds them into tomorrow's picks.

## One-time setup

Add these in **Settings > Secrets and variables > Actions > New repository secret**:

| Secret | Where it comes from |
| --- | --- |
| `ANTHROPIC_API_KEY` | Not needed for the daily Claude task route |
| `ELEVENLABS_API_KEY` | elevenlabs.io > Profile > API keys (or use Google, below) |
| `ELEVENLABS_VOICE_ID` | The voice you pick in ElevenLabs |
| `GOOGLE_TTS_API_KEY` | Only if `voice.provider` is `google` in `config/channel.yaml` |
| `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN` | Run `scripts/get_youtube_token.py` once (instructions inside) |

**YouTube token from a phone (no computer):** in Google Cloud, create an OAuth client of type
"Web application" with redirect URI `https://developers.google.com/oauthplayground`, publish the
OAuth consent screen to "In production" (in "Testing", tokens expire after 7 days), then in the
OAuth Playground use your own credentials, authorize the scopes
`https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly`,
and exchange the code for a refresh token.

Then open **Actions > Daily video > Run workflow** with "dry run" ticked to test without uploading.
The videos appear under the run's artifacts.

## Settings

Everything you might change is in `config/channel.yaml`: publish times, voice, colours,
video length, and how strict the Controller is.
