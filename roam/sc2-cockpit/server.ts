// The cockpit on the server: the coach's API polled while a page holds `Cockpit`, the agent's project, and the page's
// leave to frame the replay DB's webapp. It starts no process: an apply restarts everything here, and must never take
// the coach down with it.
import { contribute, defineFacet, type FacetHost, type PiRoamPrincipal, type Static } from "@earendil-works/pi-roam/v1";
import { admitOwner, Http } from "@earendil-works/pi-roam/v1/server";
import { readLogs, readStats } from "./coach-api.ts";
import { COACH_API, Cockpit, type Logs, type Stats } from "./contract.ts";
import { cockpitPlugin } from "./plugin.ts";
import { CoachProject, serveCoachProject } from "./project.ts";

const LOGS_EVERY_MS = 1_000;
const STATS_EVERY_MS = 5_000;

export default defineFacet((host) => {
	serveCoachProject(host);
	serveCockpit(host);
	contribute(host, cockpitPlugin.id("webapp-frame"), (self) => {
		self.contribute(Http, { csp: { "frame-src": [COACH_API] } });
	});
});

function serveCockpit(host: FacetHost<PiRoamPrincipal>): void {
	host.serve(
		Cockpit,
		(_params, principal, _admitted, self) => {
			// Admitted by `admitOwner`: the caller is a person, an owner.
			const { person } = principal as Extract<PiRoamPrincipal, { kind: "person" }>;
			const project = self.get(CoachProject, {});
			const online = self.writable<boolean>(false);
			const stats = self.writable<Static<typeof Stats>>({ today: [], season: [] });
			const logs = self.writable<Static<typeof Logs>>({ coach: [], obs: [] });
			poll(LOGS_EVERY_MS, async (signal) => {
				const read = await readLogs(signal).catch(() => undefined);
				if (signal.aborted) return;
				if (online.value !== (read !== undefined)) online.set(read !== undefined);
				if (read !== undefined) setChanged(logs, read);
			});
			// A failed read (the database is down) keeps the last known stats.
			poll(STATS_EVERY_MS, async (signal) => {
				const read = await readStats(signal).catch(() => undefined);
				if (!signal.aborted && read !== undefined) setChanged(stats, read);
			});
			return {
				online: self.derive([online], ([value]) => value),
				stats: self.derive([stats], ([value]) => value),
				logs: self.derive([logs], ([value]) => value),
				openProject: async (_args, ctx) => ({ project: await project.open({ person }, ctx) }),
			};

			/** Runs `read`, which never throws, now and `every` ms after each run ended, until this object goes. */
			function poll(every: number, read: (signal: AbortSignal) => Promise<void>): void {
				self.open(
					async () => {
						const stop = new AbortController();
						void (async () => {
							while (!stop.signal.aborted) {
								await read(stop.signal);
								await new Promise((resolve) => setTimeout(resolve, every));
							}
						})();
						return stop;
					},
					(stop) => stop.abort(),
				);
			}
		},
		{ admit: admitOwner },
	);
}

/** Sets `cell` only to a new value, so an unchanged answer renders nothing. */
function setChanged<T>(cell: { readonly value: T; set(value: T): void }, next: T): void {
	if (JSON.stringify(cell.value) !== JSON.stringify(next)) cell.set(next);
}
