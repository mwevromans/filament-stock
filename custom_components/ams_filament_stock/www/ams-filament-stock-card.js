// Filament stock card: pure logic (grouping and formatting).

export const normHex = (hex) => {
  const h = String(hex || "").trim().replace(/^#/, "").toUpperCase();
  return /^[0-9A-F]{6}([0-9A-F]{2})?$/.test(h) ? "#" + h.slice(0, 6) : "#000000";
};

// Texts per language. The card follows the language of the HA user (nl or en).
export const TEXTS = {
  en: {
    sealed: "sealed", open: "open", ordered: "ordered", spools: "spools", onWay: "on the way",
    addSpools: "Add spools", notAvailable: "Filament stock not available",
    empty: "No spools in stock. Tap + to add some.",
    compactNote: "s = sealed, o = open. Tap a colour to see the single spools.", sealedLetter: "s", openLetter: "o",
    onTheWay: "On the way", allArrived: "All arrived", arrived: "Arrived",
    arrivedAria: (n) => `One ${n} arrived`, unorderAria: (n) => `Remove one ordered ${n}`,
    inStockSince: "in stock since", openSince: "open since", sealed1kg: "Sealed · 1 kg", openW: "Open · ",
    sure: "Sure?", finished: "Empty", close: "Close", removeSealed: "Remove one sealed spool", inAms: "in",
    more: "more…", noCatalog: "Colour catalog not loaded", noColors: "No colours for this type in the catalog",
    added: (n, kind) => `${n} ${kind} spool${n > 1 ? "s" : ""} added`, tapHint: "Tap a colour: one tap is one spool",
    inStock: "In stock", orderedChip: "Ordered", done: "Done",
    errFinished: "Writing off failed", errRemove: "Removing failed", errArrived: "Marking as arrived failed", errAdd: "Adding failed",
    printingSoFar: (m) => `Printing: ${m} so far`, lastPrint: (m) => `Last print ${m}`,
    pricePerRoll: "Price per roll (optional)", recentPrints: "Recent prints",
    emptySpools: "Empty spools", emptyLess: "One empty spool fewer", emptyMore: "One empty spool more",
    emptyEdit: "Type the number of empty spools", refill: "refill", refillToggle: "Refill",
    refillAria: "Refill (no spool)", refillChip: "Refill (no spool)",
    allRefill: "All sealed and ordered: refill", allWithSpool: "All sealed and ordered: with spool",
    errRefill: "Changing refill failed", errEmpty: "Changing empty spools failed",
  },
  nl: {
    sealed: "dicht", open: "open", ordered: "besteld", spools: "spoelen", onWay: "onderweg",
    addSpools: "Spoelen toevoegen", notAvailable: "Filamentvoorraad niet beschikbaar",
    empty: "Geen spoelen op voorraad. Tik op + om er toe te voegen.",
    compactNote: "d = dicht, o = open. Tik op een kleur voor de losse spoelen.", sealedLetter: "d", openLetter: "o",
    onTheWay: "Onderweg", allArrived: "Alles binnen", arrived: "Binnen",
    arrivedAria: (n) => `Eén ${n} binnen`, unorderAria: (n) => `Eén bestelde ${n} eraf`,
    inStockSince: "op voorraad sinds", openSince: "open sinds", sealed1kg: "Dicht · 1 kg", openW: "Open · ",
    sure: "Zeker?", finished: "Op", close: "Sluiten", removeSealed: "Eén dichte spoel eraf", inAms: "in",
    more: "meer…", noCatalog: "Kleurencatalogus niet geladen", noColors: "Geen kleuren voor dit type in de catalogus",
    added: (n, kind) => `${n} ${kind === "ordered" ? "bestelde" : "dichte"} spoel${n > 1 ? "en" : ""} erbij`,
    tapHint: "Tik op een kleur: één tik is één spoel",
    inStock: "Op voorraad", orderedChip: "Besteld", done: "Klaar",
    errFinished: "Afschrijven mislukt", errRemove: "Eraf halen mislukt", errArrived: "Binnen zetten mislukt", errAdd: "Toevoegen mislukt",
    printingSoFar: (m) => `Bezig: tot nu ${m}`, lastPrint: (m) => `Laatste print ${m}`,
    pricePerRoll: "Prijs per rol (optioneel)", recentPrints: "Recente prints",
    emptySpools: "Lege spoelen", emptyLess: "Eén lege spoel minder", emptyMore: "Eén lege spoel meer",
    emptyEdit: "Typ het aantal lege spoelen", refill: "refill", refillToggle: "Refill",
    refillAria: "Refill (zonder spoel)", refillChip: "Refill (zonder spoel)",
    allRefill: "Alle dichte en bestelde: refill", allWithSpool: "Alle dichte en bestelde: met spoel",
    errRefill: "Refill aanpassen mislukt", errEmpty: "Lege spoelen aanpassen mislukt",
  },
};
export const texts = (lang) => (String(lang || "").startsWith("nl") ? TEXTS.nl : TEXTS.en);

// Money: "€2.65" (en) / "€ 2,65" (nl) for euros, "2.65 USD" for other currencies.
export const money = (eur, currency, t = TEXTS.en) => {
  const n = Number(eur || 0).toFixed(2);
  const num = t === TEXTS.nl ? n.replace(".", ",") : n;
  if (currency && currency !== "EUR") return `${num} ${currency}`;
  return t === TEXTS.nl ? `€ ${num}` : `€${num}`;
};

// One line under the header: the running print first, else the last one, else nothing.
export const costLine = (costs, t = TEXTS.en) => {
  if (!costs) return "";
  if (typeof costs.current === "number") return t.printingSoFar(money(costs.current, costs.currency, t));
  if (costs.last) return t.lastPrint(money(costs.last.total_eur, costs.currency, t));
  return "";
};

export const colorName = (catalog, fid, hex, fallback) => {
  const h = normHex(hex);
  const hits = catalog.filter((c) => c.fid === fid && normHex(c.hex) === h);
  const k = hits.find((c) => c.name === fallback) || hits[0];
  return k ? k.name : fallback;
};

// The stock sensor: the YAML entity if set, else sensor.filament_stock, else any sensor that looks like
// ours (spools + written_off). Its ID differs when sensor.filament_stock was already taken.
const isStock = (st) => !!st && !!st.attributes && Array.isArray(st.attributes.spools) && "written_off" in st.attributes;
export const stockEntity = (states, configured) => {
  if (configured) return configured;
  if (isStock(states["sensor.filament_stock"])) return "sensor.filament_stock";
  return Object.keys(states).find((id) => id.startsWith("sensor.") && isStock(states[id])) || "sensor.filament_stock";
};

// uuid → {ams, slot}, from the sensor's "ams" attribute (the integration knows where each spool sits).
export const amsPlaces = (attr) => new Map(Object.entries((attr && attr.ams) || {}));

export const amsLabel = (places) =>
  places.length
    ? "AMS " + places.map((p) => `${p.ams} · ${p.slot}`).sort().join(", ")
    : "";

export const group = (spools, catalog, ams) => {
  const types = new Map();
  for (const s of spools) {
    // The catalog decides the type name; the AMS sometimes reports a longer one.
    const catType = catalog.find((c) => c.fid === s.fid);
    const type = catType ? catType.type : s.type;
    if (!types.has(type)) types.set(type, { count: 0, colors: new Map() });
    const t = types.get(type);
    t.count++;
    const hex = normHex(s.hex);
    const key = type + hex;
    if (!t.colors.has(key)) {
      const cat = catalog.find((c) => c.fid === s.fid && normHex(c.hex) === hex);
      t.colors.set(key, {
        fid: s.fid, type, hex, cols: cat ? cat.cols : [hex],
        name: colorName(catalog, s.fid, hex, s.color || hex),
        spools: [], sealed: 0, open: 0, ordered: 0, refills: 0, openG: 0, totalG: 0, inAms: false, ams: [],
      });
    }
    const k = t.colors.get(key);
    k.spools.push(s);
    if (s.status === "sealed") k.sealed++;
    else if (s.status === "ordered") k.ordered++;
    else { k.open++; k.openG += s.g; }
    if (s.refill && s.status !== "open") k.refills++;
    if (ams.has(s.uuid)) { k.inAms = true; k.ams.push(ams.get(s.uuid)); }
    k.totalG = k.openG + k.sealed * 1000;
  }
  return [...types.entries()]
    .sort((a, b) => b[1].count - a[1].count)
    .map(([type, t]) => ({
      type,
      colors: [...t.colors.values()].sort((a, b) => a.name.localeCompare(b.name, "en")),
    }));
};

// Ordered spools aren't here yet: show them apart from the stock.
export const split = (spools) => ({
  stock: spools.filter((s) => s.status !== "ordered"),
  ordered: spools.filter((s) => s.status === "ordered"),
});

export const byWeight = (groups) =>
  groups.flatMap((g) => g.colors).sort((a, b) => b.totalG - a.totalG);

// refills: show how many of the sealed ones are refills (only with refills switched on).
export const counts = (k, t = TEXTS.en, refills = false) =>
  [
    k.sealed ? `${k.sealed} ${t.sealed}${refills && k.refills ? ` (${k.refills} ${t.refill})` : ""}` : "",
    k.open ? `${k.open} ${t.open}` : "",
  ].filter(Boolean).join(" · ");

// One icon for a whole colour: the refill icon only when nothing of it is on a spool —
// no open roll (that sits on a spool) and every sealed and ordered roll a refill.
export const allRefill = (k) => k.refills > 0 && !k.open && k.refills === k.sealed + k.ordered;

export const weight = (g, t = TEXTS.en) => {
  if (g < 1000) return `${Math.round(g)} g`;
  const kg = String(Math.round(g / 100) / 10);
  return `${t === TEXTS.nl ? kg.replace(".", ",") : kg} kg`;
};

// ---------------------------------------------------------------------------
// The card itself. Everything below only runs in the browser.

// The integration loads this file as …?v=<version>; reuse that to bust the catalog cache.
const VERSION = (() => {
  try {
    return new URL(import.meta.url).searchParams.get("v") || "";
  } catch (e) {
    return "";
  }
})();
const VIEWS = ["tiles", "shelf", "list"];

let catalogPromise = null;
const loadCatalog = () => {
  if (!catalogPromise) {
    catalogPromise = fetch(new URL(`filament-colors.json?v=${VERSION}`, import.meta.url))
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then((list) => ({ list, ok: true }))
      .catch(() => ({ list: [], ok: false }));
  }
  return catalogPromise;
};

const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

// Darker shade of a colour, for the edges of the spool.
const darker = (hex, f) => {
  const n = parseInt(normHex(hex).slice(1), 16) || 0;
  return `rgb(${Math.round((n >> 16) * f)},${Math.round(((n >> 8) & 255) * f)},${Math.round((n & 255) * f)})`;
};

// Relative luminance (WCAG), 0 = black, 1 = white.
const luminance = (hex) => {
  const n = parseInt(normHex(hex).slice(1), 16);
  const lin = (c) => ((c /= 255) <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
  return 0.2126 * lin(n >> 16) + 0.7152 * lin((n >> 8) & 255) + 0.0722 * lin(n & 255);
};

let spoolCounter = 0;
// Spool: flange, a ring showing what's left (frac of 1 kg), hub in the middle.
// Multi-colour = split ring.
const spool = (raw, size, frac = 1, rawCols) => {
  const hex = normHex(raw);
  const cols = rawCols && rawCols.map(normHex);
  const r = size / 2;
  let defs = "";
  let fill = hex;
  if (cols && cols.length > 1) {
    const id = "fs" + ++spoolCounter;
    const stops = cols
      .map((c, i) => `<stop offset="${i / cols.length}" stop-color="${c}"/><stop offset="${(i + 1) / cols.length}" stop-color="${c}"/>`)
      .join("");
    defs = `<defs><linearGradient id="${id}">${stops}</linearGradient></defs>`;
    fill = `url(#${id})`;
  }
  const inner = r * 0.34, outer = r * 0.94;
  const ring = inner + (outer - inner) * Math.max(0.12, Math.min(1, frac));
  // Very dark or very light disappears against the card (black in a dark theme,
  // white in a light theme): then use an edge in the theme's text colour.
  const lum = luminance(hex);
  const faint = lum < 0.15 || lum > 0.85;
  const edge = (f) => (faint ? "var(--fs-muted)" : darker(hex, f));
  const eo = (o) => (faint ? ".5" : o);
  return `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" aria-hidden="true">${defs}
<circle cx="${r}" cy="${r}" r="${outer}" fill="var(--fs-chip)" stroke="${edge(0.75)}" stroke-opacity="${eo(".35")}"/>
<circle cx="${r}" cy="${r}" r="${ring}" fill="${fill}" stroke="${edge(0.7)}" stroke-opacity="${eo(".5")}"/>
<circle cx="${r}" cy="${r}" r="${inner}" fill="var(--fs-hub)" stroke="${edge(0.6)}" stroke-opacity="${eo(".4")}"/></svg>`;
};

// Refill: a smaller coil without hub, inside a dashed circle where the spool would be.
export const refillSpool = (raw, size, rawCols) => {
  const hex = normHex(raw);
  const cols = rawCols && rawCols.map(normHex);
  const r = size / 2;
  let defs = "";
  let paint = hex;
  if (cols && cols.length > 1) {
    const id = "fr" + ++spoolCounter;
    const stops = cols
      .map((c, i) => `<stop offset="${i / cols.length}" stop-color="${c}"/><stop offset="${(i + 1) / cols.length}" stop-color="${c}"/>`)
      .join("");
    defs = `<defs><linearGradient id="${id}">${stops}</linearGradient></defs>`;
    paint = `url(#${id})`;
  }
  const inner = r * 0.34, outer = r * 0.75;
  const lum = luminance(hex);
  const faint = lum < 0.15 || lum > 0.85;
  const edge = faint ? "var(--fs-muted)" : darker(hex, 0.7);
  const dash = Math.max(1.5, size / 14).toFixed(1);
  return `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" aria-hidden="true">${defs}
<circle cx="${r}" cy="${r}" r="${r * 0.94}" fill="none" stroke="var(--fs-muted)" stroke-opacity=".7" stroke-width="${Math.max(1, size / 30).toFixed(1)}" stroke-dasharray="${dash} ${dash}"/>
<circle cx="${r}" cy="${r}" r="${(inner + outer) / 2}" fill="none" stroke="${paint}" stroke-width="${outer - inner}"/>
<circle cx="${r}" cy="${r}" r="${outer}" fill="none" stroke="${edge}" stroke-opacity=".5"/></svg>`;
};

// Empty spool: flange and hub, no filament.
const emptySpool = (size) => {
  const r = size / 2;
  return `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" aria-hidden="true">
<circle cx="${r}" cy="${r}" r="${r * 0.94}" fill="var(--fs-chip)" stroke="var(--fs-muted)" stroke-opacity=".6"/>
<circle cx="${r}" cy="${r}" r="${r * 0.34}" fill="var(--fs-hub)" stroke="var(--fs-muted)" stroke-opacity=".6"/></svg>`;
};

const STYLE = `
:host{--fs-fg:var(--primary-text-color);--fs-muted:var(--secondary-text-color);--fs-line:var(--divider-color);
--fs-chip:var(--secondary-background-color,rgba(127,127,127,.14));--fs-accent:var(--primary-color);
--fs-on-accent:var(--text-primary-color,#fff);--fs-hub:var(--primary-background-color);--fs-ok:var(--success-color,#2e9e5b);
--fs-err:var(--error-color,#db4437)}
ha-card{padding:16px;color:var(--fs-fg);background:var(--ha-card-background,var(--card-background-color))}
button{font:inherit;color:inherit}
button:focus-visible,[role=button]:focus-visible{outline:2px solid var(--fs-accent);outline-offset:2px}
.ch{display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;gap:8px}
.ch b{font-size:1.1rem;font-weight:500}.ch span{color:var(--fs-muted);font-size:.85rem;font-variant-numeric:tabular-nums}
.plus{width:32px;height:32px;flex:none;border-radius:50%;border:0;background:var(--fs-accent);color:var(--fs-on-accent);font-size:20px;line-height:1;cursor:pointer}
.th{font-size:.75rem;text-transform:uppercase;letter-spacing:.06em;color:var(--fs-muted);margin:14px 0 6px}
.empty,.msg{color:var(--fs-muted);font-size:.9rem;padding:8px 0}
[role=button]{cursor:pointer}
.badge{white-space:nowrap;position:absolute;top:6px;right:10px;font-size:.6rem;font-weight:700;background:var(--fs-accent);color:var(--fs-on-accent);border-radius:6px;padding:1px 4px}
.badge.inline{position:static;vertical-align:1px}
/* tiles */
.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(96px,1fr));gap:6px}
.tile{display:flex;flex-direction:column;align-items:center;text-align:center;padding:8px 4px;border-radius:10px;position:relative}
.tile:hover,.tile.active{background:var(--fs-chip)}
.tile .n{font-size:.82rem;font-weight:500;margin-top:4px;line-height:1.2;max-width:100%;overflow-wrap:anywhere;hyphens:auto}
.tile .c{font-size:.72rem;color:var(--fs-muted);line-height:1.3;font-variant-numeric:tabular-nums}
.ctiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(62px,1fr));gap:2px}
.ctiles .tile{padding:6px 2px}.ctiles .n{font-size:.68rem}.ctiles .c{font-size:.66rem}
.ctiles .badge{right:2px;top:2px}
.note{color:var(--fs-muted);font-size:.8rem;margin-top:8px}
/* shelf */
.sr{display:grid;grid-template-columns:110px 1fr auto;gap:10px;align-items:center;padding:5px 4px;border-bottom:1px solid var(--fs-line);border-radius:6px}
.sr:last-child{border-bottom:0}.sr:hover,.sr.active{background:var(--fs-chip)}
.sr .n{font-size:.85rem;min-width:0}.sr .n small{display:block;color:var(--fs-muted);font-size:.72rem}
.sr .sp{display:flex;flex-wrap:wrap;gap:3px}.sr .sp span{display:inline-flex}
.sr .sp .ams{outline:2px solid var(--fs-accent);outline-offset:1px;border-radius:50%}
.sr .g{font-size:.8rem;color:var(--fs-muted);font-variant-numeric:tabular-nums;text-align:right}
/* list */
.lr{display:grid;grid-template-columns:30px 1fr 92px;gap:10px;align-items:center;padding:6px 4px;border-bottom:1px solid var(--fs-line);border-radius:6px}
.lr:last-child{border-bottom:0}.lr:hover,.lr.active{background:var(--fs-chip)}
.lr svg{display:block}
.lr .n{font-size:.88rem;min-width:0}.lr .n small{color:var(--fs-muted);font-size:.74rem;display:block}
.bar{height:6px;border-radius:3px;background:var(--fs-chip);overflow:hidden;margin-top:4px}.bar i{display:block;height:100%;background:var(--fs-accent)}
.lr .g{font-size:.78rem;text-align:right;font-variant-numeric:tabular-nums}
/* single spools */
.detail{background:var(--fs-chip);border-radius:10px;padding:8px 10px;margin:6px 0 8px}
.dh{display:flex;justify-content:space-between;align-items:center;font-size:.85rem;font-weight:500;margin-bottom:4px}
.dh small{color:var(--fs-muted);font-weight:400}
.close{border:0;background:none;color:var(--fs-muted);font-size:18px;line-height:1;cursor:pointer;padding:2px 6px}
.dr{display:grid;grid-template-columns:26px 1fr auto;gap:10px;align-items:center;padding:4px 0;border-top:1px solid var(--fs-line)}
.dr svg{display:block}.dr .t{font-size:.82rem;font-variant-numeric:tabular-nums}.dr .t small{display:block;color:var(--fs-muted);font-size:.72rem}
.btn{border:0;background:var(--card-background-color);border-radius:14px;padding:5px 12px;font-size:.8rem;font-weight:500;cursor:pointer;min-width:56px}
.btn.sure{background:var(--fs-err);color:#fff}
.err{color:var(--fs-err);font-size:.8rem;font-weight:500;padding-top:4px}
/* add */
.chips{display:flex;flex-wrap:wrap;gap:6px;margin:4px 0 12px}
.chipb{border:0;background:var(--fs-chip);color:var(--fs-fg);border-radius:16px;padding:6px 12px;font-size:.85rem;cursor:pointer}
.chipb[aria-pressed="true"]{background:var(--fs-accent);color:var(--fs-on-accent)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(64px,1fr));gap:4px}
.sw{border:0;background:none;color:var(--fs-fg);display:flex;flex-direction:column;align-items:center;gap:2px;padding:6px 2px;border-radius:10px;cursor:pointer;position:relative}
.sw:hover{background:var(--fs-chip)}.sw span{font-size:.68rem;line-height:1.15;text-align:center;max-width:100%;overflow-wrap:anywhere;hyphens:auto}
.sw em{position:absolute;top:2px;right:6px;font-style:normal;font-size:.68rem;font-weight:700;background:var(--fs-ok);color:#fff;border-radius:9px;min-width:18px;padding:1px 4px}
.foot{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-top:12px;font-size:.85rem;color:var(--fs-muted)}
.ow{display:grid;grid-template-columns:30px 1fr auto auto;gap:8px;align-items:center;padding:5px 4px;border-top:1px dashed var(--fs-line)}
.ow.r{grid-template-columns:30px 1fr auto auto auto}
.ow svg{display:block;opacity:.75}.ow .n{font-size:.85rem;min-width:0}.ow .n small{display:block;color:var(--fs-muted);font-size:.72rem}
.thr{display:flex;justify-content:space-between;align-items:center;margin:14px 0 4px}.thr .th{margin:0}
.onway{border:1.5px dashed var(--fs-line);border-radius:10px;padding:2px 8px 4px;margin-top:10px}
.cost{font-size:.82rem;color:var(--fs-muted);margin:-2px 0 6px;cursor:pointer;font-variant-numeric:tabular-nums}
.prints{background:var(--fs-chip);border-radius:10px;padding:6px 10px;margin:0 0 8px;font-size:.8rem}
.prints div{display:grid;grid-template-columns:auto 1fr auto;gap:8px;padding:3px 0;border-top:1px solid var(--fs-line)}
.prints div:first-child{border-top:0}.prints span:nth-child(2){overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.price{display:flex;align-items:center;gap:8px;margin:0 0 10px;font-size:.85rem;color:var(--fs-muted)}
.price input{width:90px;font:inherit;padding:4px 6px;border-radius:6px;border:1px solid var(--fs-line);background:var(--card-background-color);color:var(--fs-fg)}
.es{display:flex;align-items:center;gap:8px;margin:0 0 8px;font-size:.88rem}
.es svg{display:block;flex:none}.es .l{flex:1;color:var(--fs-muted)}
.es .rb{width:32px;height:32px;border-radius:50%;border:1px solid var(--fs-line);background:none;font-size:18px;line-height:1;cursor:pointer}
.es .rb:disabled{opacity:.4;cursor:default}
.es .cnt{border:0;background:none;font-size:1rem;font-weight:500;min-width:32px;cursor:pointer;font-variant-numeric:tabular-nums}
.es input{width:64px;font:inherit;padding:4px 6px;border-radius:6px;border:1px solid var(--fs-line);background:var(--card-background-color);color:var(--fs-fg)}
.bs{display:flex;gap:6px}
.btn[aria-pressed="true"]{background:var(--fs-accent);color:var(--fs-on-accent)}
.bulk{display:flex;flex-wrap:wrap;gap:6px;margin-top:12px}
.done{border:0;background:var(--fs-accent);color:var(--fs-on-accent);border-radius:8px;padding:8px 16px;font-weight:500;cursor:pointer}
@media (prefers-reduced-motion:no-preference){.sw em{animation:pop .2s}@keyframes pop{from{transform:scale(.6)}}}
`;

// In Node (tests) HTMLElement doesn't exist; use an empty base so the file stays importable.
const Base = typeof HTMLElement !== "undefined" ? HTMLElement : class {};

class FilamentStockCard extends Base {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._catalog = [];
    this._catalogOk = true;
    this._ams = new Map();
    this._open = null; // key of the colour whose single spools are shown
    this._sure = null; // id of the spool showing "Sure?"
    this._adding = false;
    this._addType = null;
    this._more = false;
    this._added = {};
    this._error = null; // short message when a script call fails
    this._groups = [];
    this._ordered = [];
    this._addStatus = "sealed"; // add as sealed (in stock) or ordered
    this._costs = null; // the sensor's "costs" attribute; null when print costs are off
    this._showPrints = false;
    this._typedPrice = {}; // fid → price typed in the + screen (kept across re-renders)
    this._refills = false; // the sensor's refills_enabled
    this._editEmpty = false; // typing the number of empty spools
    this._addRefill = (() => {
      try {
        return localStorage.getItem("ams_filament_stock.refill") === "1";
      } catch (e) {
        return false;
      }
    })();
    this.shadowRoot.addEventListener("focusout", (e) => {
      if (this._editEmpty && e.target.classList && e.target.classList.contains("esin")) this._stopEditEmpty();
    });
    this.shadowRoot.addEventListener("change", (e) => {
      if (e.target.classList && e.target.classList.contains("esin")) this._setEmpty(e.target.value);
    });
    this.shadowRoot.addEventListener("click", (e) => this._click(e));
    this.shadowRoot.addEventListener("input", (e) => {
      if (e.target.dataset && e.target.dataset.fid) this._typedPrice[e.target.dataset.fid] = e.target.value;
      if (e.target.classList && e.target.classList.contains("esin")) this._emptyTyped = e.target.value;
    });
    this.shadowRoot.addEventListener("keydown", (e) => {
      if (e.target.classList && e.target.classList.contains("esin")) {
        if (e.key === "Enter") e.target.blur(); // blur fires change → saved
        if (e.key === "Escape") this._stopEditEmpty();
        return;
      }
      if ((e.key === "Enter" || e.key === " ") && e.target.getAttribute("role") === "button") {
        e.preventDefault();
        this._click(e);
      }
    });
    loadCatalog().then(({ list, ok }) => {
      this._catalog = list;
      this._catalogOk = ok;
      this._render();
    });
  }

  setConfig(config) {
    const view = config.view || "tiles";
    if (!VIEWS.includes(view)) throw new Error(`view must be tiles, shelf or list`);
    this._config = {
      view,
      compact: config.compact === true,
      entity: config.entity || null,
      title: config.title || "Filament",
      language: config.language || null, // nl or en; default: the HA user's language
    };
    this._key0 = null;
    this._entity = null;
    if (this._hass) this.hass = this._hass;
  }

  set hass(h) {
    this._hass = h;
    if (!this._config) return;
    // Only the stock sensor matters; HA calls this setter on every state change in the house.
    if (!this._entity || !isStock(h.states[this._entity])) this._entity = stockEntity(h.states, this._config.entity);
    const st = h.states[this._entity];
    const key = st ? st.state + "|" + st.last_updated : "-";
    if (key === this._key0) return;
    if (this._editEmpty) return; // typing the empty-spool count: render when done (keeps focus)
    this._key0 = key;
    this._ams = amsPlaces(st && st.attributes);
    this._render();
  }

  static getConfigElement() {
    return document.createElement("ams-filament-stock-card-editor");
  }

  static getStubConfig() {
    return { view: "tiles" };
  }

  getCardSize() {
    const colors = this._groups.reduce((n, g) => n + g.colors.length, 0);
    if (this._config && this._config.view === "tiles") return 2 + Math.ceil(colors / 4) * 2;
    return 2 + colors;
  }

  _spools() {
    const st = this._hass && this._hass.states[this._entity];
    if (!st || st.state === "unavailable" || st.state === "unknown") return null;
    const sp = st.attributes && st.attributes.spools;
    return Array.isArray(sp) ? sp : null;
  }

  _render() {
    if (!this._config || !this._hass) return;
    const spools = this._spools();
    let body;
    this._t = texts(this._config.language || (this._hass.locale && this._hass.locale.language) || this._hass.language);
    const t = this._t;
    if (!spools) {
      this._groups = [];
      body = `<div class="ch"><b>${esc(this._config.title)}</b></div><div class="msg">${t.notAvailable}</div>`;
    } else {
      const { stock, ordered } = split(spools);
      this._groups = group(stock, this._catalog, this._ams);
      this._ordered = byWeight(group(ordered, this._catalog, new Map()));
      const attrs = this._hass.states[this._entity].attributes || {};
      this._costs = attrs.costs || null;
      this._refills = attrs.refills_enabled === true;
      this._empty = Number(attrs.empty_spools) || 0;
      body = this._header(stock, ordered.length) + this._emptyLine() + (this._adding ? this._addPanel() : this._costPart() + this._overview() + this._onTheWay());
    }
    this.shadowRoot.innerHTML = `<style>${STYLE}</style><ha-card lang="${t === TEXTS.nl ? "nl" : "en"}">${body}</ha-card>`;
  }

  _header(spools, ordered) {
    const sealed = spools.filter((s) => s.status === "sealed").length;
    const total = spools.reduce((n, s) => n + (s.status === "sealed" ? 1000 : Number(s.g) || 0), 0);
    const t = this._t;
    const onWay = ordered ? ` · ${ordered} ${t.onWay}` : "";
    return `<div class="ch"><div><b>${esc(this._config.title)}</b><br><span>${spools.length} ${t.spools} · ${sealed} ${t.sealed} · ${weight(total, t)}${onWay}</span></div>
<button class="plus" data-act="plus" aria-label="${t.addSpools}" aria-pressed="${this._adding}">${this._adding ? "×" : "+"}</button></div>`;
  }

  // Empty spools: − count +; tap the count to type it. Only with refills switched on.
  _emptyLine() {
    if (!this._refills) return "";
    const t = this._t;
    const n = this._empty;
    const count = this._editEmpty
      ? `<input class="esin" type="number" min="0" max="999" inputmode="numeric" value="${esc(this._emptyTyped ?? n)}" aria-label="${esc(t.emptyEdit)}">`
      : `<button class="cnt" data-act="editempty" aria-label="${esc(t.emptyEdit)}">${n}</button>`;
    return `<div class="es">${emptySpool(26)}<span class="l">${t.emptySpools}</span>
<button class="rb" data-act="emptyless" aria-label="${esc(t.emptyLess)}"${n > 0 ? "" : " disabled"}>−</button>${count}
<button class="rb" data-act="emptymore" aria-label="${esc(t.emptyMore)}">+</button></div>`;
  }

  _stopEditEmpty() {
    this._editEmpty = false;
    this._emptyTyped = undefined;
    this._render();
  }

  _setEmpty(v) {
    const n = Math.max(0, Math.min(999, parseInt(String(v), 10) || 0));
    this._editEmpty = false;
    this._emptyTyped = undefined;
    this._call("set_empty_spools", { count: n }, this._t.errEmpty);
    this._render();
  }

  // Icon for one sealed or ordered spool: the refill icon when it is a refill.
  _one(k, s, size, frac) {
    return this._refills && s.refill && s.status !== "open" ? refillSpool(k.hex, size, k.cols) : spool(k.hex, size, frac, k.cols);
  }

  // Icon for a whole colour (tiles, list).
  _colorIcon(k, size) {
    return this._refills && allRefill(k) ? refillSpool(k.hex, size, k.cols) : spool(k.hex, size, 1, k.cols);
  }

  _costPart() {
    const t = this._t;
    const line = costLine(this._costs, t);
    if (!line) return "";
    let list = "";
    if (this._showPrints) {
      const rows = (this._costs.prints || []).map((p) => {
        const when = String(p.end || "").slice(0, 16).replace("T", " ");
        const mark = p.outcome === "finish" ? "✓" : "✗";
        return `<div><span>${esc(when)} ${mark}</span><span>${esc(p.name)}</span><span>${esc(money(p.total_eur, this._costs.currency, t))}</span></div>`;
      }).join("");
      list = `<div class="prints" aria-label="${esc(t.recentPrints)}">${rows}</div>`;
    }
    return `<div class="cost" role="button" tabindex="0" data-act="costs" aria-expanded="${this._showPrints}">${esc(line)}</div>${list}`;
  }

  _overview() {
    if (!this._groups.length) return `<div class="empty">${this._t.empty}</div>`;
    const { view, compact } = this._config;
    if (view === "list") return byWeight(this._groups).map((k) => this._listRow(k)).join("");
    if (view === "shelf") {
      return this._groups
        .map((g) => `<div class="th">${esc(g.type)}</div>` + g.colors.map((k) => this._shelfRow(k)).join(""))
        .join("");
    }
    if (compact) {
      const all = byWeight(this._groups);
      const open = all.find((k) => this._key(k) === this._open);
      return `<div class="ctiles">${all.map((k) => this._tile(k, true)).join("")}</div>${open ? this._detail(open) : ""}
<div class="note">${this._t.compactNote}</div>`;
    }
    return this._groups
      .map((g) => {
        const open = g.colors.find((k) => this._key(k) === this._open);
        return `<div class="th">${esc(g.type)}</div><div class="tiles">${g.colors.map((k) => this._tile(k, false)).join("")}</div>${open ? this._detail(open) : ""}`;
      })
      .join("");
  }

  // Ordered spools: one row per colour with Arrived and −, and All arrived at the top.
  _onTheWay() {
    if (!this._ordered.length) return "";
    const t = this._t;
    const rows = this._ordered
      .map((k) => {
        const first = k.spools[0];
        const last = k.spools[k.spools.length - 1];
        const icon = this._refills && k.refills === k.ordered ? refillSpool(k.hex, 26, k.cols) : spool(k.hex, 26, 1, k.cols);
        const ref = this._refills && k.refills ? ` (${k.refills} ${t.refill})` : "";
        const all = k.refills === k.ordered;
        const tog = this._refills
          ? `<button class="btn" data-act="refillcolor" data-ids="${esc(k.spools.map((s) => s.id).join(","))}" data-r="${all ? "0" : "1"}" aria-pressed="${all}" aria-label="${esc(t.refillAria)}">${t.refillToggle}</button>`
          : "";
        return `<div class="ow${this._refills ? " r" : ""}">${icon}<div class="n">${esc(k.name)}<small>${esc(k.type)} · ${k.ordered} ${t.ordered}${ref}</small></div>
${tog}<button class="btn" data-act="arrived" data-id="${esc(first.id)}" aria-label="${esc(t.arrivedAria(k.name))}">${t.arrived}</button>
<button class="btn" data-act="unorder" data-id="${esc(last.id)}" aria-label="${esc(t.unorderAria(k.name))}">−</button></div>`;
      })
      .join("");
    return `<div class="onway"><div class="thr"><div class="th">${t.onTheWay}</div><button class="btn" data-act="allarrived">${t.allArrived}</button></div>${rows}${!this._open && this._error ? `<div class="err">${esc(this._error)}</div>` : ""}</div>`;
  }

  _key(k) {
    return k.type + k.hex;
  }

  _btnAttr(k) {
    const key = this._key(k);
    return `role="button" tabindex="0" data-act="color" data-k="${esc(key)}" aria-expanded="${key === this._open}"`;
  }

  _tile(k, compact) {
    const active = this._key(k) === this._open ? " active" : "";
    const badge = k.inAms ? `<span class="badge">${esc(amsLabel(k.ams))}</span>` : "";
    const t = this._t;
    const line = compact
      ? `${k.sealed ? k.sealed + t.sealedLetter + " " : ""}${k.open ? k.open + t.openLetter : ""}`
      : `${counts(k, t, this._refills)}<br>${k.open ? weight(k.openG, t) : k.sealed + " × 1 kg"}`;
    return `<div class="tile${active}" ${this._btnAttr(k)}>${badge}${this._colorIcon(k, compact ? 34 : 44)}<div class="n">${esc(k.name)}</div><div class="c">${line}</div></div>`;
  }

  _shelfRow(k) {
    const active = this._key(k) === this._open;
    const sp = [...k.spools].sort((a, b) => (a.status === "sealed") - (b.status === "sealed") || b.g - a.g);
    const rings = sp
      .map((s) => {
        const sealed = s.status === "sealed";
        const ams = this._ams.has(s.uuid);
        const tip = (sealed ? this._t.sealed : weight(s.g, this._t)) + (ams ? ` · ${this._t.inAms} ` + amsLabel([this._ams.get(s.uuid)]) : "");
        return `<span title="${esc(tip)}"${ams ? ' class="ams"' : ""}>${this._one(k, s, 26, sealed ? 1 : s.g / 1000)}</span>`;
      })
      .join("");
    const badge = k.inAms ? ` <span class="badge inline">${esc(amsLabel(k.ams))}</span>` : "";
    return `<div class="sr${active ? " active" : ""}" ${this._btnAttr(k)}><div class="n">${esc(k.name)}${badge}<small>${counts(k, this._t, this._refills)}</small></div><div class="sp">${rings}</div><div class="g">${weight(k.totalG, this._t)}</div></div>${active ? this._detail(k) : ""}`;
  }

  _listRow(k) {
    const active = this._key(k) === this._open;
    const badge = k.inAms ? ` <span class="badge inline">${esc(amsLabel(k.ams))}</span>` : "";
    return `<div class="lr${active ? " active" : ""}" ${this._btnAttr(k)}>${this._colorIcon(k, 30)}<div class="n">${esc(k.name)}${badge}<small>${esc(k.type)} · ${counts(k, this._t, this._refills)}</small><div class="bar"><i style="width:${Math.min(100, k.totalG / 30)}%"></i></div></div><div class="g">${weight(k.totalG, this._t)}</div></div>${active ? this._detail(k) : ""}`;
  }

  _detail(k) {
    const t = this._t;
    const sp = [...k.spools].sort((a, b) => (a.status === "sealed") - (b.status === "sealed") || b.g - a.g);
    const rows = sp
      .map((s) => {
        const sealed = s.status === "sealed";
        const ams = this._ams.has(s.uuid) ? ` <span class="badge inline">${esc(amsLabel([this._ams.get(s.uuid)]))}</span>` : "";
        const since = s.since ? `<small>${sealed ? t.inStockSince : t.openSince} ${esc(t === TEXTS.nl ? s.since.split("-").reverse().join("-") : s.since)}</small>` : "";
        const btn = sealed
          ? `<button class="btn" data-act="remove" data-id="${esc(s.id)}" aria-label="${t.removeSealed}">−</button>`
          : this._sure === s.id
            ? `<button class="btn sure" data-act="finished" data-id="${esc(s.id)}">${t.sure}</button>`
            : `<button class="btn" data-act="sure" data-id="${esc(s.id)}">${t.finished}</button>`;
        const ref = this._refills && sealed
          ? `<button class="btn" data-act="refill" data-id="${esc(s.id)}" data-r="${s.refill ? "0" : "1"}" aria-pressed="${!!s.refill}" aria-label="${esc(t.refillAria)}">${t.refillToggle}</button>`
          : "";
        return `<div class="dr">${this._one(k, s, 26, sealed ? 1 : s.g / 1000)}<div class="t">${sealed ? t.sealed1kg : t.openW + weight(s.g, t)}${ams}${since}</div><span class="bs">${ref}${btn}</span></div>`;
      })
      .join("");
    return `<div class="detail"><div class="dh"><span>${esc(k.name)} <small>${esc(k.type)}</small></span><button class="close" data-act="close" aria-label="${t.close}">×</button></div>${rows}${this._error ? `<div class="err">${esc(this._error)}</div>` : ""}</div>`;
  }

  _addPanel() {
    const t = this._t;
    const own = this._groups.map((g) => g.type);
    const all = [...new Set(this._catalog.map((c) => c.type))].sort((a, b) => a.localeCompare(b, "en"));
    const rest = all.filter((t) => !own.includes(t));
    const types = own.length ? own : all;
    if (!this._addType) this._addType = types[0] || null;
    const visible = this._more || !own.length ? [...own, ...rest] : own;
    const chip = (t) => `<button class="chipb" data-act="type" data-t="${esc(t)}" aria-pressed="${t === this._addType}">${esc(t)}</button>`;
    const more = own.length && rest.length && !this._more ? `<button class="chipb" data-act="more">${t.more}</button>` : "";
    let grid;
    if (!this._catalogOk) grid = `<div class="msg">${t.noCatalog}</div>`;
    else {
      const colors = this._catalog.filter((c) => c.type === this._addType);
      grid = colors.length
        ? `<div class="grid">${colors
            .map((c) => {
              const n = this._added[c.code] || 0;
              return `<button class="sw" data-act="add" data-i="${this._catalog.indexOf(c)}">${n ? `<em>+${n}</em>` : ""}${spool(c.hex, 40, 1, c.cols)}<span>${esc(c.name)}</span></button>`;
            })
            .join("")}</div>`
        : `<div class="msg">${t.noColors}</div>`;
    }
    const tot = Object.values(this._added).reduce((a, b) => a + b, 0);
    const kind = this._addStatus === "ordered" ? "ordered" : "sealed";
    const foot = tot ? t.added(tot, kind) : t.tapHint;
    const statusChip = (w, text) => `<button class="chipb" data-act="status" data-s="${w}" aria-pressed="${this._addStatus === w}">${text}</button>`;
    const fid = this._addFid();
    const priceField = this._costs && fid
      ? `<label class="price">${esc(t.pricePerRoll)} <input type="number" min="0" step="0.01" inputmode="decimal" data-fid="${esc(fid)}" value="${esc(this._priceFor(fid))}"></label>`
      : "";
    const refillChip = this._refills
      ? `<button class="chipb" data-act="addrefill" aria-pressed="${this._addRefill}">${t.refillChip}</button>`
      : "";
    const bulkBtn = (id, r, text) =>
      this._sure === id
        ? `<button class="btn sure" data-act="bulk" data-r="${r}">${t.sure} ${text}</button>`
        : `<button class="btn" data-act="sure" data-id="${id}">${text}</button>`;
    const bulk = this._refills
      ? `<div class="bulk">${bulkBtn("bulk-refill", "1", t.allRefill)}${bulkBtn("bulk-spool", "0", t.allWithSpool)}</div>`
      : "";
    return `<div class="th">${t.addSpools}</div><div class="chips">${statusChip("sealed", t.inStock)}${statusChip("ordered", t.orderedChip)}${refillChip}</div>${priceField}<div class="chips">${visible.map(chip).join("")}${more}</div>${grid}${bulk}
<div class="foot"><span>${this._error ? `<span class="err">${esc(this._error)}</span>` : foot}</span><button class="done" data-act="done">${t.done}</button></div>`;
  }

  _addFid() {
    const c = this._catalog.find((x) => x.type === this._addType);
    return c ? c.fid : null;
  }

  _priceFor(fid) {
    if (fid in this._typedPrice) return this._typedPrice[fid];
    const p = this._costs && this._costs.prices && this._costs.prices[fid];
    return p == null ? "" : String(p);
  }

  // Call an ams_filament_stock action; only update the counter on success, otherwise show a message.
  _call(service, data, message, ok) {
    Promise.resolve()
      .then(() => this._hass.callService("ams_filament_stock", service, data))
      .then(() => {
        if (ok) {
          ok();
          this._render();
        }
      })
      .catch(() => {
        this._error = message;
        this._render();
      });
  }

  _click(e) {
    const el = e.target.closest("[data-act]");
    if (!el) return;
    const d = el.dataset;
    const act = d.act;
    if (act !== "sure") this._sure = null;
    this._error = null;
    if (act === "plus" || act === "done") {
      this._adding = act === "plus" && !this._adding;
      this._added = {};
      this._addStatus = "sealed";
      this._more = false;
      this._addType = null;
    } else if (act === "color") {
      this._open = this._open === d.k ? null : d.k;
    } else if (act === "costs") {
      this._showPrints = !this._showPrints;
    } else if (act === "close") {
      this._open = null;
    } else if (act === "sure") {
      this._sure = d.id;
      clearTimeout(this._sureTimer);
      this._sureTimer = setTimeout(() => {
        this._sure = null;
        this._render();
      }, 4000);
    } else if (act === "finished") {
      this._call("finished", { id: d.id }, this._t.errFinished);
    } else if (act === "remove") {
      // Exactly this sealed spool (it may be a refill or not), not just the newest of the colour.
      this._call("finished", { id: d.id }, this._t.errRemove);
    } else if (act === "arrived") {
      this._call("arrived", { id: d.id }, this._t.errArrived);
    } else if (act === "allarrived") {
      this._call("arrived", {}, this._t.errArrived);
    } else if (act === "unorder") {
      this._call("finished", { id: d.id }, this._t.errRemove);
    } else if (act === "status") {
      this._addStatus = d.s === "ordered" ? "ordered" : "sealed";
      this._added = {};
    } else if (act === "type") {
      this._addType = d.t;
    } else if (act === "more") {
      this._more = true;
    } else if (act === "editempty") {
      this._editEmpty = true;
      this._render();
      const inp = this.shadowRoot.querySelector(".esin");
      if (inp) inp.focus();
      return;
    } else if (act === "emptyless" || act === "emptymore") {
      this._call("set_empty_spools", { count: Math.max(0, this._empty + (act === "emptymore" ? 1 : -1)) }, this._t.errEmpty);
    } else if (act === "refill") {
      this._call("set_refill", { id: d.id, refill: d.r === "1" }, this._t.errRefill);
    } else if (act === "refillcolor") {
      // Every ordered spool of this colour: refill, or (when all already are) with spool.
      for (const id of d.ids.split(",")) this._call("set_refill", { id, refill: d.r === "1" }, this._t.errRefill);
    } else if (act === "bulk") {
      this._call("set_refill", { refill: d.r === "1" }, this._t.errRefill);
    } else if (act === "addrefill") {
      this._addRefill = !this._addRefill;
      try {
        localStorage.setItem("ams_filament_stock.refill", this._addRefill ? "1" : "0");
      } catch (e) {
        /* private mode: just not remembered */
      }
    } else if (act === "add") {
      const c = this._catalog[Number(d.i)];
      const key = c.code;
      const data = { fid: c.fid, type: c.type, hex: normHex(c.hex), color: c.name, count: 1, status: this._addStatus };
      if (this._refills) data.refill = this._addRefill;
      const price = parseFloat(String(this._priceFor(c.fid)).replace(",", "."));
      if (this._costs && price >= 0) data.price = price;
      this._call("add", data, this._t.errAdd, () => {
        this._added[key] = (this._added[key] || 0) + 1;
      });
    }
    this._render();
  }
}

// Visual editor: a plain ha-form with the card options.
const EDITOR_LABELS = {
  en: { view: "View", title: "Title", compact: "Compact (tiles only)", language: "Language", entity: "Entity",
        tiles: "Tiles", shelf: "Shelf", list: "List", auto: "Same as Home Assistant" },
  nl: { view: "Weergave", title: "Titel", compact: "Compact (alleen tegels)", language: "Taal", entity: "Entiteit",
        tiles: "Tegels", shelf: "Plank", list: "Lijst", auto: "Zelfde als Home Assistant" },
};

class FilamentStockCardEditor extends Base {
  setConfig(config) {
    this._config = { ...config };
    this._render();
  }

  set hass(h) {
    this._hass = h;
    this._render();
  }

  _render() {
    if (!this._hass || !this._config) return;
    const lang = String((this._hass.locale && this._hass.locale.language) || this._hass.language || "");
    const l = lang.startsWith("nl") ? EDITOR_LABELS.nl : EDITOR_LABELS.en;
    if (!this._form) {
      this._form = document.createElement("ha-form");
      this._form.addEventListener("value-changed", (e) => {
        const config = { ...e.detail.value };
        for (const k of ["language", "entity", "title"]) if (!config[k] || config[k] === "auto") delete config[k];
        if (!config.compact || (config.view || "tiles") !== "tiles") delete config.compact;
        this._config = config;
        this.dispatchEvent(new CustomEvent("config-changed", { detail: { config }, bubbles: true, composed: true }));
      });
      this.appendChild(this._form);
    }
    this._form.hass = this._hass;
    this._form.data = { view: "tiles", language: "auto", ...this._config };
    // Compact only does something for tiles; entity stays a YAML-only option.
    const tiles = (this._config.view || "tiles") === "tiles";
    this._form.schema = [
      { name: "view", selector: { select: { mode: "dropdown", options: VIEWS.map((v) => ({ value: v, label: l[v] })) } } },
      { name: "title", selector: { text: {} } },
      ...(tiles ? [{ name: "compact", selector: { boolean: {} } }] : []),
      { name: "language", selector: { select: { mode: "dropdown", options: [
        { value: "auto", label: l.auto }, { value: "en", label: "English" }, { value: "nl", label: "Nederlands" },
      ] } } },
    ];
    this._form.computeLabel = (item) => l[item.name] || item.name;
  }
}

if (typeof customElements !== "undefined" && !customElements.get("ams-filament-stock-card-editor")) {
  customElements.define("ams-filament-stock-card-editor", FilamentStockCardEditor);
}

if (typeof customElements !== "undefined" && !customElements.get("ams-filament-stock-card")) {
  customElements.define("ams-filament-stock-card", FilamentStockCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "ams-filament-stock-card",
    name: "Filament stock",
    description: "Filament spools per colour: sealed, open, in the AMS and on order.",
  });
}
