# महा GR कट्टा autopilot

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
| `ANTHROPIC_API_KEY` | console.anthropic.com > API keys |
| `ELEVENLABS_API_KEY` | elevenlabs.io > Profile > API keys (or use Google, below) |
| `ELEVENLABS_VOICE_ID` | The voice you pick in ElevenLabs |
| `GOOGLE_TTS_API_KEY` | Only if `voice.provider` is `google` in `config/channel.yaml` |
| `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN` | Run `scripts/get_youtube_token.py` once (instructions inside) |

Then open **Actions > Daily video > Run workflow** with "dry run" ticked to test without uploading.
The videos appear under the run's artifacts.

## Settings

Everything you might change is in `config/channel.yaml`: publish times, voice, colours,
video length, and how strict the Controller is.
