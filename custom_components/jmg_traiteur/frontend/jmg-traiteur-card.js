/*
 * JMG Traiteur – carte de tableau de bord des repas du midi.
 * Chargée automatiquement par l'intégration jmg_traiteur (aucune ressource à ajouter).
 *
 *   custom:jmg-menu-card   Repas du jour (ou le prochain), jours suivants et montant à payer
 */

const CARDS_VERSION = "0.1.2";

// Home Assistant remplace le registre des éléments (window.customElements) à son démarrage.
// Une carte déclarée avant ce moment lui reste inconnue (« Erreur de configuration »).
await customElements.whenDefined("home-assistant");

const DEFAULT_ENTITY = "sensor.jmg_traiteur_menus";

/* ------------------------------------------------------------------ outils */

const esc = (v) =>
  String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

const lang = (hass) => hass?.locale?.language || hass?.language || "fr";

function tz(hass) {
  // Respecte le réglage « fuseau du serveur / du navigateur » de l'utilisateur
  const choice = hass?.locale?.time_zone;
  if (choice === "local" || choice === "browser") return undefined;
  return hass?.config?.time_zone || undefined;
}

/* Date du jour (AAAA-MM-JJ) et heure, dans le fuseau de Home Assistant */
function nowParts(hass, now) {
  const p = Object.fromEntries(
    new Intl.DateTimeFormat("en", { timeZone: tz(hass), year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", hourCycle: "h23" })
      .formatToParts(now)
      .map((x) => [x.type, x.value])
  );
  return { day: `${p.year}-${p.month}-${p.day}`, hour: Number(p.hour) };
}

/* Les clés de date sont des jours civils : on les formate en UTC pour ne pas décaler d'un jour */
const civil = (key) => new Date(`${key}T12:00:00Z`);
const fmtDay = (hass, key, opts) => new Intl.DateTimeFormat(lang(hass), { timeZone: "UTC", ...opts }).format(civil(key));
const addDays = (key, n) => {
  const d = civil(key);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
};
const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);

function relDay(hass, key, today) {
  if (key === today) return "Aujourd'hui";
  if (key === addDays(today, 1)) return "Demain";
  return cap(fmtDay(hass, key, { weekday: "long" }));
}

const kcal = (hass, n) => `${new Intl.NumberFormat(lang(hass)).format(n)} kcal`;
const euros = (hass, n) => new Intl.NumberFormat(lang(hass), { style: "currency", currency: "EUR" }).format(n);

/* Icône devinée d'après le nom du plat (le site ne dit pas si c'est une entrée ou un dessert) */
const KINDS = [
  ["mdi:cupcake", /(cookie|p[aâ]tisserie|g[aâ]teau|tarte|compote|mousse|cr[eè]me|flan|fruit|pomme cuite|banane|orange|cl[eé]mentine|poire|kiwi|madeleine|brownie|cake|beignet|[eé]clair|chou|b[uû]che|glace|riz au lait|semoule au lait|liégeois|crumble|clafoutis|far |moelleux|muffin|sabl[eé])/i],
  ["mdi:cheese", /(yaourt|yogourt|fromage|camembert|emmental|comt[eé]|brie|petit suisse|faisselle|laitage|coulommiers|tomme|bleu|ch[eè]vre|gouda|edam|kiri|vache qui rit)/i],
  ["mdi:leaf", /(salade|carotte|betterave|concombre|tomate|crudit|taboul|c[eé]leri|radis|chou rouge|melon|pamplemousse|avocat|oeuf|œuf|p[aâ]t[eé] |terrine|rillette|saucisson|jambon cru|velout[eé]|soupe|potage|macédoine|piémontaise|museau|surimi|harengs?|sardine|thon)/i],
  ["mdi:grain", /(pomme(s)? (de terre|boulang|vapeur|sautée|frites|noisette|dauphine)|frites|pur[eé]e|riz|p[aâ]tes|coquillettes|torsades|penne|spaghetti|semoule|bl[eé]|quinoa|lentilles|haricots|petits pois|flageolets|gratin|l[eé]gumes|ratatouille|[eé]pinards|brocolis|courgettes|carottes vichy|potatoes|polenta|boulgour)/i],
];
const iconFor = (dish, i) => KINDS.find(([, re]) => re.test(dish))?.[0] || (i === 0 ? "mdi:leaf" : "mdi:food-drumstick");

/* ------------------------------------------------------------------ styles */

const STYLES = `
  :host {
    --jmg-accent: var(--jmg-accent-color, #2e8b6e);
    --jmg-warm: #f2a33a;
    --jmg-text: var(--primary-text-color);
    --jmg-muted: var(--secondary-text-color);
    --jmg-surface: color-mix(in srgb, var(--primary-text-color) 5%, transparent);
    --jmg-surface-2: color-mix(in srgb, var(--primary-text-color) 9%, transparent);
    --jmg-line: var(--divider-color, color-mix(in srgb, var(--primary-text-color) 12%, transparent));
    display: block;
  }
  ha-card { overflow: hidden; container-type: inline-size; }
  .clickable { cursor: pointer; }
  .clickable:focus-visible, .day:focus-visible, .btn:focus-visible { outline: 2px solid var(--jmg-accent); outline-offset: -2px; }
  .eyebrow { font-size: 11px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: var(--jmg-muted); }
  .tabular { font-variant-numeric: tabular-nums; }
  .empty { padding: 24px 16px; text-align: center; color: var(--jmg-muted); }
  .pill {
    display: inline-flex; align-items: center; gap: 4px; white-space: nowrap;
    font-size: 11px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase;
    padding: 3px 9px; border-radius: 999px;
  }

  /* -------- en-tête « assiette du jour » */
  .hero { position: relative; color: #fff; padding: 16px 16px 18px; overflow: hidden;
    background: linear-gradient(145deg, #12392f 0%, #1d5c4a 55%, color-mix(in srgb, var(--jmg-accent) 85%, #1d5c4a) 120%); }
  .hero .deco { position: absolute; right: -40px; top: 34px; width: 190px; height: 190px; opacity: .09; pointer-events: none; }
  .hero > *:not(.deco) { position: relative; }
  .top { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
  .top .pill { background: rgba(255,255,255,.16); color: #fff; }
  .top .pill.kcal { background: var(--jmg-warm); color: #2a1700; }
  .when { margin-top: 10px; }
  .when h2 { margin: 0; font-size: 26px; line-height: 1.1; font-weight: 800; letter-spacing: -.01em; }
  .when .date { font-size: 14px; opacity: .82; margin-top: 3px; }
  .dishes { list-style: none; margin: 14px 0 0; padding: 0; display: grid; gap: 8px; }
  .dishes li { display: flex; align-items: center; gap: 10px; background: rgba(255,255,255,.1); border-radius: 12px; padding: 9px 12px; }
  .dishes ha-icon { --mdc-icon-size: 20px; flex: none; width: 34px; height: 34px; border-radius: 50%;
    display: inline-flex; align-items: center; justify-content: center; background: rgba(255,255,255,.14); color: #ffd79a; }
  .dishes span { font-size: 16px; font-weight: 600; line-height: 1.25; overflow-wrap: anywhere; }
  .dishes span::first-letter { text-transform: uppercase; }
  .none { margin-top: 14px; padding: 14px; border-radius: 12px; border: 1px dashed rgba(255,255,255,.35); font-size: 15px; }
  .none small { display: block; opacity: .8; margin-top: 4px; font-size: 13px; }

  /* -------- bandeau des jours */
  .strip-wrap { padding: 12px 0 4px; }
  .strip-wrap .eyebrow { padding: 0 16px; }
  .strip { display: flex; gap: 6px; overflow-x: auto; padding: 8px 16px 10px; scrollbar-width: thin; scroll-snap-type: x proximity; scroll-padding-inline: 16px; }
  .day { flex: 0 0 auto; min-width: 48px; scroll-snap-align: start; font: inherit; color: var(--jmg-text); cursor: pointer;
    display: grid; justify-items: center; gap: 2px; padding: 8px 6px 7px; border-radius: 14px;
    background: var(--jmg-surface); border: 1px solid transparent; }
  .day:hover { background: var(--jmg-surface-2); }
  .day .wd { font-size: 11px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; color: var(--jmg-muted); }
  .day .n { font-size: 19px; font-weight: 800; line-height: 1.1; }
  .day i { width: 7px; height: 7px; border-radius: 50%; background: var(--jmg-line); }
  .day.on i { background: var(--jmg-accent); }
  .day.today .wd { color: var(--jmg-accent); }
  .day.sel { background: var(--jmg-accent); color: #fff; }
  .day.sel .wd { color: rgba(255,255,255,.85); }
  .day.sel i { background: #fff; }
  .day.off .n { color: var(--jmg-muted); }
  .day.sel.off .n { color: #fff; }

  .list { display: none; padding: 6px 10px 8px; }
  .row { display: grid; grid-template-columns: 46px 1fr auto; align-items: center; gap: 10px; width: 100%; text-align: left;
    font: inherit; color: var(--jmg-text); background: none; border: 0; border-radius: 12px; padding: 7px 8px; cursor: pointer; }
  .row:hover { background: var(--jmg-surface); }
  .row:focus-visible { outline: 2px solid var(--jmg-accent); outline-offset: -2px; }
  .row .d { display: grid; justify-items: center; line-height: 1.1; }
  .row .d small { font-size: 10px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; color: var(--jmg-muted); }
  .row .d b { font-size: 17px; }
  .row .t { min-width: 0; font-size: 13px; color: var(--jmg-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .row .t b { display: block; font-size: 14px; color: var(--jmg-text); font-weight: 600; overflow: hidden; text-overflow: ellipsis; }
  .row .k { font-size: 12px; color: var(--jmg-muted); white-space: nowrap; }
  .row.sel { background: color-mix(in srgb, var(--jmg-accent) 16%, transparent); }
  .row.sel .d small, .row.today .d small { color: var(--jmg-accent); }
  .row.off .t b { color: var(--jmg-muted); font-weight: 400; font-style: italic; }

  /* -------- paiement */
  .pay { display: flex; align-items: center; gap: 12px; margin: 6px 16px 14px; padding: 10px 12px; border-radius: 12px; background: var(--jmg-surface); }
  .pay ha-icon { --mdc-icon-size: 22px; flex: none; color: var(--jmg-accent); }
  .pay.due ha-icon { color: var(--jmg-warm); }
  .pay .grow { flex: 1; min-width: 0; }
  .pay .lbl { font-size: 14px; color: var(--jmg-text); font-weight: 600; }
  .pay .sub { font-size: 12px; color: var(--jmg-muted); }
  .pay .amt { font-size: 20px; font-weight: 800; color: var(--jmg-text); white-space: nowrap; }
  .updated { text-align: right; font-size: 11px; color: var(--jmg-muted); padding: 0 16px 10px; }

  /* -------- affichage simple */
  .compact { display: flex; align-items: center; gap: 12px; padding: 12px 14px; }
  .compact .ic { flex: none; width: 42px; height: 42px; border-radius: 12px; display: inline-flex; align-items: center; justify-content: center;
    background: color-mix(in srgb, var(--jmg-accent) 16%, transparent); color: var(--jmg-accent); --mdc-icon-size: 24px; }
  .compact .grow { flex: 1; min-width: 0; }
  .compact .ttl { font-weight: 800; color: var(--jmg-text); }
  .compact .meta { font-size: 13px; color: var(--jmg-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .compact .right { flex: none; text-align: right; }
  .compact .big { font-size: 15px; font-weight: 800; color: var(--jmg-text); white-space: nowrap; }
  .compact .big.due { color: var(--jmg-warm); }

  .fold { display: flex; align-items: center; gap: 12px; padding: 12px 14px 4px; }
  .fold .ic { flex: none; width: 36px; height: 36px; border-radius: 10px; display: inline-flex; align-items: center; justify-content: center;
    background: color-mix(in srgb, var(--jmg-accent) 16%, transparent); color: var(--jmg-accent); --mdc-icon-size: 20px; }
  .fold .grow { flex: 1; min-width: 0; }
  .fold .ttl { font-weight: 800; color: var(--jmg-text); }
  .fold .due { font-size: 14px; font-weight: 800; color: var(--jmg-warm); white-space: nowrap; }
  .fold .chev { color: var(--jmg-muted); --mdc-icon-size: 20px; }
  .fold + .strip { padding-top: 10px; padding-bottom: 14px; }

  @container (min-width: 520px) {
    .body { display: grid; grid-template-columns: 1.25fr 1fr; }
    .hero { padding: 20px 22px 22px; }
    .when h2 { font-size: 30px; }
    .side { display: flex; flex-direction: column; justify-content: space-between; min-width: 0; }
    .side .strip { display: none; }
    .side .list { display: block; }
  }
`;

const DECO = `<svg class="deco" viewBox="0 0 100 100" aria-hidden="true">
  <circle cx="50" cy="50" r="34" fill="none" stroke="#fff" stroke-width="5"/>
  <circle cx="50" cy="50" r="24" fill="none" stroke="#fff" stroke-width="2"/>
  <path d="M6 12v24M12 12v24M18 12v24M6 34h12v6c0 3-3 4-4 4v46h-4V44c-1 0-4-1-4-4z" fill="#fff"/>
  <path d="M94 90V12c-7 4-10 16-10 30 0 9 3 14 6 15v33z" fill="#fff"/>
</svg>`;

/* ------------------------------------------------------------------ carte */

class JmgMenuCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
  }

  static getStubConfig() {
    return { entity: DEFAULT_ENTITY };
  }

  static getConfigElement() {
    return document.createElement("jmg-menu-card-editor");
  }

  setConfig(config) {
    if (!config) throw new Error("Configuration invalide");
    this._config = {
      entity: DEFAULT_ENTITY,
      affichage: "complet",
      on_click: "deplier",
      bascule: 14,
      jours: 10,
      calories: true,
      paiement: true,
      ...config,
    };
    this._expanded = this._config.affichage === "complet";
    this._sel = undefined;
    this._render();
  }

  /* Les autres capteurs ont le même préfixe que celui des menus (ex. sensor.jmg_traiteur_) */
  _id(suffix) {
    return this._config.entity.replace(/_menus$/, `_${suffix}`);
  }

  set hass(hass) {
    this._hass = hass;
    const ids = [this._config?.entity, this._id("repas_a_payer"), this._id("montant_a_payer")];
    const sig = [...ids.map((id) => hass.states[id]), hass.locale];
    if (this._sig && sig.every((v, i) => v === this._sig[i])) return;
    this._sig = sig;
    this._render();
  }

  connectedCallback() {
    // Passage de midi / minuit : vérification chaque minute
    this._timer = setInterval(() => this._render(), 60000);
    this._render();
  }

  disconnectedCallback() {
    clearInterval(this._timer);
  }

  getCardSize() {
    if (this._expanded) return 7;
    return this._config.affichage === "jours" ? 2 : 1;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  /* Jours connus (à partir d'aujourd'hui) et jour mis en avant */
  _days(today) {
    const attrs = this._hass.states[this._config.entity]?.attributes || {};
    return Object.keys(attrs)
      .filter((k) => /^\d{4}-\d\d-\d\d$/.test(k) && k >= today)
      .sort()
      .map((key) => ({ key, ...attrs[key], plats: attrs[key]?.plats || [] }))
      .map((d) => ({ ...d, commande: d.commande ?? d.plats.length > 0 }));
  }

  _focus(days, today, hour) {
    // Avant l'heure de bascule : le repas du jour ; après : le prochain jour
    const from = hour < Number(this._config.bascule) ? today : addDays(today, 1);
    return days.find((d) => d.key >= from && d.commande) || days.find((d) => d.key >= from) || days[0];
  }

  _payment() {
    const n = Number(this._hass.states[this._id("repas_a_payer")]?.state);
    const amount = Number(this._hass.states[this._id("montant_a_payer")]?.state);
    if (Number.isNaN(n) && Number.isNaN(amount)) return null;
    return { n: Number.isNaN(n) ? 0 : n, amount: Number.isNaN(amount) ? 0 : amount };
  }

  _html(now) {
    const h = this._hass;
    const st = h.states[this._config.entity];
    if (!st) return `<ha-card><div class="empty">Entité ${esc(this._config.entity)} introuvable.<br>L'intégration JMG Traiteur est-elle installée ?</div></ha-card>`;
    const { day: today, hour } = nowParts(h, now);
    const days = this._days(today);
    const auto = this._focus(days, today, hour);
    const day = days.find((d) => d.key === this._sel) || auto;
    const folded = this._config.affichage === "jours" ? this._daysOnly(days, day, today) : this._compact(day, today);
    return `<ha-card>${this._expanded ? this._full(days, day, today) : folded}</ha-card>`;
  }

  _compact(day, today) {
    const h = this._hass;
    const pay = this._config.paiement ? this._payment() : null;
    const meta = day ? (day.commande ? day.plats.join(" · ") : "Pas de repas commandé") : "Aucun menu publié";
    const right = pay?.n
      ? `<div class="big due tabular">${euros(h, pay.amount)}</div><div class="meta">${pay.n} repas à payer</div>`
      : day?.commande && this._config.calories && day.calories
        ? `<div class="big tabular">${kcal(h, day.calories)}</div>`
        : "";
    return `<div class="compact clickable" tabindex="0" role="button" aria-expanded="false" data-action="card">
      <span class="ic"><ha-icon icon="mdi:silverware-fork-knife"></ha-icon></span>
      <div class="grow">
        <div class="ttl">${day ? esc(relDay(h, day.key, today)) : "Repas du midi"}</div>
        <div class="meta">${esc(meta)}</div>
      </div>
      <div class="right">${right}</div>
    </div>`;
  }

  _chips(shown, day, today) {
    const h = this._hass;
    return shown
      .map((d) => {
        const cls = ["day", d.commande ? "on" : "off", d.key === today && "today", d.key === day?.key && "sel"].filter(Boolean).join(" ");
        const label = `${relDay(h, d.key, today)} : ${d.commande ? d.plats.join(", ") : "pas de repas commandé"}`;
        return `<button class="${cls}" role="tab" aria-selected="${d.key === day?.key}" title="${esc(label)}" aria-label="${esc(label)}" data-action="day:${d.key}">
          <span class="wd">${esc(fmtDay(h, d.key, { weekday: "short" }).replace(".", ""))}</span>
          <span class="n tabular">${esc(fmtDay(h, d.key, { day: "numeric" }))}</span><i></i></button>`;
      })
      .join("");
  }

  /* Affichage replié « prochains jours » : le bandeau seul ; un clic déplie la carte complète */
  _daysOnly(days, day, today) {
    const h = this._hass;
    const shown = days.slice(0, Number(this._config.jours) || 10);
    const pay = this._config.paiement ? this._payment() : null;
    return `<div class="fold clickable" tabindex="0" role="button" aria-expanded="false" data-action="card">
        <span class="ic"><ha-icon icon="mdi:silverware-fork-knife"></ha-icon></span>
        <div class="grow"><div class="ttl">Les prochains jours</div><div class="eyebrow">Repas du midi</div></div>
        ${pay?.n ? `<span class="due tabular">${euros(h, pay.amount)}</span>` : ""}
        <ha-icon class="chev" icon="mdi:chevron-down"></ha-icon>
      </div>
      ${shown.length ? `<div class="strip" role="tablist">${this._chips(shown, day, today)}</div>` : `<div class="empty">Aucun menu publié pour les prochains jours.</div>`}`;
  }

  _full(days, day, today) {
    const h = this._hass;
    const c = this._config;
    const collapsible = c.affichage !== "complet";
    let hero;
    if (!day) {
      hero = `<div class="none">Aucun menu publié pour les prochains jours.</div>`;
    } else {
      const dishes = day.commande
        ? `<ul class="dishes">${day.plats.map((p, i) => `<li><ha-icon icon="${iconFor(p, i)}"></ha-icon><span>${esc(p)}</span></li>`).join("")}</ul>`
        : (() => {
            const next = days.find((d) => d.key > day.key && d.commande);
            const hint = next ? `Prochain repas : ${esc(relDay(h, next.key, today).toLowerCase())} ${esc(fmtDay(h, next.key, { day: "numeric", month: "long" }))}` : "";
            return `<div class="none">Pas de repas commandé ce jour-là.${hint ? `<small>${hint}</small>` : ""}</div>`;
          })();
      const pills = [
        `<span class="pill">Repas du midi</span>`,
        day.commande && c.calories && day.calories ? `<span class="pill kcal tabular">${kcal(h, day.calories)}</span>` : "",
      ].join("");
      // « Aujourd'hui » / « Demain » : on rappelle le jour de la semaine ; sinon le titre le donne déjà
      const rel = day.key === today || day.key === addDays(today, 1);
      hero = `<div class="top">${pills}</div>
        <div class="when"><h2>${esc(relDay(h, day.key, today))}</h2>
          <div class="date">${esc(cap(fmtDay(h, day.key, rel ? { weekday: "long", day: "numeric", month: "long" } : { day: "numeric", month: "long" })))}</div></div>
        ${dishes}`;
    }

    const shown = days.slice(0, Number(c.jours) || 10);
    const strip = shown.length > 1
      ? `<div class="strip-wrap"><div class="eyebrow">Les prochains jours</div><div class="strip" role="tablist">${this._chips(shown, day, today)}</div><div class="list">${shown
          .map((d) => {
            const cls = ["row", d.commande ? "on" : "off", d.key === today && "today", d.key === day?.key && "sel"].filter(Boolean).join(" ");
            const [first, ...rest] = d.commande ? d.plats : ["Pas de repas commandé"];
            return `<button class="${cls}" aria-pressed="${d.key === day?.key}" data-action="day:${d.key}">
              <span class="d"><small>${esc(fmtDay(h, d.key, { weekday: "short" }).replace(".", ""))}</small><b class="tabular">${esc(fmtDay(h, d.key, { day: "numeric" }))}</b></span>
              <span class="t"><b>${esc(first)}</b>${esc(rest.join(" · "))}</span>
              <span class="k tabular">${d.commande && c.calories && d.calories ? esc(kcal(h, d.calories)) : ""}</span></button>`;
          })
          .join("")}</div></div>`
      : "";

    const pay = c.paiement ? this._payment() : null;
    const payHtml = pay
      ? `<div class="pay ${pay.n ? "due" : ""} clickable" tabindex="0" role="button" data-action="info" data-entity="${esc(this._id("montant_a_payer"))}">
          <ha-icon icon="${pay.n ? "mdi:cash-clock" : "mdi:check-circle"}"></ha-icon>
          <div class="grow"><div class="lbl">${pay.n ? `${pay.n} repas à payer` : "Tout est payé"}</div>
            <div class="sub">${pay.n ? "Livraisons dues" : "Aucune livraison due"}</div></div>
          ${pay.n ? `<div class="amt tabular">${euros(h, pay.amount)}</div>` : ""}
        </div>`
      : "";

    const st = h.states[c.entity];
    const upd = st && !["unknown", "unavailable"].includes(st.state)
      ? `<div class="updated">Mis à jour ${esc(new Intl.DateTimeFormat(lang(h), { timeZone: tz(h), weekday: "short", hour: "2-digit", minute: "2-digit" }).format(new Date(st.state)))}</div>`
      : "";

    const heroAttrs = collapsible
      ? `class="hero clickable" tabindex="0" role="button" aria-expanded="true" data-action="card"`
      : c.on_click === "plus_d_infos"
        ? `class="hero clickable" tabindex="0" role="button" data-action="hero"`
        : `class="hero"`;
    return `<div class="body"><div ${heroAttrs}>${DECO}${hero}</div><div class="side">${strip}<div>${payHtml}${upd}</div></div></div>`;
  }

  _action(kind, arg, entityId) {
    const more = (id) => this.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId: id }, bubbles: true, composed: true }));
    if (kind === "day" && !this._expanded) {
      this._sel = arg;
      this._expanded = true;
    } else if (kind === "day") this._sel = arg === this._sel ? undefined : arg;
    else if (kind === "info") more(entityId);
    else if (kind === "hero" && this._config.on_click === "plus_d_infos") more(this._config.entity);
    else if (kind === "card") {
      if (this._config.on_click === "aucun") return;
      if (this._config.on_click === "plus_d_infos") return more(this._config.entity);
      this._expanded = !this._expanded;
      this._sel = undefined;
    }
    this._render();
  }

  _bind() {
    this.shadowRoot.querySelectorAll("[data-action]").forEach((el) => {
      const run = (ev) => {
        ev.stopPropagation();
        const [kind, arg] = el.dataset.action.split(":");
        this._action(kind, arg, el.dataset.entity);
      };
      el.addEventListener("click", run);
      if (el.tagName !== "BUTTON") {
        el.addEventListener("keydown", (ev) => {
          if (ev.key !== "Enter" && ev.key !== " ") return;
          ev.preventDefault();
          run(ev);
        });
      }
    });
  }

  _render() {
    if (!this._config || !this._hass) return;
    const html = `<style>${STYLES}</style>${this._html(new Date())}`;
    if (html === this._last) return;
    this._last = html;
    const focused = this.shadowRoot.activeElement?.dataset.action;
    const strip = this.shadowRoot.querySelector(".strip");
    const scroll = strip?.scrollLeft;
    this.shadowRoot.innerHTML = html;
    this._bind();
    if (scroll) this.shadowRoot.querySelector(".strip")?.scrollTo({ left: scroll });
    if (focused) this.shadowRoot.querySelector(`[data-action="${CSS.escape(focused)}"]`)?.focus();
  }
}

