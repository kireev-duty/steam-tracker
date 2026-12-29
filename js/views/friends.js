// shared libraries; the list sits in friends.json of main, the games come from the collector
import {$, esc, row, none, hrs, dayMonth, empty, toast} from "../util.js";
import {S, M, need} from "../data.js";
import {editJson, runCollect} from "../github.js";

let data, sel = localStorage.getItem("fr-sel") || "";
const h = m => m ? hrs(m) + " ч" : "не играл";
const col = (title, sub, rows) => `<section><h2>${title}</h2><p class="sub">${sub}</p><ul class="list">${rows.join("") || none("Пусто.")}</ul></section>`;

function compare(f) {
  if (f.error) return empty(`Не нашёл профиль «${esc(f.q)}».`);
  if (f.private || !f.games?.length) return empty(`<b>${esc(f.name)}</b> скрывает игры: в Steam нужно открыть «Приватность → Игровая информация».`);
  const his = new Map(f.games.map(([id, m]) => [id, m])), both = S.games.filter(g => his.has(g.appid)), wl = new Set(S.wl.items.map(i => i.appid));
  const together = both.filter(g => M(g.appid).coop || M(g.appid).multi).sort((a, b) => (b.minutes + his.get(b.appid)) - (a.minutes + his.get(a.appid)));
  const line = (id, name, value, sub) => row({id, m: M(id), name, value, sub, tone: "play"});
  return `<p class="sub">Общих игр ${both.length}, оба играли в ${both.filter(g => g.minutes && his.get(g.appid)).length}.</p><div class="three">
    ${col("Во что вместе", "Общие игры с кооперативом или мультиплеером.", together.slice(0, 12).map(g => line(g.appid, g.name, "", `ты ${h(g.minutes)}, друг ${h(his.get(g.appid))}`)))}
    ${col("Есть у друга", "Во что друг играет больше всего, а у тебя нет.", f.games.filter(([id, m]) => !S.byId[id] && m > 0).slice(0, 12).map(([id, m, n]) => line(id, n || id, h(m), wl.has(id) ? "уже в твоём вишлисте" : "")))}
    ${col("Посоветуй другу", "Твои самые наигранные, которых у друга нет.", S.games.filter(g => !his.has(g.appid) && g.minutes >= 120).sort((a, b) => b.minutes - a.minutes).slice(0, 12).map(g => line(g.appid, g.name, h(g.minutes), M(g.appid).coop ? "есть кооп" : "")))}</div>`;
}

function draw() {
  const list = data.friends || [];
  if (!list.some(f => f.steamid === sel)) sel = list.find(f => f.games?.length)?.steamid || list[0]?.steamid || "";
  $("#frsub").textContent = list.length ? `Видны только открытые профили.${data.at ? ` Обновлено ${dayMonth(data.at)}.` : ""}`
    : S.edit ? "Добавь друга по ссылке на профиль или SteamID, и я сравню библиотеки." : "Друзей пока нет.";
  $("#frpick").innerHTML = list.map(f => `<span class="fr"><button class="btn" data-fr="${esc(f.steamid || "")}" aria-pressed="${f.steamid === sel}"${f.steamid ? "" : " disabled"}>
    ${f.avatar ? `<img src="${esc(f.avatar)}" alt="">` : ""}${esc(f.name || f.q)}</button><button class="x owner" data-del="${esc(f.q)}" title="Убрать из списка" aria-label="Убрать ${esc(f.name || f.q)}">✕</button></span>`).join("");
  const f = list.find(x => x.steamid === sel);
  $("#frbox").innerHTML = f ? compare(f) : "";
}

async function edit(change, what) {
  const btn = $("#frgo"); btn.disabled = true;
  try {
    await editJson("friends.json", l => change(Array.isArray(l) ? l : []), `friends: ${what}`);
    Object.assign(data, await runCollect("friends", "friends.json", data.at, t => btn.textContent = t));
    draw(); toast("Друзья обновлены");
  } catch (e) { toast(e.message, true); }
  btn.textContent = "Добавить"; btn.disabled = false;
}

export default {
  id: "friends", title: "С друзьями",
  html: `<p class="sub" id="frsub"></p><div class="controls" id="frpick"></div>
    <form class="controls owner" id="fradd"><input type="search" id="frq" placeholder="steamcommunity.com/id/… или SteamID" aria-label="Профиль друга"><button class="btn primary" id="frgo">Добавить</button></form>
    <div id="frbox"></div>`,
  async init() {
    data = await need("data/friends.json", {friends: []});
    $("#frpick").addEventListener("click", e => {
      const b = e.target.closest("[data-fr]"), del = e.target.closest("[data-del]");
      if (b) { sel = b.dataset.fr; localStorage.setItem("fr-sel", sel); draw(); }
      if (del && S.edit && confirm("Убрать друга из списка?")) edit(l => l.filter(x => x !== del.dataset.del), "remove");
    });
    $("#fradd").onsubmit = e => {
      e.preventDefault();
      const q = $("#frq").value.trim();
      if (!q) return;
      if (!/^(https?:\/\/steamcommunity\.com\/(id|profiles)\/[^/\s]+\/?|7656\d{13}|[\w-]{2,32})$/.test(q)) { toast("Нужна ссылка на профиль Steam, SteamID или имя из ссылки.", true); return; }
      $("#frq").value = "";
      edit(l => l.includes(q) ? l : [...l, q], "add");
    };
  },
  draw,
};
