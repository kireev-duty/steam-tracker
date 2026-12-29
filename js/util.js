// formatting, small DOM helpers and the shared pieces of markup
export const $ = (s, el = document) => el.querySelector(s);
export const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));

export const plural = (n, a, b, c) => { n = Math.abs(n) % 100; const d = n % 10; return n > 10 && n < 20 ? c : d > 1 && d < 5 ? b : d === 1 ? a : c; };
export const num = n => n.toLocaleString("ru");
export const count = (n, a, b, c) => `${num(n)} ${plural(n, a, b, c)}`;
export const nGames = n => count(n, "игра", "игры", "игр");
export const hrs = m => { const h = m / 60; return h >= 100 ? num(Math.round(h)) : h >= 10 ? h.toFixed(0) : h.toFixed(1).replace(".", ","); };
export const playtime = m => m < 60 ? `${m} мин` : `${hrs(m)} ч`;

const dmy = {day: "numeric", month: "long", year: "numeric"};
export const date = t => t ? new Date(t * 1000).toLocaleDateString("ru", dmy).replace(" г.", "") : "";
export const dayMonth = d => new Date(d).toLocaleDateString("ru", {day: "numeric", month: "long"});
export const ago = t => {
  if (!t) return "ни разу";
  const d = Math.floor((Date.now() / 1000 - t) / 86400);
  if (d < 1) return "сегодня";
  if (d < 31) return `${count(d, "день", "дня", "дней")} назад`;
  if (d < 365) return `${count(Math.floor(d / 30), "месяц", "месяца", "месяцев")} назад`;
  return `${count(Math.floor(d / 365), "год", "года", "лет")} назад`;
};

export const usd = c => "$" + num(Math.round(c / 100));
export const fmt = c => "$" + (c / 100).toFixed(2);
export const priceTxt = p => p ? (p.final ? fmt(p.final) : "бесплатно") : "";
export const pctOf = (got, total) => { const p = Math.floor(got / total * 100); return got && !p ? "<1%" : p + "%"; };
export const pctTxt = p => p < 0.1 ? "<0,1" : p < 1 ? p.toFixed(1).replace(".", ",") : Math.round(p);
export const relTxt = r => {
  if (!r.date) return r.text || "дата не объявлена";
  const d = new Date(r.date * 1000);
  if (r.show === "date_year") return d.getFullYear() + " год";
  if (r.show === "date_month") return d.toLocaleDateString("ru", {month: "long", year: "numeric"});
  if (r.show === "date_quarter") return `${Math.floor(d.getMonth() / 3) + 1}-й квартал ${d.getFullYear()}`;
  return date(r.date);
};

// ---------- pictures ----------
const CDN = "https://shared.fastly.steamstatic.com/store_item_assets/steam/apps/";
export const store = id => `https://store.steampowered.com/app/${id}/`;
export const achIcon = i => !i ? "" : i.startsWith("http") ? i : "https://shared.fastly.steamstatic.com/community_assets/images/apps/" + i;
// data-alt is tried once when the first address fails, see the error listener below
export const img = (src, alt = "", cls = "") =>
  `<img${cls ? ` class="${cls}"` : ""} src="${esc(src)}" alt="" loading="lazy" decoding="async"${alt ? ` data-alt="${esc(alt)}"` : ""}>`;
// small wide cover, 231x87 (about 4 KB); older data only knows the 616x353 one
const small = (id, m) => m?.thumb ? CDN + id + "/" + m.thumb
  : m?.capsule ? m.capsule.replace(/(\/apps\/\d+\/capsule_)616x353/, "$1231x87") : `${CDN}${id}/capsule_231x87.jpg`;
export const wide = (id, m) => m?.capsule || `${CDN}${id}/header.jpg`;
export const thumb = (id, m) => img(small(id, m), wide(id, m), "cover");
// box art, 2:3
export const box = (id, m) => img(CDN + id + "/" + (m?.cover || "library_600x900.jpg"), wide(id, m));

document.addEventListener("error", e => {
  const el = e.target;
  if (el.tagName !== "IMG") return;
  if (el.dataset.alt) { el.src = el.dataset.alt; delete el.dataset.alt; } else el.classList.add("broken");
}, true);

