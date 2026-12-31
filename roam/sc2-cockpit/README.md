# SC2 Cockpit

The SC2 AI coach in one Pi Roam window: the replay DB, win/loss stats, the live logs and a coding agent that works in
this repository, on this plugin too. The coach itself (`coach.py`) and `obs_client.py` run on their own.

## What it adds

- **SC2 Cockpit** (app, a tile on Home) with five panes the person drags, splits and resizes:
  - **Replay DB**: the webapp in `webapp/`, framed from the coach's API.
  - **Stats**: today's and this season's wins and losses by matchup, as `repcli.py stats --watch`.
  - **Coach log**: `logs/_obs_watcher.log`, which `obs_client.py` mirrors to its console.
  - **OBS client**: `logs/obs_client.log`, the screen changes sent to OBS.
  - **Agent**: a Roam coding session in the repository, with its terminals behind "+".

## Models from the Pi CLI

The agent can use the Pi CLI's logins instead of its own. In `~/.config/pi/server/default/models.json`, one entry per
provider, read live:

```json
{ "providers": { "anthropic": { "apiKey": "!pi auth print-bearer-token --provider anthropic --min-expiry 5m" } } }
```

Roam asks the CLI for a token at each request and stores none; the CLI refreshes it. Use `print-api-key` for a provider
the CLI has an API key for.

## How it works

`uv run cockpit.py` starts the coach's API on port 8766 and Roam, and opens the app. `server.ts` polls that API
(`src/api/routers/cockpit.py`) while a page shows the cockpit; it starts no process, so applying a change here never
stops the coach.

| To change | Edit |
| --- | --- |
| what the panes show | `cockpit.tsx`, `stats-pane.tsx`, `log-pane.tsx`, `agent-pane.tsx` |
| which panes there are and how they start | `layout.ts` (a new pane also goes into `ALL`), `cockpit.tsx` |
| the data | `src/api/routers/cockpit.py`, then `coach-api.ts`, `contract.ts`, `server.ts` |

After an edit: `npm run check`, `npm test`, then apply (`pi__control__plugins__apply`, or Apply on the Plugins page).
A change of the Python API needs `cockpit.py` started again.

Only owners of the Pi can use it, and only on this machine: the replay DB is framed from `127.0.0.1`.
