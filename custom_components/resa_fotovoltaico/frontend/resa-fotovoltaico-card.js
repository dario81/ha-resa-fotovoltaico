/* Card of the Resa Fotovoltaico integration: months and years of a photovoltaic system. */
const TEXT = {
  it: {
    name: "Resa Fotovoltaico", description: "Risparmio e pagamenti GSE, mese per mese",
    months: "Mesi", years: "Anni", money: "Euro", energy: "Energia",
    savings: "Risparmio", gse: "GSE", total: "Totale", home: "In casa", exported: "Immessa", produced: "Prodotta",
    month: "Mese", year: "Anno", worth: "Resa", previous: "Anno prima", than: "Sul", thanBefore: "Sull’anno prima", whole: "stessi mesi interi", like: "Le differenze contano solo i mesi interi presenti in entrambi gli anni.", balance: "Conguaglio previsto",
    selfConsumption: "Autoconsumo", selfSufficiency: "Autosufficienza",
    selfConsumptionHelp: "della produzione usata in casa", selfSufficiencyHelp: "dei consumi coperta dal sole",
    since: "da", estimate: "≈ Stima: diventa definitiva quando inserisci il conguaglio del GSE e le tariffe di quel periodo.",
    source: "Fonte: Gestore dei Mercati Energetici S.p.A.",
    missing: "Aggiungi prima l'integrazione Resa Fotovoltaico.", several: "Hai più impianti: scegline uno nelle impostazioni della scheda.",
    failed: "Non riesco a leggere i dati. Riprovo tra poco.", empty: "Non ci sono ancora dati.", loading: "Carico i dati…",
    title: "Titolo", entry: "Impianto", unit: "Mostra per primi", view: "Vista iniziale", table: "Mostra la tabella", before: "Anno precedente", after: "Anno successivo",
  },
  en: {
    name: "Resa Fotovoltaico", description: "Savings and GSE payments, month by month",
    months: "Months", years: "Years", money: "Euro", energy: "Energy",
    savings: "Savings", gse: "GSE", total: "Total", home: "At home", exported: "Exported", produced: "Produced",
    month: "Month", year: "Year", worth: "Yield", previous: "Year before", than: "vs", thanBefore: "vs year before", whole: "same whole months", like: "The differences only count the whole months that both years have.", balance: "Expected balance",
    selfConsumption: "Self-consumption", selfSufficiency: "Self-sufficiency",
    selfConsumptionHelp: "of the production used at home", selfSufficiencyHelp: "of the consumption covered by the sun",
    since: "from", estimate: "≈ Estimate: it becomes final when you enter the GSE balance and the tariffs of that period.",
    source: "Source: Gestore dei Mercati Energetici S.p.A.",
    missing: "Add the Resa Fotovoltaico integration first.", several: "You have several systems: choose one in the card settings.",
    failed: "The data cannot be read. Trying again soon.", empty: "There is no data yet.", loading: "Loading…",
    title: "Title", entry: "System", unit: "Show first", view: "Initial view", table: "Show the table", before: "Previous year", after: "Next year",
  },
};
const DOMAIN = "resa_fotovoltaico";
const RETRY = 60_000;
const REFRESH = 600_000;
const SIDE = 1080; // from this width the table sits beside the chart


export const language = (hass) => ((hass?.locale?.language || hass?.language || "en").startsWith("it") ? "it" : "en");

/** Clean steps for an axis that must reach a value. */
export const ticks = (top, count = 4) => {
  if (!(top > 0)) return [0, 1];
  const raw = top / count, power = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((n) => n * power).find((n) => n >= raw - 1e-9);
  return Array.from({ length: Math.ceil(top / step - 1e-9) + 1 }, (_, i) => +(i * step).toPrecision(12));
};

const COMPARED = ["produced", "not_bought", "exported", "total"];

/** How much a year changed from the one before, in each month: only whole months that both years have. */
export const changes = (report, year) => {
  const find = (y, number) => report.months.find((m) => m.year === y && m.month === number && m.whole);
  return Array.from({ length: 12 }, (_, i) => {
    const own = find(year, i + 1), last = find(year - 1, i + 1);
    if (!own || !last) return undefined;
    // Without the GSE in one of the two years, their totals are different things
    const same = (own.gse == null) === (last.gse == null);
    return Object.fromEntries(COMPARED.map((key) => [key, key === "total" && !same ? null : own[key] - last[key]]));
  });
};

