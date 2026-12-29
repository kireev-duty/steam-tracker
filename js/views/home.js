import {$, esc, num, plural, nGames, hrs, usd, box, store, row, playtime, priceTxt, count} from "../util.js";
import {S, M, A, NO_LIB, wishScore, wishWhy} from "../data.js";
import {roll} from "../roll.js";

const DAY = 864e5;

// Steam refunds within 14 days of purchase and under 2 hours played (store.steampowered.com/steam_refunds).
// first_seen is the day the tracker first saw the game, the purchase may be a day earlier: count one day less.
// Games of the very first snapshot were bought before the tracker existed.
function refundable() {
  const today = new Date(new Date().toISOString().slice(0, 10));
  const start = S.games.reduce((m, g) => g.first_seen && g.first_seen < m ? g.first_seen : m, "9999");
  return S.games.filter(g => g.first_seen > start && g.minutes < 120 && !M(g.appid).is_free)
    .map(g => ({g, left: 13 - Math.round((today - new Date(g.first_seen)) / DAY)}))
    .filter(x => x.left >= 0).sort((a, b) => a.left - b.left);
}

function shelf() {
  const top = S.games.filter(g => g.minutes).sort((a, b) => b.minutes - a.minutes).slice(0, 10);
  return `<ol class="shelf" tabindex="0" aria-label="Десять игр, где больше всего часов">${top.map(g => `<li style="--w:${Math.sqrt(g.minutes / top[0].minutes).toFixed(3)}">
    <a href="${A(g.appid) ? `#ach/${g.appid}` : store(g.appid)}"${A(g.appid) ? "" : ` target="_blank" rel="noopener"`} title="${esc(g.name)}">${box(g.appid, M(g.appid))}
    <span class="lbl"><b>${hrs(g.minutes)} ч</b><span>${esc(g.name)}</span></span></a></li>`).join("")}</ol>`;
}

function facts() {
  const never = S.games.filter(g => !g.minutes), sale = S.wl.items.filter(i => i.price?.discount > 0).length;
  const full = S.games.filter(g => A(g.appid) && A(g.appid).got === A(g.appid).total).length;
  const cost = l => l.reduce((s, g) => s + (M(g.appid).price || 0), 0), all = cost(S.games);
  return [
    never.length && [`#library/never`, `${Math.round(never.length / S.games.length * 100)}%`, "игр ни разу не запускал"],
    full && [`#ach/done`, full, `${plural(full, "игра", "игры", "игр")} на 100%`],
    sale && [`#wishlist/sale`, sale, `из ${S.wl.items.length} в вишлисте со скидкой`],
    all && [`#library/never`, usd(all), `стоит полка без скидок, ${usd(cost(never))} из них не тронуто`],
  ].filter(Boolean).map(([h, b, t]) => `<li><a href="${h}"><b>${b}</b> ${t}</a></li>`).join("");
}

export default {
  id: "home", title: "Обзор",
  html: `<div id="homebox"></div>`,
  init() {
    if (!S.games.length) { $("#homebox").innerHTML = `<div class="empty">${NO_LIB}</div>`; return; }
    const p = S.profile, h = Math.round(S.games.reduce((s, g) => s + g.minutes, 0) / 60), back = refundable();
    const since = p.member_since ? new Date(p.member_since).toLocaleDateString("ru", {month: "long", year: "numeric"}).replace(" г.", "").split(" ") : null;
    // "декабрь 2014" -> "декабря 2014": the genitive comes with a day number
    if (since) since[0] = new Date(p.member_since).toLocaleDateString("ru", {day: "numeric", month: "long"}).split(" ")[1];
    const buy = S.wl.items.filter(i => i.price?.final).sort((a, b) => wishScore(b) - wishScore(a)).slice(0, 4);
    $("#homebox").innerHTML = `
      <div class="hero"><p class="big"><b>${num(h)}</b> ${plural(h, "час", "часа", "часов")} в Steam</p>
        <p class="sub">${nGames(S.games.length)} на полке${p.level != null ? `, уровень ${p.level}` : ""}${since ? `, в Steam с ${since.join(" ")}` : ""}.</p></div>
      ${shelf()}
      ${back.length ? `<div class="note"><h2>Ещё можно вернуть</h2><ul>${back.map(({g, left}) => `<li><a href="${store(g.appid)}" target="_blank" rel="noopener">${esc(g.name)}</a>:
        ${left ? `осталось ${count(left, "день", "дня", "дней")}` : "последний день"}, наиграно ${playtime(g.minutes)} из 2 ч</li>`).join("")}</ul>
        <small>Steam возвращает деньги 14 дней с покупки, если наиграно меньше 2 часов. Срок посчитан с запасом в день.
        <a href="https://help.steampowered.com/" target="_blank" rel="noopener">Оформить возврат</a></small></div>` : ""}
      <ul class="facts">${facts()}</ul>
      <div class="two"><section><h2>Во что поиграть</h2><div id="homeroll"></div></section>
      ${buy.length ? `<section><h2>Купить первым делом</h2><ul class="list">${buy.map(i => row({id: i.appid, m: i, name: i.name, sub: esc(wishWhy(i)),
        value: `${i.price.discount ? `<small class="off">−${i.price.discount}%</small> ` : ""}${priceTxt(i.price)}`})).join("")}</ul>
        <p class="more-l"><a href="#wishlist">Весь вишлист</a></p></section>` : ""}</div>`;
    roll($("#homeroll"));
  },
  draw() {},
};