// ---------- markup ----------
const ext = `target="_blank" rel="noopener"`;
export const link = (id, inner, cls = "") => `<a class="${cls}" href="${store(id)}" ${ext}>${inner}</a>`;
// one line of any list: cover, title, details, a value on the right;
// `ach` opens the game's achievements, a string there also fills the search inside
export const row = ({id, m, name, sub = "", sub2 = "", value = "", tone = "", ach = false, extra = ""}) => {
  const inner = `${thumb(id, m)}<span class="t"><b>${esc(name)}</b>${sub ? `<small>${sub}</small>` : ""}${sub2 ? `<small>${sub2}</small>` : ""}</span>
    ${value !== "" ? `<span class="v ${tone}">${value}</span>` : ""}`;
  return `<li>${ach ? `<a class="row" href="#ach/${id}${ach === true ? "" : "/" + encodeURIComponent(ach)}">${inner}</a>` : link(id, inner, "row")}${extra}</li>`;
};
const MARK = {got: `<path d="M3.5 8.5l3 3 6-7"/>`, off: `<rect x="3.5" y="7.5" width="9" height="6" rx="1"/><path d="M5.5 7.5V5.2a2.5 2.5 0 0 1 5 0v2.3"/>`};
// an achievement: icon with a check or a lock, name, details, unlocked or not, share of players.
// `icon` is a file name or a path, `desc` is ready markup, `when`: unlock time, -1 got without a date, 0 locked
export const achBody = ({id, name, game, desc = "", icon, pct, when}) => {
  const src = !icon ? "" : achIcon(icon.includes("/") ? icon : `${id}/${icon}`);
  return `<span class="ai">${src ? img(src) : ""}<svg viewBox="0 0 16 16" aria-hidden="true">${when ? MARK.got : MARK.off}</svg></span>
    <span class="t"><b>${esc(name)}</b>${game ? `<small>${esc(game)}</small>` : ""}${desc}<small class="st">${when > 0 ? `Открыта ${date(when)}` : when ? "Открыта" : "Закрыта"}</small></span>
    ${pct != null ? `<span class="side" title="Есть у ${pct}% игроков"><b>${pctTxt(pct)}%</b><small>игроков</small></span>` : ""}`;
};
export const none = text => `<li class="none">${text}</li>`;
export const empty = html => `<div class="empty">${html}</div>`;
export const progress = p => `<span class="bar"><i style="width:${p * 100}%"></i></span>`;
export const how = html => `<details class="how"><summary>Как считается</summary><p>${html}</p></details>`;
// horizontal bars: [label, share of the longest 0..1, number, percent]
export const hbars = (rows, tone, keep = 12) => {
  const li = ([t, w, mid, right]) => `<li><span>${esc(t)}</span><span class="b"><i style="width:${Math.max(0.5, w * 100)}%"></i></span><span class="n">${mid}</span><span class="n">${right}</span></li>`;
  const rest = rows.slice(keep);
  return `<ul class="hbars ${tone}">${rows.slice(0, keep).map(li).join("")}</ul>`
    + (rest.length ? `<details class="how"><summary>Ещё ${rest.length}</summary><ul class="hbars ${tone}">${rest.map(li).join("")}</ul></details>` : "");
};
// columns: every one has a tooltip, `show` picks the ones with the number on top
export const columns = (vals, {label, tip, tone = "", show = () => true, aria}) => {
  const mx = Math.max(1, ...vals), top = vals.indexOf(Math.max(...vals));
  return `<div class="cols ${tone}" role="img" aria-label="${esc(aria)}">${vals.map((v, i) => `<div data-tip="${esc(tip(v, i))}">
    <span class="track"><i style="height:${v ? Math.max(1, v / mx * 100) : 0}%">${show(v, i, i === top) && v ? `<b>${num(v)}</b>` : ""}</i></span><span class="l">${label(i)}</span></div>`).join("")}</div>`;
};

// ---------- behaviour ----------
export const press = (el, on) => el.setAttribute("aria-pressed", on);
export function seg(el, value, cb) {
  const set = f => el.querySelectorAll("button").forEach(b => press(b, b.dataset.f === f));
  el.addEventListener("click", e => { const b = e.target.closest("button"); if (b) { set(b.dataset.f); cb(b.dataset.f); } });
  set(value);
  return set;
}
export const segHtml = (id, label, items) => `<div class="seg" role="group" aria-label="${label}" id="${id}">${items.map(([f, t, n]) =>
  `<button data-f="${f}">${t}${n != null ? ` <small>${num(n)}</small>` : ""}</button>`).join("")}</div>`;
export function pager(btn, step, render) {
  let n = step;
  btn.onclick = () => { n += step; render(n); };
  return {reset() { n = step; render(n); }, redraw() { render(n); }};
}

let toastT;
export const toast = (msg, bad) => {
  const t = $("#toast"); t.textContent = msg; t.className = bad ? "bad" : ""; t.hidden = false;
  clearTimeout(toastT); toastT = setTimeout(() => t.hidden = true, bad ? 7000 : 2200);
};

// one tooltip for every [data-tip]
const tipEl = $("#tip");
document.addEventListener("pointerover", e => {
  const el = e.target.closest?.("[data-tip]");
  tipEl.hidden = !el;
  if (!el) return;
  tipEl.textContent = el.dataset.tip;
  const r = el.getBoundingClientRect(), w = tipEl.offsetWidth;
  tipEl.style.left = Math.max(8, Math.min(r.left + r.width / 2 - w / 2, innerWidth - w - 8)) + "px";
  tipEl.style.top = Math.max(8, r.top - tipEl.offsetHeight - 6) + "px";
});
addEventListener("scroll", () => tipEl.hidden = true, {passive: true});

// table header: [sort key or "", title, class]; the current sort is marked
export const thead = (cols, cur) => `<thead><tr>${cols.map(([k, t, cls = ""]) =>
  `<th scope="col" class="${cls}"${k && k === cur ? ` aria-sort="descending"` : ""}>${k ? `<button data-s="${k}">${t}</button>` : t}</th>`).join("")}</tr></thead>`;
// a table and a <select> that share one sort order
export function sorter(table, select, cb) {
  select.onchange = () => cb();
  table.addEventListener("click", e => {
    const b = e.target.closest("[data-s]");
    if (b) { select.value = b.dataset.s; cb(); $(`[data-s="${b.dataset.s}"]`, table)?.focus(); }
  });
}
