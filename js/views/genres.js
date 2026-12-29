import {$, esc, hrs, count, pctTxt, hbars, empty, how} from "../util.js";
import {S, TITLES, dnaOf} from "../data.js";

export default {
  id: "genres", title: "Жанры",
  html: `<div id="gnbox"></div>`,
  init() {
    const all = dnaOf(S.games);
    if (!all.length) { $("#gnbox").innerHTML = empty("Жанры появятся вместе с библиотекой."); return; }
    const [g, , p] = all[0], three = all.slice(0, 3).reduce((s, x) => s + x[2], 0);
    $("#gnbox").innerHTML = `<p class="verdict"><b>${esc(TITLES[g] || "Универсал")}</b> ${pctTxt(p * 100)}% времени ушло на ${esc(g.toLowerCase())}, на три любимых жанра ${pctTxt(three * 100)}%. Всего ${count(all.length, "жанр", "жанра", "жанров")}.</p>
      ${hbars(all.map(([t, m, s]) => [t, m / all[0][1], hrs(m) + " ч", pctTxt(s * 100) + "%"]), "play", 15)}
      ${how("Часы игры делятся между её жанрами по тегам Steam: чем выше тег в списке, тем больше его доля.")}`;
  },
  draw() {},
};
