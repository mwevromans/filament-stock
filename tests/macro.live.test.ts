// tests/macro.live.test.ts
// Renders the macro on a live HA through /api/template (only with HA_LIVE=1, HA_URL and HA_TOKEN). Nothing is written.
import { readFileSync } from "node:fs";
import { describe, it, expect } from "vitest";

type Spool = {
  id: string; fid: string; type: string; hex: string; color: string;
  status: "sealed" | "open" | "ordered"; uuid: string | null; g: number; since: string;
};
type Slot = { uuid: string; fid: string; type: string; hex: string; color: string; g: number | null };
type Out = { spools: Spool[]; unexpected: { uuid: string; type: string; color: string; hex: string }[]; started: boolean; written_off: string[] };

const TODAY = "2026-12-13";

async function step(a: {
  spools?: Spool[]; slots?: Slot[]; action: Record<string, unknown>;
  today?: string; seed?: string; started?: boolean; written_off?: string[];
}): Promise<Out> {
  const args = {
    spools: a.spools ?? [], slots: a.slots ?? [], action: a.action,
    today: a.today ?? TODAY, seed: a.seed ?? "s", started: a.started ?? true,
    written_off: a.written_off ?? [],
  };
  const template =
    readFileSync(new URL("../custom_templates/filament_stock.jinja", import.meta.url), "utf8") +
    "{% set raw %}" + JSON.stringify(args) + "{% endset %}{% set a = raw | from_json %}" +
    "{{ filament_step(a.spools, a.slots, a.action, a.today, a.seed, a.started, a.written_off) }}";
  const url = (process.env.HA_URL ?? "").replace(/\/$/, "");
  const res = await fetch(`${url}/api/template`, {
    method: "POST",
    headers: { Authorization: `Bearer ${process.env.HA_TOKEN}`, "Content-Type": "application/json" },
    body: JSON.stringify({ template }),
  });
  const text = await res.text();
  if (!res.ok) throw new Error(`HA ${res.status}: ${text}`);
  return JSON.parse(text);
}

function spool(p: Partial<Spool> & { id: string }): Spool {
  return {
    fid: "GFA00", type: "PLA Basic", hex: "#000000", color: "Black",
    status: "open", uuid: null, g: 1000, since: "2026-12-01", ...p,
  };
}

function slot(p: Partial<Slot> & { uuid: string }): Slot {
  return { fid: "GFA00", type: "PLA Basic", hex: "#000000FF", color: "Black", g: 900, ...p };
}

