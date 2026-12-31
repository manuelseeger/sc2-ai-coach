// The stats table's rows.
import assert from "node:assert/strict";
import { it } from "node:test";
import { statsRows } from "../stats.ts";

it("lists every matchup of either period with its sums", () => {
	const { rows, total } = statsRows({
		today: [{ matchup: "ZergvProtoss", wins: 1, losses: 2 }],
		season: [
			{ matchup: "ZergvProtoss", wins: 9, losses: 3 },
			{ matchup: "ZergvTerran", wins: 4, losses: 5 },
		],
	});
	assert.deepEqual(
		rows.map((row) => [row.name, row.today.wins, row.season.wins]),
		[
			["ZvP", 1, 9],
			["ZvT", 0, 4],
		],
	);
	assert.deepEqual(total, { today: { wins: 1, losses: 2 }, season: { wins: 13, losses: 8 } });
});
