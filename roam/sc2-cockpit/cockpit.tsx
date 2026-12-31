// The cockpit app: its panes in Roam's pane grid, which the person drags, splits and resizes.
import { Container, Text } from "@earendil-works/elanor-react";
import {
	CodeIcon,
	DescriptionIcon,
	ErrorLine,
	MonitoringIcon,
	SmartToyIcon,
	TerminalIcon,
	useHeld,
	useMessages,
	usePageSlot,
} from "@earendil-works/pi-roam/v1/web";
import { applyPaneEdit, type Pane, type PaneId, PaneLayout } from "@earendil-works/pi-roam/v1/web/layout";
import { useState } from "react";
import { AgentPane } from "./agent-pane.tsx";
import styles from "./cockpit.module.css";
import { COACH_API, Cockpit } from "./contract.ts";
import { AGENT, COACH_LOG, DB, OBS_LOG, Panes, STATS } from "./layout.ts";
import { LogPane } from "./log-pane.tsx";
import { messages } from "./messages.ts";
import { StatsPane } from "./stats-pane.tsx";

const READ = ["online", "stats", "logs"] as const;

export function CockpitView() {
	const hold = useHeld(Cockpit, {}, READ);
	const [tree, setTree] = usePageSlot(Panes);
	const [focused, setFocused] = useState<PaneId>(DB);
	const { t } = useMessages(messages);
	// Framed from the first answer on: the webapp keeps its page through a restart of the API.
	const [framed, setFramed] = useState(false);
	const online = hold.kind === "ready" && hold.held.data.online;
	if (online && !framed) setFramed(true);

	if (hold.kind === "loading") return <Note text={t("loading")} />;
	if (hold.kind === "unavailable") return <Note text={t("unavailable")} />;
	if (hold.kind === "failed") {
		return (
			<Container>
				<ErrorLine text={hold.error} />
			</Container>
		);
	}

	const { stats, logs } = hold.held.data;
	const panes: Pane[] = [
		{
			pane: DB,
			title: t("db"),
			icon: DescriptionIcon,
			closable: false,
			keepMounted: true, // the webapp keeps its page and filters behind another tab
			content: framed ? (
				<iframe className={styles.frame} src={COACH_API} title={t("db")} />
			) : (
				<Note text={t("loading")} />
			),
		},
		{
			pane: STATS,
			title: t("stats"),
			icon: MonitoringIcon,
			closable: false,
			content: <StatsPane stats={stats} />,
		},
		{
			pane: COACH_LOG,
			title: t("coachLog"),
			icon: TerminalIcon,
			closable: false,
			content: <LogPane lines={logs.coach} />,
		},
		{
			pane: OBS_LOG,
			title: t("obsLog"),
			icon: CodeIcon,
			closable: false,
			content: <LogPane lines={logs.obs} />,
		},
		{
			pane: AGENT,
			title: t("agent"),
			icon: SmartToyIcon,
			closable: false,
			keepMounted: true,
			content: <AgentPane held={hold.held} />,
		},
	];
	return (
		<div className={styles.app} data-cockpit={online ? "online" : "offline"}>
			{!online && <p className={styles.offline}>{t("offline")}</p>}
			<PaneLayout
				panes={panes}
				tree={tree}
				onChange={(edit) => setTree((now) => applyPaneEdit(now, edit))}
				focused={focused}
				onFocus={setFocused}
				onClose={() => {}}
			/>
		</div>
	);
}

function Note({ text }: { readonly text: string }) {
	return (
		<Container>
			<Text>{text}</Text>
		</Container>
	);
}
