import { describe, it, expect } from "vitest";
// @ts-expect-error plain JS module
import { group, colorName, amsPlaces, amsLabel, counts, weight, byWeight, normHex, split, stockEntity, refillSpool, allRefill, TEXTS } from "../custom_components/ams_filament_stock/www/ams-filament-stock-card.js";

const cat = [{ fid: "GFA00", type: "PLA", hex: "#000000", cols: ["#000000"], name: "Black", code: "10101" }];
const sp = (o: any) => ({ id: "x", fid: "GFA00", type: "PLA", hex: "#000000", color: "Black", status: "sealed", uuid: "", g: 1000, since: "", ...o });

describe("filament card", () => {
  it("split keeps ordered spools apart from the stock", () => {
    const { stock, ordered } = split([sp({ id: "a" }), sp({ id: "b", status: "ordered" }), sp({ id: "c", status: "open", g: 300 })]);
    expect(stock.map((s: any) => s.id)).toEqual(["a", "c"]);
    expect(ordered.map((s: any) => s.id)).toEqual(["b"]);
  });
  it("group counts ordered spools as ordered, not open, and not in the weight", () => {
    const g = group([sp({ status: "ordered" }), sp({ status: "ordered" })], cat, new Set());
    expect(g[0].colors[0]).toMatchObject({ ordered: 2, open: 0, sealed: 0, totalG: 0 });
  });
  it("group counts sealed and open per colour", () => {
    const g = group([sp({}), sp({}), sp({ status: "open", g: 640 })], cat, new Set());
    expect(g[0].colors[0]).toMatchObject({ sealed: 2, open: 1, openG: 640, totalG: 2640, name: "Black" });
  });
  it("types sorted by spool count", () => {
    const g = group([sp({ fid: "GFG00", type: "PETG", hex: "#111111" }), sp({}), sp({})], cat, new Set());
    expect(g.map((x: any) => x.type)).toEqual(["PLA", "PETG"]);
  });
  it("colorName falls back", () => {
    expect(colorName(cat, "GFA00", "#000000", "x")).toBe("Black");
    expect(colorName(cat, "GFZ99", "#123456", "Fallback")).toBe("Fallback");
  });
  it("inAms and byWeight", () => {
    const g = group([sp({ uuid: "U1" }), sp({ hex: "#111111", g: 100, status: "open" })], cat, new Map([["U1", { ams: "3P", slot: 1 }]]));
    const black = g[0].colors.find((k: any) => k.hex === "#000000");
    expect(black.inAms).toBe(true);
    expect(black.ams).toEqual([{ ams: "3P", slot: 1 }]);
    expect(byWeight(g)[0].hex).toBe("#000000");
  });
  it("counts omits zero parts", () => {
    expect(counts({ sealed: 0, open: 1 })).toBe("1 open");
    expect(counts({ sealed: 2, open: 1 })).toBe("2 sealed · 1 open");
  });
  it("weight formats", () => {
    expect(weight(640)).toBe("640 g");
    expect(weight(1600)).toBe("1.6 kg");
    expect(weight(1000)).toBe("1 kg");
  });
  it("amsPlaces reads the integration's ams attribute", () => {
    const m = amsPlaces({ ams: { A: { ams: "3P", slot: 6 }, B: { ams: "2 Pro", slot: 4 } } });
    expect(m.get("A")).toEqual({ ams: "3P", slot: 6 });
    expect(m.get("B")).toEqual({ ams: "2 Pro", slot: 4 });
    expect(amsPlaces(undefined).size).toBe(0);
  });
  it("amsLabel joins locations and sorts them", () => {
    expect(amsLabel([{ ams: "3P", slot: 6 }])).toBe("AMS 3P · 6");
    expect(amsLabel([{ ams: "3P", slot: 6 }, { ams: "2 Pro", slot: 4 }])).toBe("AMS 2 Pro · 4, 3P · 6");
    expect(amsLabel([])).toBe("");
  });
  it("group falls back to hex when color is empty and catalog has no match", () => {
    const g = group([sp({ fid: "GFZ99", hex: "#123456", color: undefined }), sp({ fid: "GFZ98", hex: "#654321", color: "" }), sp({})], cat, new Set());
    const names = g[0].colors.map((k: any) => k.name);
    expect(names).toContain("#123456");
    expect(names).toContain("#654321");
    expect(names).toContain("Black");
  });
  it("group uses the catalog type for the fid, also for a colour not in the catalog", () => {
    const tpu = [{ fid: "GFU02", type: "TPU 75A (2.85mm)", hex: "#FFFFFF", cols: ["#FFFFFF"], name: "White", code: "53200" }];
    const g = group(
      [sp({ fid: "GFU02", type: "TPU 75A(2.85mm)", hex: "#FFFFFF" }), sp({ fid: "GFU02", type: "TPU 75A (2.85mm)", hex: "#FFFFFF" }),
       sp({ fid: "GFU02", type: "TPU 75A(2.85mm)", hex: "#123456" })],
      tpu, new Set(),
    );
    expect(g.map((x: any) => x.type)).toEqual(["TPU 75A (2.85mm)"]);
    expect(g[0].colors).toHaveLength(2);
    expect(g[0].colors.find((k: any) => k.hex === "#FFFFFF")).toMatchObject({ type: "TPU 75A (2.85mm)", sealed: 2 });
    expect(g[0].colors.find((k: any) => k.hex === "#123456").type).toBe("TPU 75A (2.85mm)");
  });
  it("colorName prefers the catalog entry matching the stored color on duplicate fid+hex", () => {
    const dup = [
      { fid: "GFA00", type: "PLA", hex: "#000000", cols: ["#000000"], name: "Black", code: "10101" },
      { fid: "GFA00", type: "PLA", hex: "#000000", cols: ["#000000"], name: "Charcoal", code: "10102" },
    ];
    expect(colorName(dup, "GFA00", "#000000", "Charcoal")).toBe("Charcoal");
    expect(colorName(dup, "GFA00", "#000000", "Something else")).toBe("Black");
  });
  it("normHex strips alpha and uppercases", () => {
    expect(normHex("#b15533ff")).toBe("#B15533");
  });
  it("normHex returns black for anything that is not 6 (or 6+alpha) hex digits", () => {
    expect(normHex("#12345")).toBe("#000000");
    expect(normHex('#FF0000" onload="x')).toBe("#000000");
    expect(normHex("")).toBe("#000000");
    expect(normHex(undefined)).toBe("#000000");
    expect(normHex("00ae42")).toBe("#00AE42");
  });
});

