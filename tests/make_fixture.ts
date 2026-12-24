// Makes tests/fixtures/state.json from the server's own code (supabase/functions/_shared/ha.ts stateFor), with example
// figures, so the integration's tests read exactly what SunBack's ha function sends. Run from C:\SunBack-Claude:
//   deno run --allow-read --allow-write homeassistant/tests/make_fixture.ts
import { stateFor } from "../../supabase/functions/_shared/ha.ts";
import type { Doc } from "../../supabase/functions/_shared/payback.ts";

const doc = { rates: [{ from: "", day: 0.2914, cheap: 0.07, exp: 0.15 }], settings: { cost: 7000, exportFrom: "2026-01" }, months: [] } as unknown as Doc;
const energy = ["2026-09", "2026-10", "2026-11", "2026-12"].map((month, i) => ({ month, gen: String([420.4, 260.2, 118, 61.3][i]), exp: String([150, 70, 22.4, 8][i]), imp: String([120, 210, 330, 260][i]), load: String([390, 400, 420, 300][i]), batt_grid: String([40, 90, 140, 110][i]) }));
const days = Array.from({ length: 22 }, (_, d) => ({ day: `2026-12-${String(d + 1).padStart(2, "0")}`, gen: (2 + (d % 5) * 1.3).toFixed(1), exp: "0.4", imp: "9.2", load: "13.1", grid_cheap: "4.5", grid_other: "0" }));
const now = Date.parse("2026-12-23T12:00:00Z");
const link = { brand: "foxess", status: "ok", live_at: new Date(now - 60_000).toISOString(),
  live: { at: new Date(now - 60_000).toISOString(), today_at: new Date(now - 900_000).toISOString(), power_only: true, pv: 2840, load: 1310, soc: 64, batt: 1120, battDir: "in", grid: 410, gridDir: "exp", quiet: false, strings: [{ n: 1, w: 1700 }, { n: 2, w: 1140 }], battery: { kwh: 9.6, temp: 17.4 },
    today: { gen: 6.2, exp: 0.8, imp: 5.1, load: 9.4, grid_cheap: 4.0, grid_other: 0 } } };
const out = { ...stateFor(doc, energy, days, link, "2026-12-23", now, null), member: "0a8ca5e3", control: false, poll_seconds: 65 };
Deno.writeTextFileSync(new URL("./fixtures/state.json", import.meta.url), JSON.stringify(out, null, 2) + "\n");
console.log("saved to date", out.money.saved_to_date, "saved today", out.money.saved_today);
