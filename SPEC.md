# MushyPolter Video Pipeline: Build Spec

Build me an automated video editing pipeline on this computer, following this spec. This file is the source of truth. If something here is unclear or seems wrong, ask me before guessing.

## 0. How to work with me

* Build in the phases listed in section 13. At the end of each phase, stop. Show me what you built, run that phase's "Done when" check in front of me, tell me how to check it myself, and wait for my OK before starting the next phase.
* Keep a `PROGRESS.md` in the project root: the phase we're on, decisions we made, settings I chose, and known issues. Update it at the end of every phase so a new session can pick up where we left off. Add a line to `CLAUDE.md` telling future sessions to read SPEC.md and PROGRESS.md first.
* I'm on Windows. Use `pathlib` for all paths, handle spaces in file names, and give me PowerShell commands.
* Ask before installing anything system-wide, or before changing anything outside the VideoPipeline folder.
* Experience: ⟨beginner, so explain each command before you run it / comfortable with Python⟩

## 1. About me

* Computer: Windows with an AMD GPU. I record with OBS.
* Editor: Wondershare Filmora (latest version).
* Channel: MushyPolter. People Playground gameplay, horizontal, 12–16 min. I narrate live while I play. Fan characters "talk" through fake Discord message screenshots that I make (often 200+ per video) and show on screen while I read them out loud. No captions.
* OBS recordings are MKV with two audio tracks: track 1 = my mic only, track 2 = game audio only.

## 2. Goal

I drop my raw recordings and screenshots into a folder. I get back:

1. A first-cut MP4.
2. A Filmora project (XML) with the same edit on separate tracks, so I polish instead of editing from scratch.
3. An edit report telling me exactly what to double-check.

The pipeline must be easy to adapt to other editing styles (Shorts, other series, other channels) by switching a style profile, not by changing code.

## 3. Folder layout

```
VideoPipeline/
  SPEC.md, PROGRESS.md, CLAUDE.md, README.md
  config.yaml          global settings (paths, model, hardware, defaults)
  .env                 my Anthropic API key. Never hard-code it, print it, or log it.
  styles/              one subfolder per style profile (section 5)
  fonts/               fonts used by profiles
  animator/            the Remotion project (section 10)
  animate/in, animate/out   drop folder for standalone screenshot animation
  1_inbox/             one subfolder per video job
  2_processing/        a job moves here the moment it starts
  3_output/            finished files per job
  4_archive/           originals, moved here only after a successful run
  failed/              failed jobs + error.log
  tests/sample_job/    a tiny test job used by the self-test (section 12)
```

## 4. Job folder

```
1_inbox/<video-name>/
  *.mkv / *.mp4        recordings, used in filename order
  messages/            Discord screenshots named <number>_<character>.png in reading order,
                       e.g. 001_reggie.png, 002_ilia.png
  brief.txt            optional (format below)
  animations.txt       optional custom animation requests (section 10)
  custom/              optional finished animations made elsewhere (e.g. Stewdio),
                       named after the screenshot: 014_reggie.mov
  READY                empty file I add when everything is copied in
```

A job starts only when READY exists AND the folder's total size hasn't changed for 60 seconds. One job at a time.

brief.txt format (every line optional). Create `brief_template.txt`:

```
style: mushypolter-longform
target_length: 14m
premise: my fans must kill a time traveler; every failed attempt kills one fan
keep: the argument about the rules around the blood experiment
cut: the first false start of the intro
notes: free text
```

## 5. Style profiles (this is how the pipeline adapts to other styles)

Each profile is a folder `styles/<name>/`:

```
style.md        editorial rules in plain English (structure, what to keep or cut, tone)
config.yaml     numbers that override the global config (pacing, silence thresholds,
                format/aspect, overlay position, animation defaults, zoom strength,
                callout font/colors, chapter rules on/off, Filmora export on/off)
examples/       2–3 transcripts of finished videos in this style, sections labeled
```

* brief.txt `style:` picks the profile; otherwise use `default_style` from config.yaml.
* Code never hard-codes anything a profile could want to change. If you notice a hard-coded editorial choice, move it into profile config.
* `python pipeline.py new-style <name> --from mushypolter-longform` copies a profile as a starting point.
* `python pipeline.py check-style <name>` validates a profile's config against the schema and reports unknown or missing keys.

Create the first profile, `mushypolter-longform`, with this style.md:

Structure