const together = (list) => {
  const known = list.filter(Boolean);
  return known.length ? Object.fromEntries(COMPARED.map((key) => {
    const values = known.map((c) => c[key]).filter((v) => v != null);
    return [key, values.length ? values.reduce((a, b) => a + b, 0) : null];
  })) : undefined;
};

/** Rows to draw: the twelve months of a year, or all the years. */
export const model = (report, view, year) => {
  const settled = Object.fromEntries(report.years.map((y) => [y.year, y.settled]));
  const months = (n) => report.months.filter((m) => m.year === n);
  const row = (item, key, before) => ({
    ...item, key, before,
    guessed: item.gse != null && !settled[item.year],
  });
  const hasGse = report.years.some((y) => y.gse != null);
  if (view === "years") {
    return { hasGse, rows: report.years.map((y, i) => {
      // The first year may start late: it says so, and is not compared with the next one
      const from = months(y.year)[0]?.month ?? 1, past = report.years[i - 1];
      return { ...row(y, y.year, past && (months(past.year)[0]?.month ?? 1) === 1 ? past : undefined), from, change: together(changes(report, y.year)) };
    }), sum: null };
  }
  const before = months(year - 1), change = changes(report, year);
  const rows = Array.from({ length: 12 }, (_, i) => {
    const own = months(year).find((m) => m.month === i + 1), last = before.find((m) => m.month === i + 1);
    return own ? { ...row(own, i + 1, last), change: change[i] } : { key: i + 1, before: last, none: true };
  });
  const sum = report.years.find((y) => y.year === year);
  return { hasGse, rows, sum: sum && { ...row(sum, "sum", report.years.find((y) => y.year === year - 1)), change: together(change) } };
};

/** The two parts of a bar. */
export const parts = (row, unit) =>
  !row || row.none ? [0, 0] : unit === "energy" ? [row.not_bought, row.exported] : [row.savings, row.gse || 0];

const STYLE = `
:host{display:block;height:100%;--home:#257de0;--grid:#f47230}
:host([dark]){--home:#338ced;--grid:#e76624}
ha-card{height:100%;box-sizing:border-box;overflow:hidden;display:flex;flex-direction:column;color:var(--primary-text-color);font-size:14px;line-height:20px}
.in{padding:16px;display:flex;flex-direction:column;gap:16px;min-height:0;overflow:auto}
.row{display:flex;flex-wrap:wrap;align-items:center;gap:8px}
h2{font-size:20px;line-height:28px;font-weight:500;margin:0;flex:1 1 auto}
button{font:inherit;color:inherit;border:0;background:none;cursor:pointer;min-height:40px;padding:0 14px;border-radius:20px;-webkit-tap-highlight-color:transparent}
button:focus-visible{outline:2px solid var(--primary-color);outline-offset:2px}
button[disabled]{opacity:.3;cursor:default}
.seg{display:inline-flex;border-radius:20px;background:rgba(127,127,127,.15)}
.seg button[aria-pressed=true]{background:rgba(127,127,127,.32);font-weight:600}
.step{display:inline-flex;align-items:center}.step b{min-width:44px;text-align:center;font-size:16px;font-weight:600}
.step button{width:40px;padding:0;font-size:22px}
.soft{color:var(--secondary-text-color)}
.kpi{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:12px 20px;align-items:start}
.kpi>div{min-width:0}.kpi .v{font-size:22px;line-height:28px;font-weight:600;white-space:nowrap}.kpi .first .v{font-size:34px;line-height:36px}.v small{font-size:18px}
.kpi .d{font-size:12px;line-height:16px;color:var(--secondary-text-color)}
.key{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:6px}.key.a{background:var(--home)}.key.b{background:var(--grid)}
.key.p{height:0;border-top:2px solid var(--secondary-text-color);border-radius:0;width:14px;vertical-align:4px}
.legend{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:12px;line-height:16px;color:var(--secondary-text-color);margin-bottom:8px}
.plot{position:relative;flex:none}.plot svg{display:block;width:100%;height:100%}
.plot text{fill:var(--secondary-text-color);font-size:12px}
.grid{stroke:var(--divider-color);stroke-width:1}.a{fill:var(--home)}.b{fill:var(--grid)}.past{stroke:var(--secondary-text-color);stroke-width:2}
.hit{fill:transparent;cursor:pointer}.hit:hover,.hit.on{fill:rgba(127,127,127,.15)}
.tip{position:absolute;top:0;z-index:1;pointer-events:none;min-width:150px;max-width:220px;padding:8px 12px;border-radius:8px;font-size:13px;line-height:18px;background:var(--card-background-color,var(--ha-card-background,#fff));background-color:var(--primary-background-color);border:1px solid var(--divider-color);box-shadow:0 2px 10px #0006}
.tip div{display:flex;justify-content:space-between;gap:12px;white-space:nowrap}.tip b{font-weight:600}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
th{font-weight:500;font-size:12px;color:var(--secondary-text-color);text-align:right;padding:6px 0 6px 8px;white-space:nowrap}
td{text-align:right;padding:6px 0 6px 8px;border-top:1px solid var(--divider-color);white-space:nowrap}
th:first-child,td:first-child{text-align:left;padding-left:0}tr.sum td{font-weight:600}tr.no td{color:var(--secondary-text-color)}
tr[data-year]{cursor:pointer}.more{color:#4c9f63}.less{color:#d9695c}
.note{font-size:12px;line-height:16px;color:var(--secondary-text-color)}
.wide .in{padding:20px}
.two{display:grid;gap:28px;align-items:start}.two>div{display:flex;flex-direction:column;gap:16px;min-width:0}
.narrow .off{display:none}.narrow .kpi{grid-template-columns:1fr 1fr}.narrow .kpi .first{grid-column:1/-1}
`;
const escape = (text) => String(text).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

