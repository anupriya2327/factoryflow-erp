# Demo video: how it is made

`demo/FactoryFlow_Demo.mp4` is a **real screen recording of the running application** (React front end +
FastAPI back end + SQLite), driven by Playwright and encoded with FFmpeg. Nothing in it is mocked: every
click creates real database transactions through the same API the screens use, and the scenes assert what
the screen shows (the run fails if a figure is wrong). The only non-application frames are the title card at
the start, the closing card, and the backdrop behind the phone-sized salesman view.

* Order: the nine section 5 steps in the order of the problem statement, both the mobile salesman view
  (scenes 6 and 8) and the admin/production/auditor desktop views.
* Narration: synthetic English speech generated from `scripts/narration.py` (macOS `say`, voice
  "Samantha"); the full text with timings is in `demo/video-script.md`.
* Measured properties of the file (from FFprobe) are in `demo/video_validation.json`.
* The original Playwright recordings (one .webm per scene) are kept in `demo/raw/`.

## Prerequisites

| Tool | Check | Install |
|---|---|---|
| Python 3.12 + requirements | `.venv/bin/python -c "import playwright"` | `pip install -r requirements.txt` |
| Playwright Chromium | `python -m playwright install --dry-run chromium` | `python -m playwright install chromium` |
| FFmpeg + FFprobe | `ffmpeg -version` | macOS `brew install ffmpeg` · Windows `winget install Gyan.FFmpeg` · Linux `apt install ffmpeg` |
| Text to speech (optional) | macOS `say -v ?` | built into macOS; Windows uses System.Speech; Linux `apt install espeak-ng` |

The recorder launches Playwright's full headless Chrome (`channel="chromium"`) because it includes the PDF
viewer used to show the invoice.

## Record

```bash
./start.sh                                   # terminal 1: app on http://127.0.0.1:8000 (demo mode)
./scripts/render_demo_video.sh               # terminal 2: macOS / Linux
# Windows: .\start.ps1  then  .\scripts\render_demo_video.ps1
```

What `scripts/record_demo.py` does:

1. synthesises the narration for each scene into `demo/work/audio/*.wav` (loudness normalised);
2. resets the demo database through `POST /api/demo/reset` (section 5 master data + last month's sample);
3. records each scene in its own browser context at 1920×1080 (desktop) or a 412 px-wide phone layout
   (rendered at 2× and composited on a 1920×1080 backdrop), waiting until each scene is at least as long as its narration;
4. encodes each scene to H.264 (CRF 20, 30 fps, yuv420p) with AAC audio and short fades, then concatenates
   them with `-movflags +faststart`;
5. validates the result with FFprobe (duration, size, codecs, frame rate, audio stream), decodes the whole
   file once to prove it plays, and writes `demo/video_validation.json`; it also exports stills to `screenshots/`.

Options: `--no-audio` (silent recording if no TTS engine), `--voice <name>`, `--rate <wpm>`,
`--encode-only` (re-encode from `demo/raw` + `demo/work` without recording again), `--script-only`
(regenerate `video-script.md` only), `--base <url>`.

## Output

| File | What |
|---|---|
| `demo/FactoryFlow_Demo.mp4` | final video, H.264 + AAC, 1920×1080, 30 fps |
| `demo/video-script.md` | narration text and scene timings |
| `demo/video_validation.json` | FFprobe measurements and per-scene timings |
| `demo/raw/*.webm` | original Playwright recordings, one per scene |
| `screenshots/*.jpg` | stills taken from the final video |

## Troubleshooting

* **"FactoryFlow is not running"** / connection refused: start the app first and check `http://127.0.0.1:8000/api/health`.
* **Reset refused (403):** the server must run with `FACTORYFLOW_DEMO=1` (default) on the seeded demo database.
* **A scene fails with an assertion:** the database was not fresh or the UI changed; rerun (it resets first) and
  read the failing expectation, which names the figure it expected.
* **PDF downloads instead of displaying:** use full Chromium (`python -m playwright install chromium`), not the headless shell.
* **No narration engine:** run with `--no-audio` and read `demo/video-script.md` over the recording.
* **Video looks small or blurry:** keep the defaults (desktop 1920×1080 at 1x; the UI is enlarged by raising the root font size).
