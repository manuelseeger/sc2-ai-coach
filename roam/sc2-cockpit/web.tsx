// The cockpit on the page: the app and its tile on Home.
import { defineFacet, Translations } from "@earendil-works/pi-roam/v1";
import { appView, homePath, MonitoringIcon, useMessages } from "@earendil-works/pi-roam/v1/web";
import { type HomeTileProps, homePart, type PixelGlyph } from "@earendil-works/pi-roam/v1/web/home";
import { useLayoutEffect } from "react";
import { CockpitView } from "./cockpit.tsx";
import { CockpitApp } from "./contract.ts";
import { messages } from "./messages.ts";
import { cockpitPlugin } from "./plugin.ts";

export default defineFacet((_host, self) => {
	appView(self, {
		id: CockpitApp,
		title: messages.message("app"),
		icon: MonitoringIcon,
		component: CockpitView,
	});
	homePart(self, { slot: "tile", part: cockpitPlugin.id("tile"), component: CockpitTile });
	self.contribute(Translations, messages.translations);
});

/** Rising bars on the brand's pixel grid. */
const BARS: PixelGlyph = {
	columns: 5,
	cells: [
		[4, 0, "blue"],
		[3, 0, "blue"],
		[4, 2, "yellow"],
		[3, 2, "yellow"],
		[2, 2, "yellow"],
		[4, 4, "coral"],
		[3, 4, "coral"],
		[2, 4, "coral"],
		[1, 4, "coral"],
		[0, 4, "coral"],
	],
};

function CockpitTile({ onTile }: HomeTileProps) {
	const { t } = useMessages(messages);
	const title = t("app");
	useLayoutEffect(() => {
		onTile({ title, glyph: BARS, path: homePath([], CockpitApp) });
	}, [onTile, title]);
	return null;
}