// Lets the functions above be tested without a browser
const Base = globalThis.HTMLElement ?? class {};

export class ResaFotovoltaicoCard extends Base {
  static getStubConfig() {
    return {};
  }

  static getConfigForm() {
    const lang = globalThis.document?.documentElement?.lang?.startsWith("it") ? "it" : "en", t = TEXT[lang];
    const select = (name, options) => ({ name, selector: { select: { mode: "dropdown", options: options.map((value) => ({ value, label: t[value] })) } } });
    return {
      schema: [
        { name: "title", selector: { text: {} } },
        { name: "entry", selector: { config_entry: { integration: DOMAIN } } },
        select("view", ["months", "years"]),
        select("unit", ["money", "energy"]),
        { name: "table", default: true, selector: { boolean: {} } },
      ],
      computeLabel: (field) => t[field.name],
    };
  }

  setConfig(config) {
    for (const [name, allowed] of [["view", ["months", "years"]], ["unit", ["money", "energy"]]]) {
      if (config[name] !== undefined && !allowed.includes(config[name])) throw new Error(`${name}: ${allowed.join(", ")}`);
    }
    if (config.entry !== this._config?.entry) this._report = this._at = undefined;
    this._config = config;
    this._view = config.view ?? "months";
    this._unit = config.unit ?? "money";
    if (!this.shadowRoot) {
      const root = this.attachShadow({ mode: "open" });
      root.addEventListener("click", (event) => this._click(event));
      root.addEventListener("pointermove", (event) => event.pointerType === "mouse" && this._point(event));
      root.addEventListener("pointerleave", () => this._tip(null), true);
    }
    this._draw();
  }

  set hass(hass) {
    const old = this._hass;
    this._hass = hass;
    this.toggleAttribute("dark", Boolean(hass.themes?.darkMode));
    if (old && language(old) !== language(hass)) this._draw();
    this._load();
  }

