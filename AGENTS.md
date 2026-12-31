# SC2 AI coach

LLM backed "coach" to talk to during a Starcraft2 gaming session (microphone, TTS, STT). 

Backed with a replay database and integrated with the Starcraft 2 game client. 

Personal, dev-time only. This is run from vscode during a gaming session. 

## Developement

**Always use uv to run Python or python tools**: 
```sh
uv run coach.py --repl
uv run repcli.py --help
uv run pytest tests/unit
```

## Running the app

During developement, testing, you may run: 
- The CLI `uv run repcli.py --validate`
- The full app in text-only mode `uv run coach.py --repl`

## CI checks

`.pi/extensions/ci-checks.ts` runs what CI runs (lockfile, Ruff, unit tests) before Pi stops, when Python code, tests, templates or config changed. Needs Docker. When you change a check in `.github/workflows`, change it there and in `.pi/ci.env` too.

## Agent skills


### Browser and Frontend testing

Use the playwright skill to access api / frontend during testing. 

Make sure to run playwright with the  --headed flag during tests. 
If you need to save files during a playwright session, put them into .playwright-cli/
