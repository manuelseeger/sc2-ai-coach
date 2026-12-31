// The stats table's rows from what the coach's API answers.
import type { Static } from "@earendil-works/pi-roam/v1";
import type { Stats } from "./contract.ts";

export type Score = { readonly wins: number; readonly losses: number };
export type StatsRow = { readonly name: string; readonly today: Score; readonly season: Score };

const NONE: Score = { wins: 0, losses: 0 };

/** A row per matchup played in either period, named as players do (`ZergvProtoss`: `ZvP`), and their sums. */
export function statsRows(stats: Static<typeof Stats>): {
	readonly rows: readonly StatsRow[];
	readonly total: Omit<StatsRow, "name">;
} {
	const matchups = [...new Set([...stats.today, ...stats.season].map((row) => row.matchup))].sort();
	const rows = matchups.map((matchup) => ({
		name: matchup
			.split("v")
			.map((race) => race.charAt(0))
			.join("v"),
		today: stats.today.find((row) => row.matchup === matchup) ?? NONE,
		season: stats.season.find((row) => row.matchup === matchup) ?? NONE,
	}));
	return { rows, total: { today: sum(stats.today), season: sum(stats.season) } };
}

function sum(scores: readonly Score[]): Score {
	return scores.reduce((all, score) => ({ wins: all.wins + score.wins, losses: all.losses + score.losses }), NONE);
}
