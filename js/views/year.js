import {$, esc, num, plural, hrs, dayMonth, count, columns, row, none, empty, seg, segHtml} from "../util.js";
import {S, M, TITLES, nameOf, unlocks, dnaOf, need} from "../data.js";

const MON = [...Array(12)].map((_, i) => new Date(2024, i, 15).toLocaleDateString("ru", {month: "short"}).slice(0, 3));
const MONF = [...Array(12)].map((_, i) => new Date(2024, i, 15).toLocaleDateString("ru", {month: "long"}));
const sum = o => Object.values(o).reduce((a, b) => a + b, 0);
const top = o => Object.entries(o).sort((a, b) => b[1] - a[1]).slice(0, 5);
let daily, year;

// a square per day from the first tracked day (at least 12 weeks, whole weeks) to today
function heat(days) {
  const start = new Date(days[0] + "T12:00"), end = new Date(), from = new Date(end);
  end.setHours(12, 0, 0, 0); from.setHours(12, 0, 0, 0); from.setDate(from.getDate() - 83);
  const d = start < from ? start : from, mx = Math.max(...days.map(x => sum(daily[x])));
  d.setDate(d.getDate() - (d.getDay() + 6) % 7);
  const out = [];
  for (; d <= end; d.setDate(d.getDate() + 1)) {
    const k = d.toLocaleDateString("sv"), m = daily[k] ? sum(daily[k]) : 0;
    const what = m ? `${hrs(m)} ч: ${top(daily[k]).slice(0, 2).map(([id, v]) => `${nameOf(id)} ${hrs(v)} ч`).join(", ")}` : k < days[0] ? "ещё не следил" : "не играл";
    out.push(`<i${k < days[0] ? ' class="out"' : ` data-l="${m ? Math.min(4, Math.ceil(m / mx * 4)) : 0}"`} data-tip="${esc(dayMonth(d))}, ${esc(what)}"></i>`);
  }
  return `<section><h2>По дням</h2><p class="sub">Квадрат — день, ярче — дольше играл. С ${dayMonth(days[0])} набралось ${hrs(days.reduce((s, x) => s + sum(daily[x]), 0))} ч за ${count(days.length, "день", "дня", "дней")}.</p>
    <div class="heat" role="img" aria-label="Сколько играл по дням">${out.join("")}</div></section>`;
}

function draw() {
  if (!year) { $("#yrbox").innerHTML = empty("Итоги появятся вместе с ачивками."); return; }
  const un = unlocks().filter(x => new Date(x.time * 1000).getFullYear() === year);
  const perGame = {}, months = Array(12).fill(0), hours = {};
  un.forEach(x => { perGame[x.appid] = (perGame[x.appid] || 0) + 1; months[new Date(x.time * 1000).getMonth()]++; });
  const days = Object.keys(daily).filter(d => +d.slice(0, 4) === year).sort();
  days.forEach(d => Object.entries(daily[d]).forEach(([id, v]) => hours[id] = (hours[id] || 0) + v));
  const total = sum(hours), genre = dnaOf([...new Set([...Object.keys(perGame), ...Object.keys(hours)])].map(id => ({appid: id, minutes: hours[id] || perGame[id] * 30})))[0]?.[0];
  const list = (o, tone, val) => top(o).map(([id, v]) => row({id, m: M(id), name: nameOf(id), value: val(v), tone, ach: !!S.ach[id]?.total})).join("");
  const now = new Date(), last = year === now.getFullYear() ? now.getMonth() : 11;
  $("#yrbox").innerHTML = `<p class="verdict"><b class="n">${num(un.length)}</b> ${plural(un.length, "ачивка", "ачивки", "ачивок")} за ${year} год.${genre ? ` Жанр года: ${esc(genre.toLowerCase())}, титул «${esc(TITLES[genre] || "Универсал")}».` : ""}</p>
    <div class="two"><section><h2>Ачивки по месяцам</h2>${columns(months, {label: i => MON[i], tone: "ach", show: (v, i, best) => best || i === last, aria: "Ачивки по месяцам", tip: (v, i) => `${MONF[i]}, ${count(v, "ачивка", "ачивки", "ачивок")}`})}</section>
      <section><h2>Больше всего ачивок</h2><ul class="list">${list(perGame, "ach", v => num(v)) || none("В этом году ачивок не было.")}</ul></section>
      ${total ? `<section><h2>Больше всего часов</h2><p class="sub">Часы считаются с ${dayMonth(days[0])} ${year}, раньше трекера не было.</p><ul class="list">${list(hours, "play", v => hrs(v) + " ч")}</ul></section>` : ""}
      ${days.length ? heat(Object.keys(daily).sort()) : ""}</div>`;
}

export default {
  id: "year", title: "Итоги года",
  html: `<div class="controls"><span id="yrpick"></span></div><div id="yrbox"></div>`,
  async init() {
    daily = await need("data/daily.json", {});
    const years = [...new Set([...unlocks().map(x => new Date(x.time * 1000).getFullYear()), ...Object.keys(daily).map(d => +d.slice(0, 4))])].sort((a, b) => b - a);
    year = years[0];
    $("#yrpick").outerHTML = segHtml("yrpick", "Год", years.map(y => [y, y]));
    seg($("#yrpick"), String(year), y => { year = +y; draw(); });
  },
  draw,
};
