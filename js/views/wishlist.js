import {$, esc, link, img, wide, num, count, fmt, relTxt, dayMonth, seg, segHtml, pager, empty} from "../util.js";
import {S, wishScore, wishWhy} from "../data.js";

const DAY = 86400, now = Date.now() / 1000;
const FIT = {all: () => true, sale: i => i.price?.discount > 0, low: i => i.is_low, soon: i => i.release?.soon};
const cost = i => i.price?.final ?? 1e9;
const score = new Map(), sc = i => { if (!score.has(i.appid)) score.set(i.appid, wishScore(i)); return score.get(i.appid); };
const SORT = {fit: (a, b) => sc(b) - sc(a), disc: (a, b) => (b.price?.discount || 0) - (a.price?.discount || 0) || cost(a) - cost(b),
  cheap: (a, b) => cost(a) - cost(b), added: (a, b) => b.added - a.added, name: (a, b) => a.name.localeCompare(b.name)};
let page, setSeg, f = "all";

const price = p => !p ? "" : `${p.discount ? `<span class="off">−${p.discount}%</span> <s>${fmt(p.original)}</s> ` : ""}<b>${p.final ? fmt(p.final) : "Бесплатно"}</b>`;
const when = r => r?.out ? `Вышла ${dayMonth(r.out)}` : r?.moved ? `Выход ${relTxt(r).toLowerCase()}, перенесли с ${relTxt({...r, date: r.moved.from}).toLowerCase()}`
  : r?.soon ? `Выход: ${relTxt(r).toLowerCase()}` : "";
const card = i => `<li>${link(i.appid, `${img(wide(i.appid, i))}<b class="name">${esc(i.name)}</b>
  <span class="price">${price(i.price)}${i.is_low ? `<span class="chip" title="Дешевле за время наблюдения не было">минимум</span>` : ""}</span>
  <small>${esc([when(i.release) || (!i.price ? "не продаётся" : ""), S.games.length ? wishWhy(i) : "", i.review ? `отзывы ${i.review}%` : ""].filter(Boolean).join(", "))}</small>`, "card")}</li>`;

// releases: out within a month or coming within 90 days with a real date
function radar() {
  const out = S.wl.items.filter(i => i.release?.out && now - new Date(i.release.out) / 1000 <= 30 * DAY);
  const soon = S.wl.items.filter(i => i.release?.soon && i.release.date && i.release.date - now < 90 * DAY && !["date_year", "date_quarter"].includes(i.release.show)).sort((a, b) => a.release.date - b.release.date);
  const names = l => l.slice(0, 4).map(i => `${link(i.appid, esc(i.name))}${i.release.soon ? ` (${relTxt(i.release)})` : ""}`).join(", ");
  return [out.length ? `Недавно вышли: ${names(out)}.` : "", soon.length ? `Скоро выйдут: ${names(soon)}.` : ""].filter(Boolean).join(" ");
}

export default {
  id: "wishlist", title: "Мой вишлист",
  html: `<p class="sub" id="wlsub"></p><div class="controls"><span id="wfbox"></span>
      <select id="wlsort" aria-label="Сортировка"><option value="fit">Сначала подходящие</option><option value="disc">По скидке</option><option value="cheap">Сначала дешёвые</option>
        <option value="added">Недавно добавил</option><option value="name">По названию</option></select></div>
    <ul class="cards" id="wlbox"></ul><button class="btn more" id="wlmore" hidden>Показать ещё</button>`,
  init() {
    const all = S.wl.items;
    if (all.length) {
      const from = Object.values(S.wl.history || {}).flat().map(h => h[0]).sort()[0];
      $("#wlsub").innerHTML = `${count(all.length, "игра", "игры", "игр")}, цены в регионе ${esc(S.wl.country || "US")}${from ? `, слежу за ними с ${dayMonth(from)}` : ""}. ${radar()}`;
    }
    $("#wfbox").outerHTML = segHtml("wf", "Фильтр", [["all", "Все"], ["sale", "Со скидкой"], ["low", "Минимум"], ["soon", "Ещё не вышли"]].map(([k, t]) => [k, t, all.filter(FIT[k]).length]));
    page = pager($("#wlmore"), 24, n => {
      const list = all.filter(FIT[f]).sort(SORT[$("#wlsort").value]);
      $("#wlbox").innerHTML = list.slice(0, n).map(card).join("") || `<li class="none">${all.length ? "Под этот фильтр ничего нет." : "Вишлист пуст или скрыт настройками приватности."}</li>`;
      $("#wlmore").hidden = list.length <= n;
    });
    $("#wlsort").onchange = () => page.reset();
    setSeg = seg($("#wf"), f, x => { f = x; page.reset(); });
  },
  draw() { page.redraw(); },
  apply(x) { if (FIT[x]) { f = x; setSeg(f); page.reset(); } },
};
