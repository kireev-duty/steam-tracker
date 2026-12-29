// covers of games in a series or by a studio, with their state: played, on the shelf, not owned
import {$, esc, link, thumb, hrs, priceTxt, relTxt, toast} from "./util.js";
import {S, M, need} from "./data.js";
import {setNote} from "./github.js";

export let studios = {studios: [], info: {}};
export const loadStudios = async () => { studios = await need("data/studios.json", studios); return studios; };
export const info = id => studios.info?.[id] || {};

const wished = id => (wished.set ||= new Set(S.wl.items.map(i => i.appid))).has(id);
export const doneBtn = id => `<button class="x owner" data-done="${id}" title="Играл не в Steam: считать пройденной" aria-label="Играл не в Steam">✓</button>`;
export const nopeBtn = id => `<button class="x owner" data-nope="${id}" title="Не интересно: убрать из списка" aria-label="Не интересно">✕</button>`;

export function buyTxt(id) {
  const x = info(id), p = x.price;
  if (x.release?.soon) return "выход: " + relTxt(x.release).toLowerCase();
  if (!p) return x.is_free ? "бесплатно" : x.name ? "не продаётся" : "нет на полке";
  return (p.discount ? `−${p.discount}% ` : "") + priceTxt(p);
}
export const cover = (e, next) => {
  const txt = e.st === "yes" ? (e.min >= 120 ? `${hrs(e.min)} ч` : "пройдена") : e.st === "own" ? (e.min ? `начата, ${hrs(e.min)} ч` : "на полке") : buyTxt(e.id);
  return `<li class="${e.st}${next ? " next" : ""}">${link(e.id, `${thumb(e.id, S.byId[e.id] ? M(e.id) : info(e.id))}<b title="${esc(e.t)}">${esc(e.t)}</b>
    <small>${esc(txt)}${e.st === "no" && wished(e.id) ? ", в вишлисте" : ""}</small>`)}${e.st === "yes" ? "" : doneBtn(e.id)}</li>`;
};

// "played elsewhere" and "not interested" buttons, owner only
export const marks = (el, redraw) => el.addEventListener("click", e => {
  const b = e.target.closest("[data-done],[data-nope]");
  if (!b || !S.edit) return;
  if (b.dataset.done) setNote(b.dataset.done, {done: 1}); else setNote(b.dataset.nope, {nope: 1});
  redraw(); toast(b.dataset.done ? "Отметил как пройденную" : "Убрал из списка");
});