describe.skipIf(!process.env.HA_LIVE)("filament_step (live HA)", () => {
  it("add adds count sealed spools", async () => {
    const out = await step({
      action: { action: "add", fid: "GFA01", type: "PLA Matte", hex: "#B15533", color: "Terracotta", count: 2 },
    });
    expect(out.spools).toHaveLength(2);
    for (const s of out.spools) {
      expect(s).toMatchObject({
        fid: "GFA01", type: "PLA Matte", hex: "#B15533", color: "Terracotta",
        status: "sealed", g: 1000, uuid: null, since: TODAY,
      });
    }
    expect(out.spools[0].id).not.toBe(out.spools[1].id);
  });

  it("test_ids_unique_same_seed", async () => {
    const action = { action: "add", fid: "GFA00", type: "PLA Basic", hex: "#000000", color: "Black", count: 1 };
    const een = await step({ action, seed: "same" });
    const twee = await step({ spools: een.spools, action, seed: "same" });
    expect(twee.spools).toHaveLength(2);
    expect(twee.spools[0].id).not.toBe(twee.spools[1].id);
  });

  it("sync before start does nothing", async () => {
    const out = await step({
      started: false, action: { action: "sync" }, slots: [slot({ uuid: "NIEUW1" })],
    });
    expect(out.spools).toEqual([]);
    expect(out.unexpected).toEqual([]);
    expect(out.started).toBe(false);

    const after = await step({ started: false, action: { action: "start" } });
    expect(after.started).toBe(true);
  });

  it("sync opens oldest sealed of same colour", async () => {
    const spools = [
      spool({ id: "a", status: "sealed", since: "2026-12-05" }),
      spool({ id: "b", status: "sealed", since: "2026-12-01" }),
    ];
    const out = await step({ spools, action: { action: "sync" }, slots: [slot({ uuid: "NIEUW1", g: 990 })] });
    expect(out.unexpected).toEqual([]);
    expect(out.spools).toHaveLength(2);
    expect(out.spools.find((s) => s.id === "b")).toMatchObject({ status: "open", uuid: "NIEUW1", g: 990, since: TODAY });
    expect(out.spools.find((s) => s.id === "a")).toMatchObject({ status: "sealed", uuid: null, g: 1000 });
  });

  it("sync unknown colour adds open and reports unexpected", async () => {
    const spools = [spool({ id: "a", status: "sealed" })];
    const out = await step({
      spools, action: { action: "sync" },
      slots: [slot({ uuid: "NIEUW2", fid: "GFG02", type: "PETG HF", hex: "#FFFFFFFF", color: "White", g: 800 })],
    });
    expect(out.spools).toHaveLength(2);
    expect(out.spools[1]).toMatchObject({
      fid: "GFG02", type: "PETG HF", hex: "#FFFFFF", color: "White", status: "open", uuid: "NIEUW2", g: 800, since: TODAY,
    });
    expect(out.unexpected).toEqual([{ uuid: "NIEUW2", type: "PETG HF", color: "White", hex: "#FFFFFF" }]);
  });

  it("sync updates weight of known uuid", async () => {
    const spools = [spool({ id: "a", uuid: "U1", g: 500 })];
    const out = await step({ spools, action: { action: "sync" }, slots: [slot({ uuid: "U1", g: 480 })] });
    expect(out.spools).toHaveLength(1);
    expect(out.spools[0]).toMatchObject({ id: "a", uuid: "U1", g: 480, status: "open", since: "2026-12-01" });
    expect(out.unexpected).toEqual([]);
  });

  it("sync never raises the weight of a known spool", async () => {
    const spools = [spool({ id: "a", uuid: "U1", g: 250 })];
    const out = await step({ spools, action: { action: "sync" }, slots: [slot({ uuid: "U1", g: 1000 })] });
    expect(out.spools[0].g).toBe(250);
  });

  it("weight sets the weight of one spool", async () => {
    const spools = [spool({ id: "a", uuid: "U1", g: 1000 }), spool({ id: "b", uuid: "U2", g: 700 })];
    const out = await step({ spools, action: { action: "weight", id: "a", g: "250" } });
    expect(out.spools.map((s) => s.g)).toEqual([250, 700]);
  });

  it("weight on a sealed spool opens it", async () => {
    const spools = [spool({ id: "a", status: "sealed", g: 1000 })];
    const out = await step({ spools, action: { action: "weight", id: "a", g: 300 } });
    expect(out.spools[0]).toMatchObject({ status: "open", g: 300, uuid: null });
  });

  it("weight at 10 g or less writes the spool off", async () => {
    const spools = [spool({ id: "a", uuid: "U1", g: 300 })];
    const out = await step({ spools, action: { action: "weight", id: "a", g: 5 } });
    expect(out.spools).toEqual([]);
    expect(out.written_off).toEqual(["U1"]);
  });

  it("test_no_remain_keeps_weight", async () => {
    const spools = [spool({ id: "a", uuid: "U1", g: 500 })];
    const out = await step({ spools, action: { action: "sync" }, slots: [slot({ uuid: "U1", g: null })] });
    expect(out.spools).toHaveLength(1);
    expect(out.spools[0].g).toBe(500);
  });

  it("sync writes off at 10 g", async () => {
    const spools = [spool({ id: "a", uuid: "U1", g: 500 }), spool({ id: "b", uuid: "U2", g: 500 })];
    const out = await step({
      spools, action: { action: "sync" },
      slots: [slot({ uuid: "U1", g: 11 }), slot({ uuid: "U2", g: 10 })],
    });
    expect(out.spools.map((s) => s.id)).toEqual(["a"]);
    expect(out.spools[0].g).toBe(11);
  });

  it("written-off spool still in AMS is not re-detected", async () => {
    let spools = [
      spool({ id: "a", uuid: "U1", g: 500 }),
      spool({ id: "d1", status: "sealed", since: "2026-12-01" }),
      spool({ id: "d2", status: "sealed", since: "2026-12-02" }),
    ];
    let written_off: string[] = [];
    const slots = [slot({ uuid: "U1", g: 8 })];
    for (let i = 0; i < 3; i++) {
      const out = await step({ spools, written_off, slots, action: { action: "sync" } });
      expect(out.unexpected).toEqual([]);
      expect(out.spools.map((s) => s.id)).toEqual(["d1", "d2"]);
      expect(out.spools.every((s) => s.status === "sealed" && s.uuid === null)).toBe(true);
      expect(out.written_off).toEqual(["U1"]);
      spools = out.spools;
      written_off = out.written_off;
    }
  });

  it("finished on a spool still in AMS does not open a sealed one", async () => {
    const spools = [spool({ id: "a", uuid: "U1", g: 500 }), spool({ id: "d1", status: "sealed" })];
    const op = await step({ spools, action: { action: "finished", id: "a" } });
    expect(op.spools.map((s) => s.id)).toEqual(["d1"]);
    expect(op.written_off).toEqual(["U1"]);
    const sync = await step({
      spools: op.spools, written_off: op.written_off, slots: [slot({ uuid: "U1", g: 480 })], action: { action: "sync" },
    });
    expect(sync.unexpected).toEqual([]);
    expect(sync.spools).toEqual(op.spools);
    expect(sync.written_off).toEqual(["U1"]);
  });

  it("test_readd_after_op", async () => {
    const spools = [spool({ id: "a", uuid: "U1", g: 500 }), spool({ id: "b", uuid: "U2", g: 700 })];
    const op = await step({ spools, action: { action: "finished", id: "a" } });
    expect(op.spools.map((s) => s.id)).toEqual(["b"]);
    // Eén sync met alleen U2 in de slots: U1 gaat van de written_off-lijst.
    const weg = await step({
      spools: op.spools, written_off: op.written_off, action: { action: "sync" }, slots: [slot({ uuid: "U2", g: 690 })],
    });
    expect(weg.written_off).toEqual([]);
    const back = await step({
      spools: weg.spools, written_off: weg.written_off, action: { action: "sync" },
      slots: [slot({ uuid: "U2", g: 690 }), slot({ uuid: "U1", g: 480 })],
    });
    expect(back.spools).toHaveLength(2);
    expect(back.spools[1]).toMatchObject({ status: "open", uuid: "U1", g: 480 });
    expect(back.unexpected).toHaveLength(1);
    expect(back.unexpected[0].uuid).toBe("U1");
  });

  it("printer offline (no slots) keeps written_off", async () => {
    const sealedOnes = [spool({ id: "d1", status: "sealed", since: "2026-12-01" }), spool({ id: "d2", status: "sealed", since: "2026-12-02" })];
    const slots = [slot({ uuid: "U1", g: 8 })];
    const off = await step({ spools: [spool({ id: "a", uuid: "U1", g: 500 }), ...sealedOnes], slots, action: { action: "sync" } });
    expect(off.spools).toEqual(sealedOnes);
    expect(off.written_off).toEqual(["U1"]);
    const out = await step({ spools: off.spools, written_off: off.written_off, slots: [], action: { action: "sync" } });
    expect(out.written_off).toEqual(["U1"]);
    const back = await step({ spools: out.spools, written_off: out.written_off, slots, action: { action: "sync" } });
    expect(back.unexpected).toEqual([]);
    expect(back.spools).toEqual(sealedOnes);
    expect(back.written_off).toEqual(["U1"]);
  });

  it("written_off keeps the last 50", async () => {
    const oud = Array.from({ length: 50 }, (_, i) => `X${i}`);
    const out = await step({ spools: [spool({ id: "a", uuid: "U1" })], written_off: oud, action: { action: "finished", id: "a" } });
    expect(out.written_off).toHaveLength(50);
    expect(out.written_off[0]).toBe("X1");
    expect(out.written_off[49]).toBe("U1");
  });

  it("add with status ordered adds ordered spools", async () => {
    const out = await step({
      action: { action: "add", fid: "GFA01", type: "PLA Matte", hex: "#B15533", color: "Terracotta", count: 2, status: "ordered" },
    });
    expect(out.spools.map((s) => s.status)).toEqual(["ordered", "ordered"]);
  });

  it("add with an unknown status falls back to sealed", async () => {
    const out = await step({
      action: { action: "add", fid: "GFA01", type: "PLA Matte", hex: "#B15533", color: "Terracotta", count: 1, status: "open" },
    });
    expect(out.spools[0].status).toBe("sealed");
  });

  it("sync never opens an ordered spool", async () => {
    const spools = [spool({ id: "a", status: "ordered", since: "2026-12-01" })];
    const out = await step({ spools, action: { action: "sync" }, slots: [slot({ uuid: "NIEUW1", g: 990 })] });
    expect(out.spools.find((s) => s.id === "a")).toMatchObject({ status: "ordered", uuid: null });
    expect(out.unexpected).toHaveLength(1);
  });

  it("arrived with id turns one ordered spool into sealed, dated today", async () => {
    const spools = [
      spool({ id: "a", status: "ordered", g: 1000, since: "2026-12-01" }),
      spool({ id: "b", status: "ordered", g: 1000, since: "2026-12-01" }),
    ];
    const out = await step({ spools, action: { action: "arrived", id: "a" } });
    expect(out.spools.find((s) => s.id === "a")).toMatchObject({ status: "sealed", since: TODAY });
    expect(out.spools.find((s) => s.id === "b")).toMatchObject({ status: "ordered", since: "2026-12-01" });
  });

  it("arrived without id turns all ordered spools into sealed, leaves open ones", async () => {
    const spools = [
      spool({ id: "a", status: "ordered", g: 1000 }),
      spool({ id: "b", status: "ordered", g: 1000 }),
      spool({ id: "c", status: "open", uuid: "U1", g: 400 }),
    ];
    const out = await step({ spools, action: { action: "arrived" } });
    expect(out.spools.map((s) => s.status)).toEqual(["sealed", "sealed", "open"]);
    expect(out.spools[2].since).toBe("2026-12-01");
  });

  it("remove_sealed removes newest sealed only", async () => {
    const spools = [
      spool({ id: "old", status: "sealed", since: "2026-12-01" }),
      spool({ id: "new", status: "sealed", since: "2026-12-10" }),
      spool({ id: "middle", status: "sealed", since: "2026-12-05" }),
      spool({ id: "open", status: "open", uuid: "U1", g: 600, since: "2026-12-12" }),
      spool({ id: "other", status: "sealed", hex: "#FFFFFF", since: "2026-12-11" }),
    ];
    const out = await step({ spools, action: { action: "remove_sealed", fid: "GFA00", hex: "#000000ff" } });
    expect(out.spools.map((s) => s.id)).toEqual(["old", "middle", "open", "other"]);
  });

  it("start adopts the AMS spools silently and skips known ones", async () => {
    const spools = [spool({ id: "a", uuid: "KNOWN", g: 300 })];
    const out = await step({
      spools, started: false, action: { action: "start" },
      slots: [slot({ uuid: "KNOWN", fid: "GFA00", g: 900 }), slot({ uuid: "IN_AMS", fid: "GFA01", hex: "#b15533ff", g: 321 }), slot({ uuid: "NO_WEIGHT", fid: "GFA01", g: null })],
    });
    expect(out.started).toBe(true);
    expect(out.spools).toHaveLength(3);
    expect(out.spools[0]).toMatchObject({ id: "a", g: 300 });
    expect(out.spools[1]).toMatchObject({ fid: "GFA01", hex: "#B15533", status: "open", uuid: "IN_AMS", g: 321, since: TODAY });
    expect(out.spools[2]).toMatchObject({ uuid: "NO_WEIGHT", g: 1000 });
    expect(new Set(out.spools.map((s) => s.id)).size).toBe(3);
    expect(out.unexpected).toEqual([]);
  });

  it("hex normalised", async () => {
    const out = await step({
      action: { action: "add", fid: "GFA01", type: "PLA Matte", hex: "#b15533ff", color: "Terracotta", count: 1 },
    });
    expect(out.spools[0].hex).toBe("#B15533");
  });
});
