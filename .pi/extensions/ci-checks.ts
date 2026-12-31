/**
 * Runs the checks of .github/workflows before the agent stops, if it changed anything they cover, and sends it back to
 * work when one fails. Keep CHECKS in step with the workflows.
 */
import { execFile } from "node:child_process";
import { copyFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { promisify } from "node:util";
import type { ExtensionAPI, ExtensionContext } from "@earendil-works/pi-coding-agent";
import { matchesKey } from "@earendil-works/pi-tui";

const CHECKS = [
	["uv", "lock", "--check"], // CI installs with --locked
	["uv", "run", "ruff", "check", "."],
	["uv", "run", "--env-file", ".pi/ci.env", "pytest", "tests/unit", "--doctest-modules", "-q", "--tb=short"],
];
/** What the checks read; a change of docs, the webapp or the Roam plugin runs none. */
const COVERED = /(\.pyi?|\.jinja2|\.ipynb)$|^(pyproject\.toml|uv\.lock|config\.yml|\.python-version)$|^tests\//;
const MAX_ATTEMPTS = 3;
const TIMEOUT_MS = 10 * 60_000;
const OUTPUT_CHARS = 8_000;

const run = promisify(execFile);

export default function (pi: ExtensionAPI) {
	let before: string | undefined; // the files when the person's request came in
	let checked: { tree: string; failure: string | undefined } | undefined;
	let attempts = 0;

	pi.on("agent_start", async (_event, ctx) => {
		before ??= await workingTree(ctx.cwd);
	});

	pi.on("agent_settled", () => {
		before = undefined;
		attempts = 0;
	});

	pi.on("agent_before_settle", async (event, ctx) => {
		if (before === undefined || event.outcome !== "completed") return;
		const tree = await workingTree(ctx.cwd);
		if (!(await changedFiles(ctx.cwd, before, tree)).some((file) => COVERED.test(file))) return;

		if (checked?.tree !== tree) {
			const result = await runChecks(ctx);
			if (result === "cancelled") return;
			checked = { tree, failure: result.failure };
		} else if (attempts > 0) {
			// Sent back and changed nothing: the agent has said why, or can't fix it.
			attempts = MAX_ATTEMPTS;
		}
		if (checked.failure === undefined) return;
		if (attempts >= MAX_ATTEMPTS) {
			if (ctx.hasUI) ctx.ui.notify("CI checks still fail. The agent stopped without fixing them.", "warning");
			return;
		}
		attempts++;
		return {
			entries: [
				...event.entries,
				{
					type: "custom_message" as const,
					customType: "ci-checks",
					content:
						`A check that CI runs fails on the current files. Fix the cause; don't weaken the check or the test. ` +
						`If your changes didn't cause it, or it can't be fixed here, change nothing and say so.\n\n${checked.failure}`,
					display: true,
				},
			],
			continue: true,
		};
	});

	/** The first failing check's command and the end of its output; Escape cancels. */
	async function runChecks(ctx: ExtensionContext): Promise<{ failure: string | undefined } | "cancelled"> {
		// Pi has no abort signal between the agent's last answer and its stop, so Escape is caught here (and passed on).
		const cancel = new AbortController();
		const unsubscribe =
			ctx.mode === "tui"
				? ctx.ui.onTerminalInput((data) => {
						if (matchesKey(data, "escape")) cancel.abort();
						return undefined;
					})
				: undefined;
		try {
			for (const [command, ...args] of CHECKS) {
				const line = [command, ...args].join(" ");
				if (ctx.hasUI) ctx.ui.setStatus("ci-checks", `CI (Esc cancels): ${line}`);
				const result = await pi.exec(command!, args, { cwd: ctx.cwd, signal: cancel.signal, timeout: TIMEOUT_MS });
				if (cancel.signal.aborted) return "cancelled";
				if (result.code === 0) continue;
				const output = `${result.stdout}\n${result.stderr}`.trim().slice(-OUTPUT_CHARS);
				return { failure: `$ ${line}\n(${result.killed ? "timed out" : `exit code ${result.code}`})\n${output}` };
			}
			return { failure: undefined };
		} finally {
			unsubscribe?.();
			if (ctx.hasUI) ctx.ui.setStatus("ci-checks", undefined);
		}
	}
}

/** The files as they are now, untracked ones too, as a git tree id. Uses an index of its own: nothing gets staged. */
async function workingTree(cwd: string): Promise<string> {
	const index = join(tmpdir(), `ci-checks-${process.pid}.index`);
	const env = { ...process.env, GIT_INDEX_FILE: index };
	try {
		const { stdout } = await run("git", ["rev-parse", "--git-path", "index"], { cwd });
		await copyFile(resolve(cwd, stdout.trim()), index);
		await run("git", ["add", "--all", ":/"], { cwd, env });
		return (await run("git", ["write-tree"], { cwd, env })).stdout.trim();
	} finally {
		await rm(index, { force: true });
	}
}

async function changedFiles(cwd: string, from: string, to: string): Promise<string[]> {
	const { stdout } = await run("git", ["diff", "--name-only", from, to], { cwd });
	return stdout.split("\n").filter(Boolean);
}
