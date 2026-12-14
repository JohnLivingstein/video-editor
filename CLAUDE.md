# VideoPipeline

**Read `SPEC.md` (source of truth) and `PROGRESS.md` (current phase, decisions, known issues) before doing anything.**

- Build phase by phase (SPEC section 13). Stop at the end of each phase and wait for the user's OK.
- The user is on Windows: `pathlib` for every path, PowerShell for every command you give them.
- Ask before installing anything system-wide or touching anything outside this folder.
- Never print, log or commit the API key in `.env`.
- Update `PROGRESS.md` at the end of every phase.