1. Cold open (0:00 to ~0:45): premise, rules, stakes, ending on the title question and "Let's find out." No pauses, no ums; keep only the cleanest take.
2. Setup (~30s): show the cast and demo the challenge once.
3. Rounds (3–6 of them, 1.5–3 min each, getting shorter as the video goes): a. Debate: me reading messages and reacting. Keep lines that show personality, conflict or jokes. Trim repetitive back-and-forth. b. Vote: always keep the vote count and whether it passes. c. Attempt: keep the "3, 2, 1" and the full action, including silence while it plays out. d. Consequence: keep the reveal of who died and my reaction.
4. Twists (fans arguing with me about the rules, loopholes, betrayals): highest priority to keep, even when long.
5. Finale: last attempt and outcome, then at most a one-line outro.

Cutting rules

* Cut ums, uhs, stutters ("I I", "let's get let's get") and dead air while I'm dragging items or using menus, but keep 1–2s of setup so viewers can see what I'm doing.
* Never cut in the middle of me reading a message.
* Never cut silence while something is happening on screen (explosions, ragdolls, regeneration).
* Keep laughs and reactions after deaths and twists, even after a pause.
* "Okay, welcome back everybody" re-entries can stay as transitions between rounds.
* When I repeat a line (a retake), keep the better take, usually the last one.
* Pacing target: something new every 3–5 seconds (a message, an action or a cut).

Graphics

* Discord screenshots: centered in the upper half of the frame, over the action.
* Text callouts: short summaries of key points as I say them (e.g. the rules in the intro). White pixel font, thick black outline, top-center, max 4 lines of ~6 words. Use them sparingly.
* Zoom-ins: on the character whose message is on screen, and on the action during attempts.

Its config.yaml should start with: horizontal 1920x1080, 60 fps (or match the source), silence threshold -35 dB / 0.5 s, cut padding 80 ms, overlay pop-in animation, max zoom 2x, callout font `fonts/⟨my font⟩.ttf`, chapters on, Filmora export on.

## 6. Pipeline steps

Every step reads from and writes to `2_processing/<job>/work/`, saving its results as files (e.g. `transcript.json`, `ocr.json`, `matches.json`, `units.json`, `cutlist.json`). A step skips its work if its output exists and its inputs haven't changed (store a hash of the inputs). This lets me re-run from any step without redoing slow steps like transcription: `python pipeline.py run <job> --from <step>`.

0. Preflight (fail fast, before any slow work): check that recordings exist and ffprobe can read them, each has the expected audio tracks, screenshots follow the naming rule with no duplicate numbers, images open, the style profile exists and is valid, there's enough free disk space (estimate 3x the recordings' size), and the API key is set. Report every problem at once, not one per run.
1. Prep: probe every recording. Normalize to constant frame rate and a common resolution if needed (OBS can record variable frame rate). Keep track 1 (mic) and track 2 (game) separate.
2. OCR: read each screenshot's text locally (Tesseract or EasyOCR). The character name comes from the filename. Save the text plus line and word positions.
3. Transcribe: run local Whisper on track 1 only, with word-level timestamps and voice activity detection (VAD) to prevent hallucinated text in silences. My GPU is AMD, so pick what works on it (e.g. whisper.cpp with Vulkan, or faster-whisper on the CPU), and tell me the measured speed. Give Whisper the character names from the screenshot filenames as a hint. Keep filler words ("um", "uh"): Whisper tends to drop them, so use a method that keeps them, and verify that on the sample job.
4. Match screenshots to narration: fuzzy-match each screenshot's text against the transcript (rapidfuzz), searching forward from the previous match, since I read them in order. Fall back to finding "<name> says/responds/replies" near the expected spot when I paraphrase. Save a confidence score for each match. Matches below the threshold in config are "unsure".
5. Analyze: silences (from the mic track), filler words and retakes (repeated phrases), plus on-screen motion for every silence (frame difference) and game-audio loudness (track 2). A silence with motion or loud game audio is "action", never auto-cut.
6. Build units: split the timeline into numbered units (U0001, U0002…). Each unit is one of: a speech phrase (split at pauses), a silent gap or an action gap. Each has: id, clip, start, end, type, text with word ids, motion score, and the screenshot ids matched inside it. Code owns all the timestamps from here on.
7. Frames: for Claude, one small frame (~512px wide) per N seconds plus scene changes, capped (config), each labeled with its unit id. Separately, at the start of every zoom candidate, a full-resolution frame for label OCR (step 9).
8. Cut list (Claude, section 8): Claude picks units by id. It never writes timestamps.
9. Resolve zooms: OCR the in-game name labels on the zoom frame and center the zoom on the target character. If not found, or the target is "action", ask Claude for a zoom box on that frame. Smooth 0.3s zoom, max zoom from profile, nearest-neighbor scaling so pixel art stays sharp. While a graphic is on screen, frame the target in the area the graphic doesn't cover.
10. Animate screenshots (section 10): for each screenshot, use the `custom/` file if one exists, else the animations.txt request if one exists, else the profile's default animation. Cache rendered animations by screenshot hash plus request, so re-runs don't re-render.
11. Render MP4: cut on word boundaries plus padding, snapped to the nearest quiet point so words never get clipped. Add ~10ms audio fades at every cut. Mix track 1 + track 2, with game volume and optional ducking (lowering the game while I talk) set in profile config. Layers from bottom to top:
   * gameplay with zooms
   * animated screenshots
   * text callouts

   Graphics are never zoomed. Screenshot timing: from when I start reading until I start the next message, or until I finish reading plus 1s, minimum 2s (profile config). Export H.264/AAC.
