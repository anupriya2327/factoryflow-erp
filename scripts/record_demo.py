"""Record the FactoryFlow demo video from the real running application.

Pipeline (all steps are real; nothing is mocked):
  1. reset the demo database through the API (section 5 master data + last month's sample activity)
  2. synthesise the narration for each scene (macOS `say`, Windows System.Speech, or Linux espeak-ng)
  3. drive the real UI with Playwright, one browser context per scene, paced to the narration,
     with Playwright's own video recording (raw .webm kept in demo/raw/)
  4. encode each scene with FFmpeg to H.264 1920x1080 30 fps + AAC narration, then concatenate
  5. validate the MP4 with FFprobe and write demo/video_validation.json

Usage (server must be running in demo mode, e.g. `uvicorn app.main:app --port 8000` from backend/):
    python scripts/record_demo.py                   # full recording -> demo/FactoryFlow_Demo.mp4
    python scripts/record_demo.py --script-only     # just regenerate demo/video-script.md
    python scripts/record_demo.py --no-audio        # silent screen recording (if no TTS engine)
    python scripts/record_demo.py --encode-only     # re-encode from existing demo/work + demo/raw
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import demo_flow as flow  # noqa: E402
from narration import SCENES  # noqa: E402

DEMO = os.path.join(ROOT, "demo")
WORK = os.path.join(DEMO, "work")
RAW = os.path.join(DEMO, "raw")
OUT = os.path.join(DEMO, "FactoryFlow_Demo.mp4")
W, H, FPS = 1920, 1080, 30
# Playwright records CSS pixels, so we record at native size and enlarge the UI by raising the
# root font size (the Tailwind layout is rem-based): desktop reads like a 1536 px screen, the phone
# like a 412 px wide device at 2x density.
DESKTOP_VIEWPORT = {"width": 1920, "height": 1080}
MOBILE_VIEWPORT = {"width": 824, "height": 1784}


def presentation_js(px: int) -> str:
    return ("(() => { const set = () => { if (document.documentElement && (document.contentType || '').includes('html')) "
            f"document.documentElement.style.fontSize = '{px}px'; }}; set(); document.addEventListener('DOMContentLoaded', set); }})();")


TAIL = 0.9  # seconds of picture after the narration ends


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=True, capture_output=True, text=True, **kw)


def ffprobe_duration(path: str) -> float:
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", path]).stdout
    return float(out.strip())


# --------------------------------------------------------------------------- narration
def tts(text: str, wav: str, voice: str, rate: int) -> None:
    system = platform.system()
    if system == "Darwin" and shutil.which("say"):
        aiff = wav.replace(".wav", ".aiff")
        run(["say", "-v", voice, "-r", str(rate), "-o", aiff, text])
        src = aiff
    elif system == "Windows":
        ps = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
              f"$s.Rate = 0; $s.SetOutputToWaveFile('{wav}.tmp.wav'); $s.Speak([Console]::In.ReadToEnd()); $s.Dispose()")
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], input=text, text=True, check=True)
        src = wav + ".tmp.wav"
    elif shutil.which("espeak-ng"):
        run(["espeak-ng", "-v", "en-gb", "-s", str(rate), "-w", wav + ".tmp.wav", text])
        src = wav + ".tmp.wav"
    else:
        raise RuntimeError("No text-to-speech engine found (say / System.Speech / espeak-ng). Use --no-audio.")
    # loudness-normalised mono 48 kHz
    run(["ffmpeg", "-y", "-i", src, "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", "-ac", "1", wav])
    if src != wav and os.path.exists(src):
        os.remove(src)


def write_script(durations: dict[str, float] | None = None) -> None:
    lines = ["# FactoryFlow demo video: narration and scene timings", "",
             "Generated from `scripts/narration.py` by `scripts/record_demo.py`. The video walks through the section 5 "
             "benchmark in the order of the problem statement, on the real running application (React + FastAPI), "
             "showing both the mobile salesman view and the desktop admin views.", "",
             "| # | Scene | View | Narration length |", "|---|---|---|---|"]
    t = 0.0
    for i, (sid, title, kind, text) in enumerate(SCENES, 1):
        dur = durations.get(sid) if durations else None
        lines.append(f"| {i} | {title} | {kind} | {f'{dur:.1f} s (starts {int(t // 60)}:{int(t % 60):02d})' if dur else '–'} |")
        if dur:
            t += dur
    lines += ["", "Scene timings in the final video are the narration length plus the on-screen action, "
              "see `demo/video_validation.json` for the measured file.", ""]
    for i, (sid, title, kind, text) in enumerate(SCENES, 1):
        lines += [f"## {i}. {title}", "", f"*View: {kind} · id `{sid}`*", "", text, ""]
    with open(os.path.join(DEMO, "video-script.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


# --------------------------------------------------------------------------- title cards
LOGO = """<svg width="120" height="120" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#13294B"/>
<path d="M14 44V24l10-6v8l10-6v8l10-6v22z" fill="#0E9F9A"/><path d="M14 44h36" stroke="#fff" stroke-width="3" stroke-linecap="round"/>
<path d="M40 16c6 2 9 6 10 12" stroke="#60A5FA" stroke-width="3" fill="none" stroke-linecap="round"/>
<path d="M47 25l3 3 3-4" stroke="#60A5FA" stroke-width="3" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>"""
CARD_CSS = """<style>@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
*{box-sizing:border-box;margin:0}html{zoom:1.25;background:#06132A}body{width:1536px;height:864px;overflow:hidden;font-family:Inter,system-ui,sans-serif;
background:radial-gradient(circle at 85% 10%,#16406b 0,#0B1F3A 45%,#06132A 100%);color:#fff;padding:72px 96px;position:relative}
.t{font-size:76px;font-weight:800;letter-spacing:-2px}.t span{color:#0E9F9A}.s{font-size:26px;color:#cbd5e1;margin-top:8px}
.row{display:flex;gap:28px;align-items:center}.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-top:36px}
.chip{background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.1);border-radius:14px;padding:16px 18px;font-size:19px;color:#e2e8f0}
.chip b{display:block;color:#5eead4;font-size:13px;letter-spacing:.12em;text-transform:uppercase;margin-bottom:4px}
.foot{position:absolute;left:96px;right:96px;bottom:48px;font-size:16px;color:#94a3b8;display:flex;justify-content:space-between}
.flow{display:flex;gap:10px;align-items:center;margin-top:40px;font-size:19px;color:#e2e8f0;flex-wrap:wrap}
.flow i{font-style:normal;color:#0E9F9A;font-weight:700}.pill{background:rgba(14,159,154,.14);border:1px solid rgba(14,159,154,.4);padding:10px 16px;border-radius:999px}
</style>"""


def card_html(kind: str) -> str:
    if kind == "intro":
        body = f"""<div class="row">{LOGO}<div><div class="t">Factory<span>Flow</span></div>
<div class="s">Integrated Order-to-Audit Management System</div></div></div>
<p style="font-size:30px;margin-top:56px;max-width:1150px;line-height:1.35;color:#f1f5f9">Small food manufacturers run orders, production, inventory and billing in disconnected tools.
FactoryFlow connects them: every transaction entered once, at its source.</p>
<div class="flow"><span class="pill">Salesman order</span><i>→</i><span class="pill">GST invoice & dispatch</span><i>→</i>
<span class="pill">BOM production run</span><i>→</i><span class="pill">Stock ledger</span><i>→</i><span class="pill">Cost per packet</span><i>→</i><span class="pill">Auditor reports</span></div>
<div class="foot"><span>Section 5 benchmark walkthrough · real application recording · dummy data only</span><span>Internship shortlisting submission (individual work)</span></div>"""
    elif kind == "outro":
        mods = [("Sales", "Mobile orders · offline queue · approval"), ("Billing", "GST invoices · PDF · credit notes"),
                ("Production", "BOM versions · runs · variance"), ("Inventory", "Ledger · batches · FEFO · alerts"),
                ("Costing", "Weighted average · overheads · margin"), ("Audit", "Reports · Excel/CSV/PDF · audit trail")]
        chips = "".join(f'<div class="chip"><b>{a}</b>{b}</div>' for a, b in mods)
        body = f"""<div class="row">{LOGO}<div><div class="t">Factory<span>Flow</span></div><div class="s">Order-to-Audit, in one flow</div></div></div>
<div class="grid">{chips}</div>
<div class="grid" style="grid-template-columns:repeat(2,1fr)"><div class="chip"><b>Front end</b>React · TypeScript · Vite · Tailwind CSS · Recharts</div>
<div class="chip"><b>Back end</b>FastAPI · SQLAlchemy · SQLite / PostgreSQL · Pytest · Playwright</div></div>
<div class="foot"><span>Repository: GitHub URL to be added on publication</span><span>All 15 section 5 checks verified by automated tests</span></div>"""
    else:  # phone backdrop
        who = "Salesman A" if kind == "phone-a" else "Salesman B"
        body = f"""<div style="position:absolute;left:96px;top:300px;width:560px"><div class="row" style="gap:16px">{LOGO.replace('120', '56')}
<div style="font-size:30px;font-weight:800">Factory<span style="color:#0E9F9A">Flow</span></div></div>
<p style="font-size:40px;font-weight:700;margin-top:28px">{who}: mobile order entry</p>
<p style="font-size:22px;color:#cbd5e1;margin-top:12px;line-height:1.4">Phone-sized view of the same web app (412 px wide screen). Orders go straight to the factory and queue offline when the network drops.</p></div>"""
    return f"<!doctype html><html><head><meta charset='utf-8'>{CARD_CSS}</head><body>{body}</body></html>"


# --------------------------------------------------------------------------- recording
def record(base: str, audio: dict[str, float], only: set[str] | None, meta: dict | None = None) -> dict[str, dict]:
    from playwright.sync_api import sync_playwright
    meta = meta if meta is not None else {}
    os.makedirs(RAW, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chromium")  # full headless Chrome: real PDF viewer
        for sid, title, kind, _ in SCENES:
            if only and sid not in only:
                continue
            target = audio.get(sid, 4.0) + TAIL
            vdir = os.path.join(WORK, "video", sid)
            shutil.rmtree(vdir, ignore_errors=True)
            mobile = kind == "mobile"
            vp = MOBILE_VIEWPORT if mobile else DESKTOP_VIEWPORT
            ctx = browser.new_context(viewport=vp, device_scale_factor=1, record_video_dir=vdir,
                                      record_video_size=vp, accept_downloads=True)
            if kind != "card":
                user = flow.DESKTOP_SCENES[sid][0]
                ctx.add_init_script(flow.session_script(base, user))
                ctx.add_init_script(flow.CURSOR_JS)
                ctx.add_init_script(presentation_js(32 if mobile else 20))
            page = ctx.new_page()
            t0 = time.monotonic()
            errors: list[str] = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            if kind == "card":
                page.set_content(card_html("intro" if sid == "s01_intro" else "outro"))
                page.wait_for_timeout(1200)  # fonts
                start = time.monotonic()
                page.wait_for_timeout(int(target * 1000))
            else:
                page.goto(base + "/favicon.svg")  # neutral first frame, trimmed away
                start = time.monotonic()
                flow.DESKTOP_SCENES[sid][1](flow.Director(page, base))
                left = target - (time.monotonic() - start)
                if left > 0:
                    page.wait_for_timeout(int(left * 1000))
            end = time.monotonic()
            video = page.video
            ctx.close()
            raw = os.path.join(RAW, f"{sid}.webm")
            shutil.move(video.path(), raw)
            meta[sid] = {"title": title, "kind": kind, "trim": round(start - t0, 3), "length": round(end - start, 3),
                         "audio": audio.get(sid), "console_errors": errors}
            json.dump(meta, open(os.path.join(WORK, "meta.json"), "w"), indent=2)  # progress, for --resume
            print(f"  recorded {sid:<22} {end - start:6.1f}s (narration {audio.get(sid, 0):5.1f}s)"
                  + (f"  CONSOLE ERRORS: {errors}" if errors else ""), flush=True)
        browser.close()
    return meta


def phone_backdrops(base: str) -> None:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chromium")
        pg = b.new_page(viewport={"width": 1920, "height": 1080})
        for k in ("phone-a", "phone-b", "intro", "outro"):
            pg.set_content(card_html(k))
            pg.wait_for_timeout(800)
            pg.screenshot(path=os.path.join(WORK, f"{k}.png"))
        b.close()


# --------------------------------------------------------------------------- encoding
def encode(meta: dict[str, dict], with_audio: bool) -> list[str]:
    segs = []
    os.makedirs(os.path.join(WORK, "seg"), exist_ok=True)
    for sid, title, kind, _ in SCENES:
        m = meta[sid]
        raw = os.path.join(RAW, f"{sid}.webm")
        seg = os.path.join(WORK, "seg", f"{sid}.mp4")
        L = m["length"]
        fade = f"fade=t=in:st=0:d=0.35,fade=t=out:st={max(0, L - 0.35):.2f}:d=0.35"
        if kind == "card":  # static title cards: encode from a pixel-exact still, not the screencast
            card = os.path.join(WORK, "intro.png" if sid == "s01_intro" else "outro.png")
            cmd = ["ffmpeg", "-y", "-loop", "1", "-t", f"{L:.3f}", "-i", card]
        else:
            cmd = ["ffmpeg", "-y", "-ss", f"{m['trim']:.3f}", "-i", raw]
        if kind == "mobile":
            bg = os.path.join(WORK, "phone-a.png" if sid == "s06_salesman_a" else "phone-b.png")
            cmd += ["-loop", "1", "-i", bg]
            vf = (f"[1:v]scale={W}:{H},setsar=1[bg];[0:v]scale=-2:1000:flags=lanczos,"
                  f"pad=iw+12:ih+12:6:6:color=0x0E9F9A[ph];[bg][ph]overlay=x=1180:y=34:shortest=1,fps={FPS},{fade},format=yuv420p[v]")
        else:
            vf = f"[0:v]scale={W}:{H}:flags=lanczos,setsar=1,fps={FPS},{fade},format=yuv420p[v]"
        if with_audio:
            cmd += ["-i", os.path.join(WORK, "audio", f"{sid}.wav")]
            ai = 2 if kind == "mobile" else 1
            vf += f";[{ai}:a]adelay=250|250,apad,afade=t=out:st={max(0, L - 0.3):.2f}:d=0.3[a]"
        cmd += ["-filter_complex", vf, "-map", "[v]"]
        if with_audio:
            cmd += ["-map", "[a]", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2"]
        cmd += ["-t", f"{L:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-r", str(FPS),
                "-video_track_timescale", "15360", seg]
        run(cmd)
        segs.append(seg)
        print(f"  encoded {sid:<22} {ffprobe_duration(seg):6.1f}s", flush=True)
    return segs


def concat(segs: list[str]) -> None:
    lst = os.path.join(WORK, "concat.txt")
    with open(lst, "w") as f:
        f.writelines(f"file '{s}'\n" for s in segs)
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", OUT])


def validate(with_audio: bool, meta: dict) -> dict:
    info = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", OUT]).stdout)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    dur = float(info["format"]["duration"])
    num, den = v["r_frame_rate"].split("/")
    # decode the whole file once to prove it plays end to end
    decode = subprocess.run(["ffmpeg", "-v", "error", "-i", OUT, "-f", "null", "-"], capture_output=True, text=True)
    res = {
        "file": os.path.relpath(OUT, ROOT), "size_mb": round(os.path.getsize(OUT) / 1e6, 1),
        "duration_s": round(dur, 1), "duration_mmss": f"{int(dur // 60)}:{int(dur % 60):02d}",
        "within_4_to_6_min": 240 <= dur <= 360, "within_8_min_limit": dur <= 480,
        "width": v["width"], "height": v["height"], "fps": round(int(num) / int(den), 2), "video_codec": v["codec_name"],
        "profile": v.get("profile"), "pix_fmt": v.get("pix_fmt"),
        "audio_codec": a["codec_name"] if a else None, "audio_channels": a.get("channels") if a else None,
        "narration": bool(a) and with_audio, "full_decode_errors": decode.stderr.strip()[:500] or None,
        "scenes": meta,
    }
    with open(os.path.join(DEMO, "video_validation.json"), "w") as f:
        json.dump(res, f, indent=2)
    return res


def thumbnails() -> None:
    shots = os.path.join(ROOT, "screenshots")
    os.makedirs(shots, exist_ok=True)
    t = 0.0
    picks = {"s02_login_dashboard": ("01-owner-dashboard", 6), "s04_start_run": ("02-production-run-issue", 18),
             "s05_complete_run": ("03-variance-flags", 12), "s06_salesman_a": ("04-salesman-mobile-order", 9),
             "s07_admin_invoice": ("05-gst-invoice", 14), "s09_shortage": ("06-insufficient-stock", 6),
             "s11_costing": ("07-cost-per-packet", 16), "s12_inventory": ("08-stock-summary", 4),
             "s13_reports": ("09-gst-report", 9), "s14_checks": ("10-benchmark-checks", 4)}
    meta = json.load(open(os.path.join(DEMO, "video_validation.json")))["scenes"]
    for sid, *_ in SCENES:
        if sid in picks:
            name, off = picks[sid]
            run(["ffmpeg", "-y", "-ss", f"{t + min(off, meta[sid]['length'] - 0.5):.2f}", "-i", OUT, "-frames:v", "1",
                 "-q:v", "3", os.path.join(shots, f"{name}.jpg")])
        t += meta[sid]["length"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=os.environ.get("E2E_BASE_URL", "http://127.0.0.1:8000"))
    ap.add_argument("--voice", default="Samantha")
    ap.add_argument("--rate", type=int, default=190)
    ap.add_argument("--no-audio", action="store_true")
    ap.add_argument("--script-only", action="store_true")
    ap.add_argument("--encode-only", action="store_true")
    ap.add_argument("--resume", action="store_true", help="continue recording after the last saved scene, on the current database")
    a = ap.parse_args()
    os.makedirs(os.path.join(WORK, "audio"), exist_ok=True)
    if a.script_only:
        write_script()
        print("wrote demo/video-script.md")
        return 0
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            print(f"{tool} not found. Install FFmpeg (see demo/VIDEO_README.md). No video was produced.")
            return 2
    with_audio = not a.no_audio
    meta_path = os.path.join(WORK, "meta.json")
    if a.resume:
        meta = json.load(open(meta_path))
        audio = {sid: ffprobe_duration(os.path.join(WORK, "audio", f"{sid}.wav")) + 0.25 for sid, *_ in SCENES} if with_audio else {}
        todo = {sid for sid, *_ in SCENES if sid not in meta}
        print(f"resuming: {len(todo)} scene(s) left")
        record(a.base, audio, todo, meta)
    elif not a.encode_only:
        audio: dict[str, float] = {}
        if with_audio:
            print("1/5 narration")
            for sid, _, _, text in SCENES:
                wav = os.path.join(WORK, "audio", f"{sid}.wav")
                txt = wav.replace(".wav", ".txt")
                if not (os.path.exists(wav) and os.path.exists(txt) and open(txt).read() == f"{a.voice}|{a.rate}|{text}"):
                    tts(text, wav, a.voice, a.rate)
                    open(txt, "w").write(f"{a.voice}|{a.rate}|{text}")
                audio[sid] = ffprobe_duration(wav) + 0.25
        write_script(audio or None)
        print("2/5 reset demo database via the API")
        flow.reset_demo(a.base)
        print("3/5 recording the real application")
        phone_backdrops(a.base)
        meta = record(a.base, audio, None)
        json.dump(meta, open(meta_path, "w"), indent=2)
    meta = json.load(open(meta_path))
    if a.encode_only:
        phone_backdrops(a.base)
    print("4/5 encoding")
    concat(encode(meta, with_audio))
    print("5/5 validating")
    res = validate(with_audio, meta)
    thumbnails()
    print(json.dumps({k: v for k, v in res.items() if k != "scenes"}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
