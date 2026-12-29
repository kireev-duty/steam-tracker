// suggestions from the weekly collector: it keeps ~90 games per list, the page shows ten at a time
import {$, esc, row, none, num, nGames, dayMonth, priceTxt, press, empty, toast} from "../util.js";
import {S, N, need} from "../data.js";
import {setNote, runCollect} from "../github.js";

const SIZE = 10, YEAR = 365.25 * 86400, now = Date.now() / 1000;
const LISTS = [["add", "Проверенные хиты", "От 90% отзывов и тысячи обзоров."], ["missed", "Вышли за последние два года", "Свежее, что ты мог пропустить."]];
let data, shown = {}, seen, wished, coop = false;

const cheap = (r, p) => !p || (p === "free" ? !r.price?.final : p === "sale" ? r.price?.discount > 0 : r.price && r.price.final <= +p);
function filtered(key) {
  const g = $("#sggenre").value, p = $("#sgprice").value, y = +$("#sgyear").value, min = +$("#sgrev").value;
  return (data[key] || []).filter(r => !S.byId[r.appid] && !wished.has(r.appid) && !N(r.appid).nope && (!g || r.genre === g) && (r.review || 0) >= min
    && (!coop || r.coop) && (!y || (r.released && now - r.released < y * YEAR)) && cheap(r, p));
}
// unseen first; when the filters leave nothing new, go round again
const take = list => { const fresh = list.filter(r => !seen.has(r.appid)); return (fresh.length ? fresh : list).slice(0, SIZE); };
const line = r => row({id: r.appid, m: r, name: r.name, value: r.review + "%",
  sub: `${esc((r.genre || "").toLowerCase())}${r.like?.name ? `, как ${esc(r.like.name)}` : ""}${r.coop ? ", кооп" : ""}`,
  sub2: [r.price?.discount ? `<span class="off">−${r.price.discount}%</span> ${priceTxt(r.price)}` : priceTxt(r.price), r.reviews ? `${num(r.reviews)} обзоров` : "", r.released ? new Date(r.released * 1000).getFullYear() : ""].filter(Boolean).join(", "),
  extra: `<button class="x owner" data-nope="${r.appid}" title="Не интересно: убрать насовсем" aria-label="Не интересно">✕</button>`});

function draw(next) {
  const lists = Object.fromEntries(LISTS.map(([k]) => [k, filtered(k)]));
  if (next === true) {
    Object.values(shown).flat().forEach(r => seen.add(r.appid));
    Object.values(lists).forEach(l => { if (l.length && l.every(r => seen.has(r.appid))) l.forEach(r => seen.delete(r.appid)); });
    localStorage.setItem("sg-seen", JSON.stringify([...seen].slice(-1500)));
  }
  shown = Object.fromEntries(LISTS.map(([k]) => [k, take(lists[k])]));
  const total = Object.values(lists).flat().length, any = data.add?.length || data.missed?.length, at = data.at || data.updated;
  $("#sgnext").disabled = total <= Object.values(shown).flat().length;
  $("#sgsub").textContent = `Хорошие игры в твоих любимых жанрах, которых нет ни на полке, ни в вишлисте.${any ? ` Подходит ${nGames(total)}.` : ""}${at ? ` Собрано ${dayMonth(at)}, обновляется по понедельникам.` : ""}`;
  $("#sgbox").innerHTML = any ? `<div class="two">${LISTS.map(([k, t, s]) => `<section><h2>${t}</h2><p class="sub">${s}</p><ul class="list">${shown[k].map(line).join("") || none("Под эти фильтры ничего нет.")}</ul></section>`).join("")}</div>`
    : empty("Подборка появится после ближайшего сбора: она обновляется по понедельникам.");
}

export default {
  id: "suggest", title: "Что добавить",
  html: `<p class="sub" id="sgsub"></p><div class="controls">
      <select id="sggenre" aria-label="Жанр"><option value="">Все жанры</option></select>
      <select id="sgprice" aria-label="Цена"><option value="">Любая цена</option><option value="free">Бесплатно</option><option value="1000">До $10</option><option value="2000">До $20</option><option value="sale">Со скидкой</option></select>
      <select id="sgyear" aria-label="Год выхода"><option value="">Любой год</option><option value="2">Последние 2 года</option><option value="5">Последние 5 лет</option></select>
      <select id="sgrev" aria-label="Отзывы"><option value="0">Любые отзывы</option><option value="95">Отзывы от 95%</option><option value="97">Отзывы от 97%</option></select>
      <button class="btn" aria-pressed="false" id="sgcoop">Кооп</button>
      <button class="btn primary" id="sgnext" title="Показать другие игры из подборки">Обновить</button>
      <button class="btn owner" id="sgfetch" title="Запустить сбор в GitHub Actions: следующая страница популярных игр твоих жанров">Пересобрать из Steam</button></div>
    <div id="sgbox"></div>`,
  async init() {
    data = await need("data/recs.json", {add: [], missed: []});
    wished = new Set(S.wl.items.map(i => i.appid));
    try { seen = new Set(JSON.parse(localStorage.getItem("sg-seen") || "[]")); } catch { seen = new Set(); }
    const genres = [...new Set([...(data.add || []), ...(data.missed || [])].map(r => r.genre).filter(Boolean))].sort((a, b) => a.localeCompare(b));
    $("#sggenre").insertAdjacentHTML("beforeend", genres.map(g => `<option>${esc(g)}</option>`).join(""));
    ["#sggenre", "#sgprice", "#sgyear", "#sgrev"].forEach(id => $(id).onchange = draw);
    $("#sgcoop").onclick = e => { coop = !coop; press(e.currentTarget, coop); draw(); };
    $("#sgnext").onclick = () => draw(true);
    $("#sgbox").addEventListener("click", e => {
      const b = e.target.closest("[data-nope]");
      if (b && S.edit) { setNote(b.dataset.nope, {nope: 1}); draw(); toast("Убрал из подборки"); }
    });
    $("#sgfetch").onclick = async e => {
      const btn = e.currentTarget; btn.disabled = true;
      try {
        const fresh = await runCollect("recs", "recs.json", data.at || data.updated, t => btn.textContent = t);
        Object.keys(data).forEach(k => delete data[k]); Object.assign(data, fresh);
        seen.clear(); localStorage.removeItem("sg-seen"); draw(); toast("Подборка пересобрана");
      } catch (x) { toast(x.message, true); }
      btn.textContent = "Пересобрать из Steam"; btn.disabled = false;
    };
  },
  draw,
};
