// The coach's API (`src/api/routers/cockpit.py`), its answers checked where they come in.
import { arr, checkValue, obj, type Static, str } from "@earendil-works/pi-roam/v1";
import { COACH_API, type Logs, Stats } from "./contract.ts";

const Info = obj({ project_dir: str() });
const Tail = obj({ lines: arr(str()) });

/** How many lines of each log the page shows. */
const LINES = 300;
const TIMEOUT_MS = 4_000;

export async function readStats(signal: AbortSignal): Promise<Static<typeof Stats>> {
	return checked(Stats, await get("/api/cockpit/stats", signal));
}

export async function readLogs(signal: AbortSignal): Promise<Static<typeof Logs>> {
	const [coach, obs] = await Promise.all(
		["coach", "obs"].map(async (name) =>
			checked(Tail, await get(`/api/cockpit/logs/${name}?lines=${LINES}`, signal)),
		),
	);
	return { coach: coach!.lines, obs: obs!.lines };
}

export async function readProjectDir(signal?: AbortSignal): Promise<string> {
	return checked(Info, await get("/api/cockpit", signal)).project_dir;
}

async function get(path: string, signal?: AbortSignal): Promise<unknown> {
	const response = await fetch(COACH_API + path, {
		signal: AbortSignal.any([AbortSignal.timeout(TIMEOUT_MS), ...(signal === undefined ? [] : [signal])]),
	});
	if (!response.ok) throw new Error(`cockpit: ${path} answered ${response.status}`);
	return response.json();
}

function checked<S extends Parameters<typeof checkValue>[0]>(schema: S, value: unknown): Static<S> {
	const problem = checkValue(schema, value);
	if (problem !== undefined) throw new Error(`cockpit: unexpected answer from the coach's API: ${String(problem)}`);
	return value as Static<S>;
}
