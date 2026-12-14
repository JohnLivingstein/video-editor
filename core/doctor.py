"""`python pipeline.py doctor`: checks that everything the pipeline needs is installed.

It checks Python packages, ffmpeg, Tesseract, Node.js, the folders, the API key
and the default style profile, then times Whisper on a 30 second speech clip.
"""
import importlib.metadata
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from core import style
from core.config import (API_KEY_NAME, REQUIRED_DIRS, ROOT, api_key_is_set,
                         find_tool, load_config)

# Package names exactly as they appear in requirements.txt.
PACKAGES = ["PyYAML", "python-dotenv", "anthropic", "RapidFuzz",
            "faster-whisper", "pytesseract", "pillow", "numpy"]

# ~95 words, with fillers and a stutter, so we can also see whether Whisper keeps them.
TEST_SPEECH = (
    "Okay, welcome back everybody. Um, today my fans have to stop a time traveler, "
    "and, uh, every failed attempt kills one of them. Reggie says we should use the "
    "blood experiment. Ilia replies that it is against the rules. Let's, let's get "
    "the vote going. Three votes for, two against, so it passes. Um, three, two, "
    "one, go. Oh no. That did not work at all. Uh, so Reggie is gone. Okay, what "
    "do we try next? Let's find out."
)


class Results:
    """Collects check results and prints them as they happen."""

    def __init__(self):
        self.fails = 0
        self.warns = 0

    def ok(self, what, detail=""):
        print(f"  [ OK ] {what}" + (f"  ({detail})" if detail else ""))

    def warn(self, what, detail=""):
        self.warns += 1
        print(f"  [WARN] {what}" + (f"  ({detail})" if detail else ""))

    def fail(self, what, fix=""):
        self.fails += 1
        print(f"  [FAIL] {what}")
        if fix:
            print(f"         Fix: {fix}")


def _run(cmd: list) -> str:
    """Run a program and return what it printed (empty string if it failed)."""
    try:
        p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=120)
        return (p.stdout or "") + (p.stderr or "")
    except Exception:
        return ""


def check_python(r: Results) -> None:
    print("Python")
    v = sys.version_info
    if v >= (3, 10):
        r.ok(f"Python {v.major}.{v.minor}.{v.micro}")
    else:
        r.fail(f"Python {v.major}.{v.minor} is too old", "install Python 3.10 or newer")
    in_venv = sys.prefix != sys.base_prefix
    if in_venv:
        r.ok("running inside the virtual environment")
    else:
        r.warn("not running inside the virtual environment",
               r"activate it first: .\.venv\Scripts\Activate.ps1")
    for name in PACKAGES:
        try:
            r.ok(name, importlib.metadata.version(name))
        except importlib.metadata.PackageNotFoundError:
            r.fail(f"{name} is not installed", "pip install -r requirements.txt")


def check_tools(r: Results, cfg: dict) -> Path | None:
    """Checks ffmpeg/ffprobe/tesseract/node. Returns the ffmpeg path if found."""
    print("Programs")
    ffmpeg = find_tool(cfg, "ffmpeg")
    if ffmpeg:
        r.ok("ffmpeg", _run([ffmpeg, "-version"]).split("\n")[0][:60])
        encoders = _run([ffmpeg, "-hide_banner", "-encoders"])
        for enc, why in (("libx264", "H.264 video for final.mp4"),
                         ("aac", "AAC audio"),
                         ("prores_ks", "transparent MOV overlays")):
            if f" {enc} " in encoders:
                r.ok(f"ffmpeg encoder {enc}", why)
            else:
                r.fail(f"ffmpeg is missing the {enc} encoder ({why})",
                       "install a 'full' ffmpeg build: winget install Gyan.FFmpeg")
        if " h264_amf " in encoders:
            r.ok("ffmpeg encoder h264_amf", "AMD GPU encoding available as an option")
    else:
        r.fail("ffmpeg not found", "winget install Gyan.FFmpeg  (then open a new PowerShell window)")
    if find_tool(cfg, "ffprobe"):
        r.ok("ffprobe")
    else:
        r.fail("ffprobe not found", "it comes with ffmpeg: winget install Gyan.FFmpeg")

    tess = find_tool(cfg, "tesseract")
    if tess:
        r.ok("tesseract (OCR)", (_run([tess, "--version"]).split("\n")[0] or str(tess))[:60])
    else:
        r.fail("tesseract not found", "winget install UB-Mannheim.TesseractOCR")

    node = find_tool(cfg, "node")
    if node:
        r.ok("Node.js", _run([node, "--version"]).strip())
    else:
        r.fail("Node.js not found", "winget install OpenJS.NodeJS.LTS")
    if shutil.which("npm"):
        r.ok("npm")
    else:
        r.fail("npm not found", "it comes with Node.js: winget install OpenJS.NodeJS.LTS")
    return ffmpeg


def check_project(r: Results, cfg: dict) -> None:
    print("Project")
    missing = [d for d in REQUIRED_DIRS if not (ROOT / d).is_dir()]
    if missing:
        r.fail("missing folders: " + ", ".join(missing), "run setup.ps1 again")
    else:
        r.ok("all folders exist")
    if api_key_is_set():
        r.ok(f"{API_KEY_NAME} is set")          # never print the key itself
    else:
        r.fail(f"{API_KEY_NAME} is not set",
               "copy .env.example to .env and paste your key after the = sign")

    name = cfg.get("default_style", "")
    errors, warnings = style.check_profile(name)
    for w in warnings:
        r.warn(f"style '{name}': {w}")
    if errors:
        for e in errors:
            r.fail(f"style '{name}': {e}")
    else:
        r.ok(f"style profile '{name}' is valid")