describe("card texts", () => {
  it("follows the language: Dutch for nl, English otherwise", async () => {
    // @ts-expect-error plain JS module
    const { texts, TEXTS, counts, weight } = await import("../custom_components/ams_filament_stock/www/ams-filament-stock-card.js");
    expect(texts("nl")).toBe(TEXTS.nl);
    expect(texts("nl-BE")).toBe(TEXTS.nl);
    expect(texts("de")).toBe(TEXTS.en);
    expect(texts(undefined)).toBe(TEXTS.en);
    expect(counts({ sealed: 2, open: 1 }, TEXTS.nl)).toBe("2 dicht · 1 open");
    expect(weight(1600, TEXTS.nl)).toBe("1,6 kg");
    expect(weight(1600)).toBe("1.6 kg");
    expect(Object.keys(TEXTS.nl).sort()).toEqual(Object.keys(TEXTS.en).sort());
  });
});

describe("print costs in the card", () => {
  it("costLine shows the running print first, then the last print, else nothing", async () => {
    // @ts-expect-error plain JS module
    const { costLine, TEXTS } = await import("../custom_components/ams_filament_stock/www/ams-filament-stock-card.js");
    const en = TEXTS.en, nl = TEXTS.nl;
    expect(costLine({ currency: "EUR", current: 1.2, last: { total_eur: 2.65 } }, en)).toBe("Printing: €1.20 so far");
    expect(costLine({ currency: "EUR", current: null, last: { total_eur: 2.65 } }, en)).toBe("Last print €2.65");
    expect(costLine({ currency: "EUR", current: null, last: { total_eur: 2.65 } }, nl)).toBe("Laatste print € 2,65");
    expect(costLine({ currency: "EUR", current: null, last: null }, en)).toBe("");
    expect(costLine(undefined, en)).toBe("");
  });
  it("money formats other currencies with the code", async () => {
    // @ts-expect-error plain JS module
    const { money, TEXTS } = await import("../custom_components/ams_filament_stock/www/ams-filament-stock-card.js");
    expect(money(2.65, "USD", TEXTS.en)).toBe("2.65 USD");
    expect(money(2.65, "EUR", TEXTS.nl)).toBe("€ 2,65");
  });
  it("stockEntity finds the stock sensor when its ID is not sensor.filament_stock", () => {
    const ours = { state: "3", attributes: { spools: [], written_off: [] } };
    const other = { state: "5", attributes: { unit_of_measurement: "g" } };   // another integration took the name
    expect(stockEntity({ "sensor.filament_stock": other, "sensor.filament_stock_2": ours })).toBe("sensor.filament_stock_2");
    expect(stockEntity({ "sensor.filament_stock": ours, "sensor.x": ours })).toBe("sensor.filament_stock");
    expect(stockEntity({ "sensor.filament_stock": other }, "sensor.mine")).toBe("sensor.mine");   // YAML entity wins
    expect(stockEntity({})).toBe("sensor.filament_stock");                                         // nothing found: the default
  });
  it("group counts refills among sealed and ordered", () => {
    const g = group([sp({ refill: true }), sp({}), sp({ status: "ordered", refill: true })], cat, new Set());
    expect(g[0].colors[0]).toMatchObject({ sealed: 2, ordered: 1, refills: 2 });
  });
  it("counts shows refills only when switched on", () => {
    const k = { sealed: 2, open: 1, refills: 1 };
    expect(counts(k, TEXTS.nl)).toBe("2 dicht · 1 open");
    expect(counts(k, TEXTS.nl, true)).toBe("2 dicht (1 refill) · 1 open");
  });
  it("allRefill: one icon per colour is a refill only when every sealed and ordered roll is one", () => {
    expect(allRefill({ sealed: 2, ordered: 0, refills: 2 })).toBe(true);
    expect(allRefill({ sealed: 2, ordered: 1, refills: 3 })).toBe(true);
    expect(allRefill({ sealed: 2, ordered: 0, refills: 1 })).toBe(false);
    expect(allRefill({ sealed: 0, ordered: 0, refills: 0 })).toBe(false);
  });
  it("allRefill: an open roll sits on a spool, so the colour is not all refill", () => {
    expect(allRefill({ sealed: 4, ordered: 0, open: 2, refills: 4 })).toBe(false);
    expect(allRefill({ sealed: 1, ordered: 0, open: 0, refills: 1 })).toBe(true);
  });
  it("refillSpool draws a dashed spool outline", () => {
    expect(refillSpool("#C12E1F", 40)).toContain("stroke-dasharray");
  });
});