  getCardSize() {
    return this._config?.table === false ? 6 : 12;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: "auto" };
  }

  connectedCallback() {
    this._watch = new ResizeObserver(([entry]) => {
      const width = Math.round(entry.contentRect.width);
      if (width && width !== this._width) {
        this._width = width;
        this._draw();
      }
    });
    this._watch.observe(this);
    this._timer = setInterval(() => this._load(), RETRY);
    if (this._hass) this._load();
  }

  disconnectedCallback() {
    this._watch?.disconnect();
    clearInterval(this._timer);
  }

  get _text() {
    return TEXT[language(this._hass)];
  }

  async _load() {
    const now = Date.now();
    if (this._busy || !this._config || !this.isConnected || now - (this._at ?? 0) < (this._report ? REFRESH : RETRY)) return;
    this._busy = true;
    this._at = now;
    const { entry } = this._config;
    try {
      const answer = await this._hass.callWS({
        type: "call_service", domain: DOMAIN, service: "get_report", return_response: true,
        service_data: entry ? { config_entry_id: entry } : {},
      });
      if (entry !== this._config.entry) return;
      this._report = answer.response;
      this._error = undefined;
      this._year ??= this._report.years.at(-1)?.year;
    } catch (error) {
      this._error = error?.translation_key === "choose_entry" ? "several" : error?.code === "not_found" || error?.translation_key === "no_entry" ? "missing" : "failed";
    } finally {
      this._busy = false;
    }
    this._draw();
  }

  _number(value, digits, style = {}) {
    const { locale } = this._hass;
    const language = { comma_decimal: ["en-US"], decimal_comma: ["de"], space_comma: ["fr"], quote_decimal: ["de-CH"] }[locale?.number_format] ?? locale?.language ?? "it";
    return new Intl.NumberFormat(language, { minimumFractionDigits: digits, maximumFractionDigits: digits, ...style, useGrouping: locale?.number_format === "none" ? false : "always" }).format(value);
  }

  _euro(value, digits = 2) {
    return value == null ? "–" : this._number(value, digits, { style: "currency", currency: "EUR" });
  }

  _kwh(value, digits = 0) {
    return value == null ? "–" : `${this._number(value, digits)} kWh`;
  }

  /** A difference with its sign. More is better, except for the exported energy, which has no colour. */
  _change(value, key, unit = "") {
    if (value == null) return "–";
    const style = { signDisplay: "exceptZero", ...(key === "total" && { style: "currency", currency: "EUR" }) };
    const rounded = Math.round(value), css = key === "exported" || !rounded ? "" : rounded > 0 ? "more" : "less";
    return `<span class="${css}">${this._number(rounded || 0, 0, style)}${unit}</span>`;
  }

  _month(number, style = "long", alone = true) {
    const name = new Intl.DateTimeFormat(language(this._hass), { month: style, timeZone: "UTC" }).format(Date.UTC(2024, number - 1, 1));
    return alone ? name[0].toUpperCase() + name.slice(1) : name;
  }

  _draw() {
    const root = this.shadowRoot;
    if (!root || !this._hass) return;
    const t = this._text, { title, table } = this._config, report = this._report;
    const scroll = root.querySelector(".in")?.scrollTop;
    const focus = root.activeElement?.dataset.do;
    let body;
    if (!report || !report.years.length) {
      body = `<h2>${escape(title ?? t.name)}</h2><div class="soft" role="status">${t[report ? "empty" : this._error ?? "loading"]}</div>`;
    } else {
      const data = (this._data = model(report, this._view, this._year));
      const head = this._header(t, title, report), top = this._summary(t, report, data), notes = this._notes(t, report, data);
      const side = table !== false && this._width >= SIDE ? Math.round((this._width - 70) * 0.46) : 0;
      body = side
        ? `${head}<div class="two" style="grid-template-columns:${side}px minmax(0,1fr)"><div>${top}${this._chart(t, data, side, 264)}${notes}</div><div>${this._table(t, data)}</div></div>`
        : head + top + this._chart(t, data) + (table === false ? "" : this._table(t, data)) + notes;
    }
    root.innerHTML = `<style>${STYLE}</style><ha-card class="${(this._width ?? 400) < 640 ? "narrow" : "wide"}"><div class="in">${body}</div></ha-card>`;
    if (scroll) root.querySelector(".in").scrollTop = scroll;
    if (focus) root.querySelector(`[data-do="${focus}"]`)?.focus();
  }

  _header(t, title, report) {
    const segment = (name, options, current) =>
      `<div class="seg" role="group">${options.map((o) => `<button data-do="${name}:${o}" aria-pressed="${o === current}">${t[o]}</button>`).join("")}</div>`;
    const years = report.years.map((y) => y.year);
    const step = this._view === "years" ? "" :
      `<div class="step"><button data-do="step:-1" aria-label="${t.before}" ${years.includes(this._year - 1) ? "" : "disabled"}>‹</button><b aria-live="polite">${this._year}</b><button data-do="step:1" aria-label="${t.after}" ${years.includes(this._year + 1) ? "" : "disabled"}>›</button></div>`;
    const heading = title === "" ? "" : `<h2>${escape(title ?? t.name)}</h2>`;
    return `<div class="row">${heading}${step}<div class="row">${segment("view", ["months", "years"], this._view)}${segment("unit", ["money", "energy"], this._unit)}</div></div>`;
  }

  _summary(t, report, { hasGse, sum }) {
    const all = this._view === "years";
    const add = (name) => report.years.reduce((total, y) => total + (y[name] || 0), 0);
    const item = all ? Object.fromEntries(["savings", "gse", "total", "not_bought", "exported", "produced"].map((n) => [n, add(n)])) : sum;
    if (!item) return "";
    const box = (label, value, note = "", first = "") => `<div class="${first}"><div class="soft">${label}</div><div class="v">${value}</div><div class="d">${note}</div></div>`;
    const about = (!all && sum.guessed) || (all && report.years.some((y) => !y.settled && y.gse != null)) ? "≈ " : "";
    const when = all ? `${report.years[0].year}–${report.years.at(-1).year}` : this._year;
    const boxes = [];
    const than = (key, unit) => (!all && sum.change?.[key] != null ? `${this._change(sum.change[key], key, unit)} ${t.than.toLowerCase()} ${this._year - 1}, ${t.whole}` : "");
    if (this._unit === "energy") {
      boxes.push(box(`${t.produced} ${when}`, `${this._number(item.produced, 0)} <small>kWh</small>`, than("produced", " kWh"), "first"));
      boxes.push(box(`<i class="key a"></i>${t.home}`, this._kwh(item.not_bought)), box(`<i class="key b"></i>${t.exported}`, this._kwh(item.exported)));
    } else {
      boxes.push(box(`${t.worth} ${when}`, (hasGse ? about : "") + this._euro(item.total, 0), than("total"), "first"));
      if (hasGse) boxes.push(box(`<i class="key a"></i>${t.savings}`, this._euro(item.savings, 0)), box(`<i class="key b"></i>${t.gse}`, about + this._euro(item.gse, 0)));
      if (!all && sum.guessed && sum.advances != null) boxes.push(box(t.balance, `≈ ${this._euro(sum.gse_estimate - sum.advances, 0)}`));
    }
    if (!all && sum.self_consumption != null) boxes.push(box(t.selfConsumption, `${this._number(sum.self_consumption * 100, 0)}%`, t.selfConsumptionHelp));
    if (!all && sum.self_sufficiency != null) boxes.push(box(t.selfSufficiency, `${this._number(sum.self_sufficiency * 100, 0)}%`, t.selfSufficiencyHelp));
    return `<div class="kpi">${boxes.join("")}</div>`;
  }

  _chart(t, { rows, hasGse }, side = 0, height = 210) {
    const width = side || Math.max(240, (this._width ?? 400) - ((this._width ?? 400) < 640 ? 34 : 42)), left = 44, bottom = 22, top = 8;
    const energy = this._unit === "energy", two = energy || hasGse, past = this._view === "months" && rows.some((r) => r.before);
    const size = (row) => parts(row, this._unit).reduce((a, b) => a + Math.max(0, b), 0);
    const steps = ticks(Math.max(...rows.map((r) => Math.max(size(r), past && r.before ? size(r.before) : 0))));
    const y = (value) => height - bottom - (value / steps.at(-1)) * (height - bottom - top);
    const band = (width - left) / rows.length, bar = Math.min(24, band * 0.6);
    const grid = steps.map((s) => `<line class="grid" x1="${left}" x2="${width}" y1="${y(s)}" y2="${y(s)}"/><text x="${left - 8}" y="${y(s) + 4}" text-anchor="end">${this._number(s, Number.isInteger(s) ? 0 : 1)}</text>`).join("");
    const column = (x, from, to, kind, cap) => {
      const h = from - to, r = cap ? Math.min(4, h) : 0;
      return h < 0.5 ? "" : `<path class="${kind}" d="M${x} ${from}V${to + r}Q${x} ${to} ${x + r} ${to}H${x + bar - r}Q${x + bar} ${to} ${x + bar} ${to + r}V${from}Z"/>`;
    };
    const short = band < 34;
    const marks = rows.map((row, i) => {
      const x = left + band * i + (band - bar) / 2, [a, b] = parts(row, this._unit).map((v) => Math.max(0, v));
      const label = this._view === "years" ? row.key : short ? this._month(row.key, "narrow") : this._month(row.key, "short");
      const gap = b > 0 && a > 0 ? 2 : 0;
      const old = past && row.before ? size(row.before) : null;
      return column(x, y(0), y(a), "a", !(b > 0)) + column(x, y(a) - gap, Math.min(y(a) - gap, y(a + b)), "b", true) +
        (old ? `<line class="past" x1="${x - 4}" x2="${x + bar + 4}" y1="${y(old)}" y2="${y(old)}"/>` : "") +
        `<text x="${x + bar / 2}" y="${height - 5}" text-anchor="middle">${label}</text>` +
        (row.none && !old ? "" : `<rect class="hit" data-i="${i}" x="${left + band * i}" y="0" width="${band}" height="${height}" rx="6"/>`);
    }).join("");
    const legend = [
      two && `<span><i class="key a"></i>${energy ? t.home : t.savings}</span>`,
      two && `<span><i class="key b"></i>${energy ? t.exported : t.gse}</span>`,
      past && `<span><i class="key p"></i>${this._year - 1}</span>`,
    ].filter(Boolean).join("");
    const unit = energy ? "kWh" : "€";
    this._geometry = { left, band, width };
    return `<div><div class="legend">${legend}<span>${unit}</span></div><div class="plot" style="height:${height}px"><svg viewBox="0 0 ${width} ${height}" preserveAspectRatio="none" aria-hidden="true">${grid}${marks}</svg><div class="tip" hidden></div></div></div>`;
  }

  _table(t, { rows, sum, hasGse }) {
    const years = this._view === "years", energy = this._unit === "energy";
    const narrow = (this._width ?? 400) < 640, compared = rows.some((r) => r.change);
    const than = years ? (narrow ? t.previous : t.thanBefore) : `${t.than} ${this._year - 1}`;
    // The energy has no euros; the euros show the energy too where there is room. Each difference follows its column
    const columns = (energy
      ? [["produced", "kwh"], ["produced", "change"], ["not_bought", "kwh", "home"], ["not_bought", "change", , "off"], ["exported", "kwh"], ["exported", "change", , "off"]]
      : [["produced", "kwh", , "off"], ["not_bought", "kwh", "home", "off"], ["exported", "kwh", , "off"], ["savings", "euro"],
        ...(hasGse ? [["gse", "euro"], ["total", "euro"]] : []), ["total", "change", , hasGse ? "off" : ""]]
    ).filter(([, kind]) => kind !== "change" || compared)
      .map(([key, kind, label, css = ""]) => ({ key, kind, css, label: kind === "change" ? than : t[label ?? key] + (kind === "kwh" && !narrow ? " (kWh)" : "") }));
    const cell = (row, c) => {
      if (c.kind === "change") return `<td class="${c.css}">${this._change(row.change?.[c.key], c.key)}</td>`;
      const about = row.guessed && (c.key === "gse" || c.key === "total") ? "≈ " : "";
      return `<td class="${c.css}">${row.none ? "–" : about + (c.kind === "kwh" ? this._number(row[c.key], 0) : this._euro(row[c.key]))}</td>`;
    };
    const line = (row, name, css = "", more = "") => `<tr class="${css}${row.none ? " no" : ""}"${more}><td>${name}</td>${columns.map((c) => cell(row, c)).join("")}</tr>`;
    const body = years
      ? [...rows].reverse().map((r) => line(r, r.from > 1 ? `${r.key} <span class="soft">${t.since} ${this._month(r.from, "short", false)}</span>` : r.key, "", ` data-year="${r.key}"`)).join("")
      : rows.map((r) => line(r, this._month(r.key))).join("") + (sum ? line(sum, t.total, "sum") : "");
    return `<table><thead><tr><th>${years ? t.year : t.month}</th>${columns.map((c) => `<th class="${c.css}">${c.label}</th>`).join("")}</tr></thead><tbody>${body}</tbody></table>`;
  }

  _notes(t, report, { rows, hasGse }) {
    const notes = [];
    if (hasGse && this._unit === "money" && rows.some((r) => r.guessed || r.estimated)) notes.push(t.estimate);
    if (this._view === "years" && this._config.table !== false && rows.some((r) => r.change)) notes.push(t.like);
    if (report.uses_gme) notes.push(t.source);
    return notes.length ? `<div class="note">${notes.join("<br>")}</div>` : "";
  }

  _tip(index) {
    const tip = this.shadowRoot?.querySelector(".tip");
    if (!tip || this._shown === index && !tip.hidden) return;
    this._shown = index;
    for (const hit of this.shadowRoot.querySelectorAll(".hit")) hit.classList.toggle("on", hit.dataset.i === String(index));
    tip.hidden = index == null;
    if (index == null) return;
    const t = this._text, row = this._data.rows[index], { left, band, width } = this._geometry;
    const energy = this._unit === "energy", show = (v) => (energy ? this._kwh(v, 1) : this._euro(v)), about = row.guessed && !energy ? "≈ " : "";
    const whole = (r) => (energy ? r.produced : r.total);
    const names = energy ? [t.home, t.exported] : [t.savings, t.gse], [a, b] = parts(row, this._unit);
    const name = this._view === "years" ? row.key : `${this._month(row.key)} ${this._year}`;
    const lines = row.none ? [] : [
      `<div><span><i class="key a"></i>${names[0]}</span><b>${show(a)}</b></div>`,
      ...(energy || this._data.hasGse ? [`<div><span><i class="key b"></i>${names[1]}</span><b>${about}${show(b)}</b></div>`, `<div><span>${energy ? t.produced : t.total}</span><b>${about}${show(whole(row))}</b></div>`] : []),
    ];
    if (row.before) lines.push(`<div class="soft"><span>${t.previous}</span><span>${show(whole(row.before))}</span></div>`);
    tip.innerHTML = `<b>${name}</b>${lines.join("")}`;
    const centre = left + band * (index + 0.5), wide = tip.offsetWidth, side = band / 2 + 8;
    tip.style.left = `${centre + side + wide <= width ? centre + side : Math.max(0, centre - side - wide)}px`;
  }

  _point(event) {
    const hit = event.composedPath()[0];
    this._tip(hit?.dataset?.i === undefined ? null : +hit.dataset.i);
  }

  _click(event) {
    const target = event.composedPath()[0];
    if (target?.dataset?.i !== undefined) {
      if (event.pointerType !== "mouse" && this._shown === +target.dataset.i) this._tip(null);
      else this._tip(+target.dataset.i);
      return;
    }
    const button = target?.closest?.("[data-do]"), line = target?.closest?.("[data-year]");
    if (button) {
      const [what, value] = button.dataset.do.split(":");
      if (what === "step") this._year += +value;
      else this[`_${what}`] = value;
    } else if (line) {
      this._view = "months";
      this._year = +line.dataset.year;
    } else {
      this._tip(null);
      return;
    }
    this._shown = undefined;
    this._draw();
  }
}

if (globalThis.customElements && !customElements.get("resa-fotovoltaico-card")) {
  customElements.define("resa-fotovoltaico-card", ResaFotovoltaicoCard);
  const lang = navigator.language?.startsWith("it") ? "it" : "en";
  (window.customCards ??= []).push({
    type: "resa-fotovoltaico-card", name: TEXT[lang].name, description: TEXT[lang].description, preview: true,
    documentationURL: "https://github.com/dario81/ha-resa-fotovoltaico",
  });
}
