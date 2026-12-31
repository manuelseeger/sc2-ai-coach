// The cockpit's panes and how they are arranged at first; where the person drags them is kept per device.
import { nullable, type SessionId, str } from "@earendil-works/pi-roam/v1";
import {
	groupsOf,
	type PaneGroup,
	type PaneGroupId,
	type PaneId,
	type PaneNode,
	panesOf,
	parsePaneTree,
} from "@earendil-works/pi-roam/v1/web/layout";
import { cockpitWeb } from "./web-plugin.ts";

export const DB = "db" as PaneId;
export const STATS = "stats" as PaneId;
export const COACH_LOG = "coach-log" as PaneId;
export const OBS_LOG = "obs-log" as PaneId;
export const AGENT = "agent" as PaneId;
const ALL = [DB, STATS, COACH_LOG, OBS_LOG, AGENT];

/** The replay DB over the logs, the stats over the agent. */
const FIRST: PaneNode = {
	kind: "split",
	direction: "row",
	children: [
		{
			kind: "split",
			direction: "column",
			children: [group("g1", DB), group("g2", COACH_LOG, OBS_LOG)],
			sizes: [0.7, 0.3],
		},
		{ kind: "split", direction: "column", children: [group("g3", STATS), group("g4", AGENT)], sizes: [0.3, 0.7] },
	],
	sizes: [0.6, 0.4],
};

export const Panes = cockpitWeb.pageSlot<PaneNode>("panes", {
	initial: FIRST,
	stored: { version: 1, parse: parsePanes },
});

/** The session the agent pane shows; `null`: a new one starts with the first message. */
export const AgentSession = cockpitWeb.pageSlot<SessionId | null>("agent-session", {
	initial: null,
	stored: { version: 1, schema: nullable(str<SessionId>()) },
});

/** A stored arrangement; one from before a pane was added gets it in its first group. */
export function parsePanes(value: unknown): PaneNode | undefined {
	const tree = parsePaneTree(value);
	if (tree === undefined) return undefined;
	const first = groupsOf(tree)[0];
	if (first === undefined) return undefined;
	const shown = panesOf(tree);
	const missing = ALL.filter((pane) => !shown.includes(pane));
	return missing.length === 0 ? tree : withTabs(tree, first.paneGroup, missing);
}

function withTabs(tree: PaneNode, into: PaneGroupId, tabs: readonly PaneId[]): PaneNode {
	if (tree.kind === "split") return { ...tree, children: tree.children.map((child) => withTabs(child, into, tabs)) };
	return tree.paneGroup === into ? { ...tree, tabs: [...tree.tabs, ...tabs] } : tree;
}

function group(id: string, ...tabs: PaneId[]): PaneGroup {
	return { kind: "group", paneGroup: id as PaneGroupId, tabs, active: tabs[0] ?? null, pending: null };
}
