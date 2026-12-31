// The coding agent in the coach's repository: Roam's own start composer, then its session frame (chat, terminals,
// files, changes). The agent can change this plugin, which lives in the same repository.
import { Button } from "@earendil-works/elanor-react";
import type { WorkspaceId } from "@earendil-works/pi-roam/v1";
import { ErrorLine, type Held, useAction, useMessages, usePageSlot } from "@earendil-works/pi-roam/v1/web";
import { SessionFrame, StartComposer } from "@earendil-works/pi-roam/v1/web/coding";
import { useEffect, useState } from "react";
import styles from "./cockpit.module.css";
import type { Cockpit } from "./contract.ts";
import { AgentSession } from "./layout.ts";
import { messages } from "./messages.ts";

export function AgentPane({ held }: { readonly held: Held<typeof Cockpit, readonly ["online"]> }) {
	const project = useProject(held);
	const [session, setSession] = usePageSlot(AgentSession);
	const { t } = useMessages(messages);
	if (project.workspace === undefined) return <ErrorLine text={project.error} />;
	if (session === null) {
		return (
			<div className={styles.start}>
				<StartComposer onStarted={setSession} place={project.workspace} />
			</div>
		);
	}
	return (
		<div className={styles.agent}>
			<div className={styles.agentBar}>
				<Button hierarchy="tertiary" onClick={() => setSession(null)}>
					{t("newSession")}
				</Button>
			</div>
			<div className={styles.agentFrame}>
				<SessionFrame session={session} />
			</div>
		</div>
	);
}

/** The agent's project; asked for again once the coach's API, which knows its folder, comes up. */
function useProject(held: Held<typeof Cockpit, readonly ["online"]>) {
	const [workspace, setWorkspace] = useState<WorkspaceId>();
	const action = useAction(held);
	const { online } = held.data;
	// biome-ignore lint/correctness/useExhaustiveDependencies: asks at the start and when the API comes up
	useEffect(() => {
		if (workspace !== undefined) return;
		void action.run(async (ctx) => {
			setWorkspace((await held.plain.openProject({}, ctx)).project);
		});
	}, [online]);
	return { workspace, error: action.error };
}
