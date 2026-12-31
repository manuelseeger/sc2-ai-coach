// The coding project in the coach's repository, where the cockpit's agent works: made once, at the first ask.
import {
	type Ctx,
	type FacetHost,
	method,
	obj,
	type PersonId,
	type PiRoamPrincipal,
	str,
	type WorkspaceId,
	WorkspaceId as WorkspaceIdSchema,
} from "@earendil-works/pi-roam/v1";
import { Project } from "@earendil-works/pi-roam/v1/coding";
import { makeWorkspace, Things } from "@earendil-works/pi-roam/v1/server";
import { readProjectDir } from "./coach-api.ts";
import { cockpitPlugin } from "./plugin.ts";

/** The project made last; "" before the first. */
const Made = cockpitPlugin.document("project", {
	schema: obj({ workspace: str() }),
	version: 1,
	initial: () => ({ workspace: "" }),
	persist: true,
	checkpointWhen: () => true,
});

export const CoachProject = cockpitPlugin.local("coach-project", {
	version: 1,
	params: {},
	members: { open: method(obj({ person: str<PersonId>() }), WorkspaceIdSchema) },
});

export function serveCoachProject(host: FacetHost<PiRoamPrincipal>): void {
	host.serve(CoachProject, (_params, self) => {
		const made = self.document(Made);
		// One at a time: two tabs asking at once would each make a project.
		let last: Promise<unknown> = Promise.resolve();
		return {
			open: ({ person }, ctx) => {
				const run = last.then(() => open(person, ctx));
				last = run.catch(() => undefined);
				return run;
			},
		};

		async function open(person: PersonId, ctx: Ctx<PiRoamPrincipal>): Promise<WorkspaceId> {
			const things = await ctx.get(Things, {});
			const known = made.value.workspace as WorkspaceId;
			if (known !== "") {
				// A removed workspace is left out of the answer.
				const [state] = await things.archivedOf({ workspaces: [known] }, ctx);
				if (state?.archived === false) return known;
			}
			const folder = await readProjectDir(ctx.abortSignal);
			const { workspace } = await makeWorkspace(
				things,
				Project,
				{
					workspace: await things.pi({}, ctx),
					name: "SC2 AI coach",
					input: { folder },
					by: { kind: "person", person },
				},
				ctx,
			);
			await self.tx(async (tx) => {
				(await tx.draft(made)).workspace = workspace;
				return null;
			}, ctx);
			return workspace;
		}
	});
}