/* ================================================================== ÉDITEUR VISUEL */

const dropdown = (name, options) => ({
  name,
  selector: { select: { mode: "dropdown", options: Object.entries(options).map(([value, label]) => ({ value, label })) } },
});
const bool = (name) => ({ name, selector: { boolean: {} } });
const grid = (...schema) => ({ type: "grid", name: "", schema });

const LABELS = {
  entity: "Capteur des menus (si plusieurs comptes)",
  affichage: "Affichage",
  on_click: "Action au clic",
  bascule: "Afficher le repas du lendemain à partir de",
  jours: "Nombre de jours dans le bandeau",
  calories: "Afficher les calories",
  paiement: "Afficher les repas à payer",
};

class JmgMenuCardEditor extends HTMLElement {
  setConfig(config) {
    this._config = config;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  _render() {
    if (!this._hass || !this._config) return;
    if (!this._form) {
      this._form = document.createElement("ha-form");
      this._form.computeLabel = (s) => LABELS[s.name] || s.name;
      this._form.addEventListener("value-changed", (ev) => {
        ev.stopPropagation();
        this._config = { ...ev.detail.value, type: this._config.type };
        this.dispatchEvent(new CustomEvent("config-changed", { detail: { config: this._config }, bubbles: true, composed: true }));
      });
      this.appendChild(this._form);
    }
    this._form.hass = this._hass;
    this._form.schema = [
      { name: "entity", selector: { entity: { domain: "sensor", integration: "jmg_traiteur" } } },
      grid(
        dropdown("affichage", { complet: "Complet", jours: "Replié : prochains jours", compact: "Simple (une ligne)" }),
        dropdown("on_click", { deplier: "Déplier / replier", plus_d_infos: "Ouvrir la fiche de l'entité", aucun: "Rien" })
      ),
      grid(
        { name: "bascule", selector: { number: { min: 0, max: 23, mode: "box", unit_of_measurement: "h" } } },
        { name: "jours", selector: { number: { min: 2, max: 14, mode: "box" } } }
      ),
      grid(bool("calories"), bool("paiement")),
    ];
    this._form.data = { entity: DEFAULT_ENTITY, affichage: "complet", on_click: "deplier", bascule: 14, jours: 10, calories: true, paiement: true, ...this._config };
  }
}

/* ================================================================== enregistrement */

window.customCards = window.customCards || [];
if (!customElements.get("jmg-menu-card")) {
  customElements.define("jmg-menu-card", JmgMenuCard);
  customElements.define("jmg-menu-card-editor", JmgMenuCardEditor);
  window.customCards.push({
    type: "jmg-menu-card",
    name: "JMG Traiteur – Repas du midi",
    description: "Repas du jour ou du lendemain, jours suivants, calories et repas à payer.",
    preview: true,
    documentationURL: "https://github.com/Juju-848/ha-jmg-traiteur",
  });
}

console.info(`%c JMG-TRAITEUR-CARD %c ${CARDS_VERSION} `, "background:#2e8b6e;color:#fff;font-weight:700", "background:#12392f;color:#fff");