12. Filmora XML (FCP7 xmeml): use absolute paths, with all media copied into `3_output/<job>/media/`. Tracks:
   * Track 1: gameplay cuts with the mixed audio.
   * Track 2: each zoom as its own pre-rendered clip (muted), above the matching gameplay, so deleting it reveals the unzoomed footage.
   * Track 3: animated screenshots (transparent MOV).
   * Track 4: callouts as transparent PNGs.
13. Report and finish: write the edit report (section 9), chapters.txt and the outputs (section 9). Move the originals to `4_archive/<job>/`. Only now delete `work/`, and only if `keep_work: false` in config.

## 7. Error handling

* Any failure: move the job to `failed/<job>/` with an `error.log` that names the step, gives a plain-English explanation, the full traceback, and the exact command to resume (`--from <step>`). Never lose or modify originals.
* Retry Claude API calls on rate-limit or network errors with backoff (max 3 tries). Never retry a validation failure more than once.
* Log every external command (ffmpeg, whisper, Remotion) with its full arguments to `job.log`, so any step can be reproduced by hand.
* Record tool versions (Python packages, ffmpeg, Whisper model, Remotion) in job.log. Pin package versions in `requirements.txt` and the animator's `package.json`.

## 8. Calling Claude

* Use the Claude API (Anthropic Python SDK) with the key from .env. Models are set in config.yaml (default `claude-sonnet-5-5`). Let a profile override the model for the cut list.
* Use prompt caching for the parts that don't change between jobs (the system prompt, style.md, examples), so repeated runs cost less.
* Use structured output with a JSON schema. The cut-list response, in this order:
   1. `outline`: the beats of the video (cold open candidates, setup, each round with its debate/vote/attempt/consequence, twists, finale), each as unit ranges. Writing the outline first makes the cuts more coherent.
   2. `keep`: ordered list of unit ranges to keep, with optional word-level trims (`trim_start_word`, `trim_end_word`) and a short reason for any unusual choice.
   3. `place_screenshots`: unit ids for screenshots that had no match or an unsure one.
   4. `callouts`: text + the word id where it appears + duration.
   5. `zooms`: unit range + target (a character name or "action").
   6. `chapters`: title + unit id.
   7. `flags`: anything I should check, with unit ids and why.
* Validate with code before using it:
   * every id exists
   * kept ranges don't overlap
   * no kept range cuts through a screenshot's reading
   * every "action" unit inside a kept beat is kept
   * the final length is within ±25% of target_length if one is given
   * chapters meet YouTube's rules: first at 0:00, at least 3, each ≥10s

  On failure, send the specific errors back once. If it still fails, fail the job with the errors in error.log.
* Log tokens and estimated cost per call and per job.

## 9. Outputs per job (`3_output/<job>/`)

* `final.mp4` and `preview.mp4` (low-res, rendered first so I can watch early)
* `project.xml` + `media/` for Filmora
* `chapters.txt`
* `report.md`, the edit report, short and scannable:
   * original vs final length, % kept, number of cuts
   * unsure or unplaced screenshots, with timestamps in the final video
   * Claude's `flags`
   * the longest stretch without a cut
   * zooms that fell back to Claude's guess
   * cost
   * "Stewdio candidates": the 3–5 biggest moments (deaths, twists), each with its screenshot and a suggested animation prompt I can use in Stewdio
* `cutlist.json`, `units.json`, `job.log`

## 10. Screenshot animation

Remotion (automatic and on command). The Remotion Claude Code plugin/skills are installed; install Node.js if missing. Set up one Remotion project in `animator/`.

