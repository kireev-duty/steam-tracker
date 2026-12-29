import {$, esc, num, plural, count, date, pctOf, pctTxt, img, achIcon, hbars, row, empty, how} from "../util.js";
import {S, M, A, nameOf, genresOf} from "../data.js";

const card = x => `<li><a class="row" href="#ach/${x.appid}">${img(achIcon(x.icon), "", "ic")}<span class="t"><b>${esc(x.name)}</b><small>${esc(nameOf(x.appid))}${x.time ? `, ${date(x.time)}` : ""}</small></span>
  ${x.pct != null ? `<span class="v${x.pct < 5 ? " off" : ""}" title="Есть у ${x.pct}% игроков">${pctTxt(x.pct)}%</span>` : ""}</a></li>`;

export default {
  id: "achstats", title: "Сводка",
  html: `<div id="asbox"></div>`,
  init() {
    const games = S.games.filter(g => A(g.appid)).map(g => ({g, a: A(g.appid)}));
    const got = games.flatMap(({g, a}) => (a.list || []).filter(x => x.got !== false).map(x => ({...x, appid: g.appid})));
    if (!got.length) { $("#asbox").innerHTML = empty("Сводка появится вместе с ачивками."); return; }
    const begun = games.filter(x => x.a.got), full = begun.filter(x => x.a.got === x.a.total);
    const avg = begun.reduce((s, {a}) => s + a.got / a.total, 0) / begun.length;
    const pcts = got.filter(x => x.pct != null).map(x => x.pct).sort((a, b) => a - b), med = pcts[pcts.length >> 1];
    const bands = [["реже 1%", 0, 1], ["1–5%", 1, 5], ["5–20%", 5, 20], ["20–50%", 20, 50], ["50% и чаще", 50, 101]].map(([t, lo, hi]) => [t, pcts.filter(p => p >= lo && p < hi).length]);
    const top = Math.max(1, ...bands.map(b => b[1]));
    const hard = full.filter(({a}) => a.list?.some(x => x.pct != null)).map(x => ({...x, p: Math.min(...x.a.list.map(y => y.pct ?? 101))})).sort((a, b) => a.p - b.p).slice(0, 6);
    const by = {};
    begun.forEach(({g, a}) => genresOf(M(g.appid)).forEach(([t, w]) => {
      if (w < 0.2) return;
      const c = by[t] ||= {got: 0, total: 0, n: 0}; c.got += a.got; c.total += a.total; c.n++;
    }));
    const genres = Object.entries(by).filter(([, c]) => c.n >= 3).sort((a, b) => b[1].got / b[1].total - a[1].got / a[1].total);
    const rare = got.filter(x => x.pct != null).sort((a, b) => a.pct - b.pct).slice(0, 8), fresh = got.filter(x => x.time).sort((a, b) => b.time - a.time).slice(0, 8);
    $("#asbox").innerHTML = `<ul class="facts">
        <li><b>${num(got.length)}</b> ${plural(got.length, "ачивка открыта", "ачивки открыто", "ачивок открыто")}</li>
        <li><b>${Math.round(avg * 100)}%</b> в среднем пройдено в начатой игре</li>
        <li><b>${full.length}</b> ${plural(full.length, "игра", "игры", "игр")} на 100%</li>
        ${med != null ? `<li><b>${pctTxt(med)}%</b> игроков имеют твою обычную ачивку</li>` : ""}</ul>
      <div class="two">
        <section><h2>Самые редкие</h2><ul class="list">${rare.map(card).join("")}</ul></section>
        <section><h2>Последние открытые</h2><ul class="list">${fresh.map(card).join("")}</ul></section>
        <section><h2>Насколько они редкие</h2><p class="sub">Сколько твоих ачивок есть у такой доли игроков.</p>${hbars(bands.map(([t, n]) => [t, n / top, num(n), pctTxt(n / pcts.length * 100) + "%"]), "ach")}</section>
        <section><h2>Самые трудные 100%</h2><p class="sub">Рядом с игрой доля игроков с её самой редкой ачивкой.</p><ul class="list">${hard.map(({g, a, p}) =>
          row({id: g.appid, m: M(g.appid), name: g.name, sub: count(a.total, "ачивка", "ачивки", "ачивок"), value: pctTxt(p) + "%", tone: "off", ach: true})).join("")}</ul></section>
      </div>
      ${genres.length ? `<section><h2>Прохождение по жанрам</h2><p class="sub">Доля открытых ачивок в начатых играх жанра.</p>
        ${hbars(genres.map(([t, c]) => [t, c.got / c.total, `${c.n} ${plural(c.n, "игра", "игры", "игр")}`, pctOf(c.got, c.total)]), "ach", 10)}</section>` : ""}
      ${how("Обычная ачивка здесь — медиана: половина твоих открытых ачивок ещё реже. Жанры показаны, если начато хотя бы три игры.")}`;
  },
  draw() {},
};
