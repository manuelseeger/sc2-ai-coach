// A log's last lines, following its end until the reader scrolls up.
import { useMessages } from "@earendil-works/pi-roam/v1/web";
import { useLayoutEffect, useRef } from "react";
import styles from "./cockpit.module.css";
import { messages } from "./messages.ts";

/** How close to the end still counts as reading the end. */
const NEAR_END_PX = 24;

export function LogPane({ lines }: { readonly lines: readonly string[] }) {
	const { t } = useMessages(messages);
	const box = useRef<HTMLPreElement>(null);
	const following = useRef(true);
	const text = lines.join("\n");
	// biome-ignore lint/correctness/useExhaustiveDependencies: scrolls when the text changed
	useLayoutEffect(() => {
		const element = box.current;
		if (element !== null && following.current) element.scrollTop = element.scrollHeight;
	}, [text]);
	if (lines.length === 0) return <p className={styles.empty}>{t("emptyLog")}</p>;
	return (
		<pre
			className={styles.log}
			data-selectable=""
			onScroll={({ currentTarget: at }) => {
				following.current = at.scrollHeight - at.scrollTop - at.clientHeight < NEAR_END_PX;
			}}
			ref={box}
		>
			{text}
		</pre>
	);
}