* The default animation per profile (e.g. pop-in ~0.25s with a slight bounce, fade-out) is a fixed Remotion component with parameters, not generated each time. That makes it fast, free and consistent.
* Custom requests (`animations.txt` lines like `014: slam in and shake like he's yelling`, or the command below) are sent to Claude with the screenshot image and its OCR word positions. Claude writes a Remotion composition for that screenshot. It may add effects, highlights or emojis on top, but it must not redraw the message text.
* Before accepting a custom animation, render 3–4 still frames and have Claude check them (nothing cut off, text readable, not too fast to read). Save the final prompt + code next to the output so a look can be reused ("do it like 014").
* Command: `python animate.py <screenshot> "<what I want>" --format mov|mp4|gif` renders a low-res preview GIF, asks "Anything to change?", takes plain-English feedback until I say done, then exports.
* Drop folder: files in `animate/in/` come out in `animate/out/` with the default animation. A `.txt` with the same name as a screenshot holds its custom request.
* Formats: MOV ProRes 4444 with transparency for overlays, MP4 on a solid background color from config, GIF for sharing.

Stewdio (hand-made hero moments, outside the pipeline). I'll make special animations with Stewdio in Claude chat and export them myself. The pipeline's only jobs:

* list "Stewdio candidates" in the report (section 9)
* use any file I put in the job's `custom/` folder instead of its own animation, matched by screenshot number

`--from animate` must pick up new custom files without redoing anything earlier.

## 11. Security and safety

* Never print, log or commit the API key.
* Code that Claude generates for animations runs only inside the Remotion project, with no network access, and never touches files outside `animator/` and the job's work folder.
* Never delete anything outside `2_processing/<job>/work/`.

## 12. Commands (all in one CLI where possible)

```
python pipeline.py run <job> [--from <step>] [--preview-only] [--dry-run]
python pipeline.py watch            # the watcher (Phase 4)
python pipeline.py status           # jobs in each folder, current step, last error
python pipeline.py retry <job>      # move a failed job back and resume where it failed
python pipeline.py selftest         # runs tests/sample_job end to end and checks results
python pipeline.py new-style / check-style
python animate.py ...
```

`--dry-run` stops after the cut list and report (no render). `selftest` must pass at the end of every phase from Phase 3 on.

## 13. Phases

Phase 1 – Setup. Install Python packages in a virtual environment, plus ffmpeg, Whisper, OCR and Node.js. Create the folders, global config.yaml, the `mushypolter-longform` profile, .env.example, brief_template.txt, PROGRESS.md and CLAUDE.md. Done when: `python pipeline.py doctor` reports every dependency OK, measures Whisper speed on a 30s clip, and validates the profile.

Phase 2 – Filmora import test. Make a tiny test XML: 2 cuts, 1 screenshot MOV with transparency, 1 zoom clip, 1 callout PNG, and short test media. Tell me how to import it into Filmora. Done when: I've reported what came through, and PROGRESS.md records the export decisions.

Phase 3 – Core job, run by hand. Steps 0–8 and 11–13 without zooms, callouts or custom animations (screenshots use the default animation). Build `tests/sample_job` from a 1–2 min recording and 3–5 screenshots I'll give you. Done when: `selftest` passes, and I've reviewed preview.mp4, the Filmora import and report.md.

Phase 4 – Watcher and status. READY + stable-size rule, one job at a time, `status` and `retry`, running in the background and starting when I log in (Task Scheduler). Done when: dropping the sample job into 1_inbox produces outputs with no other action from me.

Phase 5 – Zooms and callouts. Steps 9 and the zoom/callout layers in the MP4 and XML. Done when: selftest passes and the sample job shows correct zooms with graphics unaffected.

Phase 6 – Animation. Section 10: default animations via Remotion, animations.txt, the animate.py command, the drop folder, `custom/` overrides and Stewdio candidates in the report. Done when: one custom request and one custom/ file both show up correctly in the MP4 and XML.

Phase 7 – README. How to start, stop and check status, retry failed jobs, add or switch style profiles, import into Filmora, use animate.py, hand off Stewdio animations, and fix the 5 most likely problems.

## 14. Later (don't build until I ask)

* Learn from my edits: compare my final Filmora timeline (exported as XML) with the pipeline's cut list, and draft suggested changes to style.md for me to approve.
* Shorts profile: a vertical 9:16 profile that cuts a ≤60s Short from the same job, reframing around the action.

## 15. Code style

Keep it simple: a few small, well-commented Python files (one per step), not a framework. Each step is a function with clear inputs and outputs, so steps can be swapped or re-run independently. Use plain ffmpeg commands I can read. Every step prints what it's doing and how long it took.
