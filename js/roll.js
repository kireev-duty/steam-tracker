// "what to play": a random game, weighted toward barely played, well reviewed
// and the genres most hours go to
import {$, esc, store, wide, img, hrs, ago, pctOf} from "./util.js";
import {S, M, N, A, genresOf, genreFit, dnaShare} from "./data.js";

const weight = g => Math.pow((M(g.appid).review || 70) / 100, 3) * (0.3 + genreFit(M(g.appid)) * 4)
  * (!g.minutes ? 1.6 : g.minutes < 120 ? 1.3 : 1);
const rolled = [];

function pick(list) {
  const week = Date.now() / 1000 - 7 * 86400;
  let pool = list.filter(g => N(g.appid).tier !== "D" && !(g.last_played > week));
  const back = pool.filter(g => g.minutes < 120 || (A(g.appid) && A(g.appid).got < A(g.appid).total));
  if (back.length >= 3) pool = back;
  const fresh = pool.filter(g => !rolled.includes(g.appid));
  if (fresh.length) pool = fresh;
  let x = Math.random() * pool.reduce((s, g) => s + weight(g), 0);
  const g = pool.find(c => (x -= weight(c)) <= 0) || pool[0];
  if (g) rolled.push(g.appid);
  return g;
}

export function roll(el, list = () => S.games) {
  const g = pick(list());
  if (!g) { el.innerHTML = `<p class="sub">Под эти фильтры нечего предложить.</p>`; return; }
  const m = M(g.appid), a = A(g.appid), top = genresOf(m)[0]?.[0], share = top && Math.round((dnaShare()[top] || 0) * 100);
  const why = [g.minutes ? `Наиграно ${hrs(g.minutes)} ч, последний раз ${ago(g.last_played)}` : "Ни разу не запускал",
    top ? `${top.toLowerCase()}${share ? `, это ${share}% твоих часов` : ""}` : "",
    [m.review ? `отзывы ${m.review}%` : "", a?.got ? `ачивки ${pctOf(a.got, a.total)}` : "", m.coop ? "есть кооп" : ""].filter(Boolean).join(", ")];
  el.innerHTML = `<div class="roll">${img(wide(g.appid, m), "", "art")}<div>
    <h3>${esc(g.name)}</h3><p class="sub">${why.filter(Boolean).map(esc).join(". ").replace(/\. ([а-яёa-z])/g, (_, c) => ". " + c.toUpperCase())}.</p>
    <div class="controls"><a class="btn primary" href="steam://run/${g.appid}">Запустить</a><button class="btn" data-again>Другую</button>
    <a class="btn" href="${store(g.appid)}" target="_blank" rel="noopener">В магазине</a></div></div></div>`;
  $("[data-again]", el).onclick = () => { roll(el, list); $("[data-again]", el)?.focus(); };
}
