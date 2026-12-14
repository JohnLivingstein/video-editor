# VideoPipeline

Automated first-cut editing for MushyPolter videos. Full guide comes in Phase 7;
see `SPEC.md` for the plan and `PROGRESS.md` for where the build is.

## First-time setup (Windows, PowerShell)

```powershell
cd "C:\path\to\VideoPipeline"
powershell -ExecutionPolicy Bypass -File .\setup.ps1
.\.venv\Scripts\Activate.ps1
python pipeline.py doctor
```

## Commands that work today

```powershell
python pipeline.py doctor                        # check everything is installed
python pipeline.py doctor --clip "D:\OBS\my recording.mkv"   # time Whisper on your own voice
python pipeline.py check-style mushypolter-longform
python pipeline.py new-style my-style --from mushypolter-longform
```
