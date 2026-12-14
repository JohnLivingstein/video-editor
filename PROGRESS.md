# PROGRESS

## Where we are

**Phase 1 (Setup): files built, NOT yet signed off.** The "Done when" check
(`python pipeline.py doctor` all OK + Whisper speed measured) still has to be run
on the user's Windows PC. Do not start Phase 2 until the user has run it and said OK.

## How Phase 1 was built (important for the next session)

It was written in a cloud Linux session, not on the Windows PC (the PC's folders
weren't reachable from the cloud session). So:

- Tested on Linux: `doctor` (packages, ffmpeg + encoders, node, folders, key, profile),
  `check-style` (valid profile, and a broken one: unknown / missing / wrong-type keys),
  `new-style`, clip paths with spaces.
- NOT tested anywhere yet: `setup.ps1`, the Windows text-to-speech test clip in
  `doctor`, Tesseract detection on Windows, and the Whisper speed test (the cloud
  session couldn't download the model). Expect to fix small things on first run.

## Answers from the user (Dec 14)

1. **Experience: beginner with Python.** Explain every command before running it.
2. **Callout font: Rubik.** Downloaded from Google Fonts (open license, see
   `fonts/Rubik-OFL.txt`) as `fonts/Rubik.ttf`. It is a variable font, so the profile
   has `callouts.font_weight` (set to Bold - my pick, confirm in Phase 5). Note: plain
   Rubik is not a pixel font although style.md says "white pixel font"; if the user
   meant a variant such as "Rubik Pixels", swap the file and `callouts.font`.
3. **Building continues in a Claude Code session on the Windows PC.** First job there:
   run `setup.ps1` and `python pipeline.py doctor`, fix whatever breaks, get the OK
   for Phase 1, then start Phase 2.

## Decisions

- **Whisper: faster-whisper on the CPU, model `small.en`, int8, VAD on** (config.yaml
  `whisper:`). Reason: works on any machine with no GPU drivers to fight. If the
  measured speed on the PC is too slow, options are `base.en`, or whisper.cpp with Vulkan.
- **Keeping fillers (um/uh):** an `initial_prompt` written with fillers
  (`whisper.filler_prompt`) + `condition_on_previous_text=False`. `doctor` prints how
  many fillers it heard. Must be verified on the sample job in Phase 3 (SPEC step 3).
- **Whisper model is stored in `VideoPipeline/models/`**, not the user-profile cache,
  so nothing is written outside the project folder.
- **OCR: Tesseract** via pytesseract. `tools.tesseract` in config.yaml can hold a full
  path; on Windows the default install folder is also searched.
- **Profile schema is hand-written in `core/style.py` (`SCHEMA`)**, no extra library.
  Add new editorial settings there AND in each profile's config.yaml.
- Code layout: `pipeline.py` (CLI) + `core/` (one small file per concern). Pipeline
  steps will go in `steps/`, one file per step, from Phase 3.
- Python packages pinned in `requirements.txt` (versions resolved Dec 2026 on Python 3.13).

## Settings I picked that the user did not specify (confirm or change)

In `styles/mushypolter-longform/config.yaml`: `audio.game_volume: 0.35`, ducking off
(-8 dB if turned on), `matching.unsure_below: 70`, `overlay.max_width_pct: 60`,
`cuts.keep_setup_s: 1.5`, callout `font_size: 64` / `outline_px: 8`.
In `config.yaml`: frames for Claude every 10 s, max 120; MP4 animation background `#00B140`.

## Known issues

- `styles/mushypolter-longform/examples/` is empty; 2-3 labeled transcripts wanted.
- `run`, `selftest` (Phase 3) and `watch`, `status`, `retry` (Phase 4) only print a
  "not built yet" message.
- `README.md` is a stub until Phase 7.
