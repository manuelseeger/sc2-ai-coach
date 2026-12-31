// Wins and losses by matchup, today and this season: `repcli.py stats --watch` as a pane.
import type { Static } from "@earendil-works/pi-roam/v1";
import { useMessages } from "@earendil-works/pi-roam/v1/web";
import styles from "./cockpit.module.css";
import type { Stats } from "./contract.ts";
import { messages } from "./messages.ts";
import { type Score, statsRows } from "./stats.ts";

export function StatsPane({ stats }: { readonly stats: Static<typeof Stats> }) {
	const { t } = useMessages(messages);
	const { rows, total } = statsRows(stats);
	if (rows.length === 0) return <p className={styles.empty}>{t("noGames")}</p>;
	return (
		<div className={styles.stats}>
			<table>
				<thead>
					<tr>
						<th />
						<th colSpan={2}>{t("today")}</th>
						<th colSpan={2}>{t("season")}</th>
					</tr>
				</thead>
				<tbody>
					{rows.map((row) => (
						<tr key={row.name}>
							<th scope="row">{row.name}</th>
							<ScoreCells score={row.today} />
							<ScoreCells score={row.season} />
						</tr>
					))}
				</tbody>
				<tfoot>
					<tr>
						<th scope="row">{t("total")}</th>
						<ScoreCells score={total.today} />
						<ScoreCells score={total.season} />
					</tr>
				</tfoot>
			</table>
		</div>
	);
}

function ScoreCells({ score }: { readonly score: Score }) {
	const games = score.wins + score.losses;
	if (games === 0) return <td colSpan={2}>–</td>;
	const rate = score.wins / games;
	return (
		<>
			<td>{`${score.wins}–${score.losses}`}</td>
			<td className={rate >= 0.5 ? styles.good : styles.bad}>{`${Math.round(rate * 100)}%`}</td>
		</>
	);
}