def _make_speech_clip(ffmpeg: Path, clip: Path | None, out: Path, tmp: Path) -> str | None:
    """Make a 30 s, 16 kHz mono WAV of speech at `out`. Returns an error message or None."""
    if clip:
        # First audio track = the mic track of an OBS recording.
        source, loop = clip, []
    else:
        source, loop = tmp / "tts.wav", ["-stream_loop", "-1"]
        if sys.platform == "win32":
            # Windows' built-in text-to-speech. Paths go in via environment
            # variables so spaces in folder names can't break the command.
            script = ("Add-Type -AssemblyName System.Speech; "
                      "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                      "$s.SetOutputToWaveFile($env:VP_TTS_OUT); "
                      "$s.Speak($env:VP_TTS_TEXT); $s.Dispose()")
            env = dict(os.environ, VP_TTS_OUT=str(source), VP_TTS_TEXT=TEST_SPEECH)
            subprocess.run(["powershell", "-NoProfile", "-Command", script],
                           env=env, capture_output=True, timeout=120)
        else:
            espeak = shutil.which("espeak-ng") or shutil.which("espeak")
            if espeak:
                subprocess.run([espeak, "-w", str(source), TEST_SPEECH],
                               capture_output=True, timeout=120)
        if not source.is_file():
            return ("couldn't make a test voice clip; "
                    "use one of your recordings: python pipeline.py doctor --clip <file>")
    _run([ffmpeg, "-y", *loop, "-i", source, "-map", "0:a:0", "-t", "30",
          "-ar", "16000", "-ac", "1", out])
    if not out.is_file():
        return f"ffmpeg couldn't read audio from {source}"
    return None


def check_whisper(r: Results, cfg: dict, ffmpeg: Path | None, clip: Path | None) -> None:
    print("Whisper speed test (30 s clip)")
    w = cfg["whisper"]
    if ffmpeg is None:
        r.fail("skipped: needs ffmpeg")
        return
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        r.fail("skipped: faster-whisper is not installed", "pip install -r requirements.txt")
        return

    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "clip30.wav"
        problem = _make_speech_clip(ffmpeg, clip, wav, Path(tmp))
        if problem:
            r.fail(problem)
            return
        try:
            # The model is downloaded once (a few hundred MB) into VideoPipeline/models/.
            print(f"  loading model '{w['model']}' (first run downloads it)...")
            t0 = time.time()
            model = WhisperModel(w["model"], device=w["device"], compute_type=w["compute_type"],
                                 download_root=str(ROOT / "models"))
            load_s = time.time() - t0

            t0 = time.time()
            segments, _ = model.transcribe(
                str(wav), language="en", word_timestamps=True,
                vad_filter=bool(w.get("vad", True)),
                initial_prompt=w.get("filler_prompt") or None,
                condition_on_previous_text=False)
            words = [wd.word.strip() for seg in segments for wd in (seg.words or [])]
            took = time.time() - t0
        except Exception as e:
            r.fail(f"Whisper failed: {type(e).__name__}: {e}",
                   "check your internet connection (the model downloads on first use)")
            return

    if not words:
        r.fail("Whisper heard no words in the clip", "try: python pipeline.py doctor --clip <file>")
        return
    speed = 30.0 / took
    r.ok(f"Whisper {w['model']} on {w['device']}",
         f"30 s of audio in {took:.1f} s = {speed:.1f}x real time; model load {load_s:.1f} s")
    print(f"         A 40-minute recording would take about {40 / speed:.0f} min to transcribe.")
    fillers = [x for x in words if x.lower().strip(".,!?") in ("um", "umm", "uh", "uhh")]
    print(f"         Heard {len(words)} words, {len(fillers)} filler(s) (um/uh).")
    print(f"         Start of transcript: {' '.join(words[:14])}...")
    if speed < 1.0:
        r.warn("Whisper is slower than real time",
               "set whisper.model to base.en in config.yaml, or we switch to whisper.cpp + Vulkan")


def run(clip: str | None = None, skip_whisper: bool = False) -> bool:
    """Run every check. Returns True if nothing failed."""
    t0 = time.time()
    cfg = load_config()
    r = Results()
    check_python(r)
    ffmpeg = check_tools(r, cfg)
    check_project(r, cfg)
    if skip_whisper:
        print("Whisper speed test skipped (--skip-whisper)")
    else:
        clip_path = Path(clip).expanduser().resolve() if clip else None
        if clip_path and not clip_path.is_file():
            r.fail(f"clip not found: {clip_path}")
        else:
            check_whisper(r, cfg, ffmpeg, clip_path)

    print()
    if r.fails:
        print(f"Doctor: {r.fails} problem(s) to fix, {r.warns} warning(s).  ({time.time() - t0:.0f} s)")
    else:
        print(f"Doctor: everything OK, {r.warns} warning(s).  ({time.time() - t0:.0f} s)")
    return r.fails == 0
