// What the server and the page share: the app, and the owner's live view of the coach (`Cockpit`).
import { arr, bool, int, method, obj, Server, str, WorkspaceId } from "@earendil-works/pi-roam/v1";
import { cockpitPlugin } from "./plugin.ts";

/** The coach's API that `uv run cockpit.py` starts beside Pi Roam: stats, logs and the replay DB's webapp. */
export const COACH_API = "http://127.0.0.1:8766";

export const CockpitApp = cockpitPlugin.app("app");

const Matchup = obj({ matchup: str(), wins: int(), losses: int() });
export const Stats = obj({ today: arr(Matchup), season: arr(Matchup) });
export const Logs = obj({ coach: arr(str()), obs: arr(str()) });

/** The coach as its API answers it, polled while somebody looks; owners only. */
export const Cockpit = cockpitPlugin.remote("cockpit", {
	version: 1,
	params: {},
	hostAddress: () => Server(),
	admission: obj({}),
	state: {
		/** Whether the coach's API answered last; `stats` and `logs` keep what it said before. */
		online: bool(),
		stats: Stats,
		logs: Logs,
	},
	methods: {
		/** The coding project in the coach's repository, made at the first call. */
		openProject: method(obj({}), obj({ project: WorkspaceId })),
	},
});
