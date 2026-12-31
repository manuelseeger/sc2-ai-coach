// The texts people read.
import { cockpitPlugin } from "./plugin.ts";

export const messages = cockpitPlugin.messages({
	en: {
		app: "SC2 Cockpit",
		db: "Replay DB",
		stats: "Stats",
		coachLog: "Coach log",
		obsLog: "OBS client",
		agent: "Agent",
		today: "Today",
		season: "Season",
		total: "Total",
		noGames: "No games yet",
		emptyLog: "Nothing logged yet",
		loading: "Loading…",
		unavailable: "Only the owner of this Pi can use the cockpit.",
		offline: "The coach's API isn't running. Start it with: uv run cockpit.py",
		newSession: "New session",
	},
});
