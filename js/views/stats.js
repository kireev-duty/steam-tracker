// when you play, read from achievement unlock times (local clock). Unlocks count as play-hours,
// one per game per clock hour, so fifty achievements popping in the same minute count once
import {$, esc, num, count, hrs, usd, date, dayMonth, columns, empty, how} from "../util.js";
import {S, M, nameOf, unlocks, need} from "../data.js";

const WD = ["пн", "вт", "ср", "чт", "пт", "сб", "вс"], WDF = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"];
const sum = o => Object.values(o).reduce((a, b) => a + b, 0);
const best = o => Object.entries(o).reduce((a, b) => b[1] > a[1] ? b : a);

function rhythm() {
  const un = unlocks();
  if (!un.length) return empty("Ритм посчитается по датам ачивок, когда они появятся.");
  const seen = new Set(), hours = Array(24).fill(0), days = Array(7).fill(0), byY = {}, first = {};
  un.forEach(x => {
    const d = new Date(x.time * 1000), y = d.getFullYear();
    (byY[y] ||= {a: 0, g: 0}).a++;
    if (!first[x.appid] || x.time < first[x.appid]) first[x.appid] = x.time;
    const k = `${x.appid} ${y}-${d.getMonth()}-${d.getDate()} ${d.getHours()}`;
    if (!seen.has(k)) { seen.add(k); hours[d.getHours()]++; days[(d.getDay() + 6) % 7]++; }
  });
  Object.values(first).forEach(t => byY[new Date(t * 1000).getFullYear()].g++);
  const ys = Object.keys(byY).map(Number), years = [];
  for (let y = Math.min(...ys); y <= Math.max(...ys); y++) years.push([y, byY[y] || {a: 0, g: 0}]);
  const share = (a, b) => hours.slice(a, b).reduce((s, v) => s + v, 0) / seen.size, night = share(0, 5);
  const slots = [["Жаворонок", share(5, 12), "утром"], ["Дневной игрок", share(12, 18), "днём"], ["Вечерний игрок", share(18, 24), "вечером"]];
  const [who, part, when] = night >= 0.15 ? ["Сова", night, "после полуночи"] : slots.reduce((a, b) => b[1] > a[1] ? b : a);
  const peak = hours.indexOf(Math.max(...hours)), chart = (t, html) => `<section><h2>${t}</h2>${html}</section>`, yl = i => `${years[i][0]}`.slice(2);
  return `<p class="verdict"><b>${who}</b> ${Math.round(part * 100)}% игровых часов ${when}, ${Math.round((days[5] + days[6]) / seen.size * 100)}% на выходных. Чаще всего играешь с ${peak}:00 до ${peak + 1}:00.</p>
    <div class="two charts">
      ${chart("Время суток", columns(hours, {label: i => i % 6 ? "" : `${i}:00`, tone: "play", show: () => false, aria: `Игровые часы по времени суток, больше всего в ${peak}:00`,
        tip: (v, i) => `${i}:00–${i + 1}:00, ${count(v, "игровой час", "игровых часа", "игровых часов")}`}))}
      ${chart("Дни недели", columns(days, {label: i => WD[i], tone: "play", show: () => false, aria: "Игровые часы по дням недели", tip: (v, i) => `${WDF[i]}, ${Math.round(v / seen.size * 100)}% игровых часов`}))}
      ${chart("Ачивки по годам", columns(years.map(y => y[1].a), {label: yl, tone: "ach", show: (v, i, top) => top, aria: "Открытые ачивки по годам", tip: (v, i) => `${years[i][0]} год, ${count(v, "ачивка", "ачивки", "ачивок")}`}))}
      ${chart("Новые игры по годам", columns(years.map(y => y[1].g), {label: yl, tone: "plain", show: (v, i, top) => top, aria: "Начатые игры по годам", tip: (v, i) => `${years[i][0]} год, ${count(v, "новая игра", "новые игры", "новых игр")}`}))}
    </div>
    ${how(`Steam не отдаёт, в какое время ты играл, поэтому трекер смотрит на даты ачивок: игровой час — это час, в который открылась хотя бы одна ачивка в игре. Таких набралось ${num(seen.size)} с ${years[0][0]} года, время местное. Новая игра считается с первой ачивки в ней.`)}`;
}

function records(daily) {
  const out = [], un = unlocks(), days = Object.keys(daily).filter(d => sum(daily[d]) > 0).sort();
  if (days.length) {
    let top = 1, cur = 1;
    for (let i = 1; i < days.length; i++) { cur = new Date(days[i]) - new Date(days[i - 1]) === 864e5 ? cur + 1 : 1; top = Math.max(top, cur); }
    const d = days.reduce((a, x) => sum(daily[x]) > sum(daily[a]) ? x : a);
    out.push(["Больше всего за день", `${hrs(sum(daily[d]))} ч`, `${dayMonth(d)}, ${esc(nameOf(best(daily[d])[0]))}`]);
    if (top > 1) out.push(["Дольше всего подряд", count(top, "день", "дня", "дней"), `с начала наблюдения, ${dayMonth(days[0])}`]);
  }
  if (un.length) {
    const first = un.reduce((a, b) => a.time < b.time ? a : b), byDay = {};
    un.forEach(x => { const k = new Date(x.time * 1000).toLocaleDateString("sv"); byDay[k] = (byDay[k] || 0) + 1; });
    const [day, n] = best(byDay);
    out.push(["Больше всего ачивок за день", num(n), date(new Date(day) / 1000)], ["Первая ачивка", date(first.time), `«${esc(first.name)}», ${esc(nameOf(first.appid))}`]);
  }
  const old = S.games.filter(g => M(g.appid).released).sort((a, b) => M(a.appid).released - M(b.appid).released)[0];
  if (old) out.push(["Самая старая игра на полке", new Date(M(old.appid).released * 1000).getFullYear(), esc(old.name)]);
  const idle = S.games.filter(g => !g.minutes && M(g.appid).price).sort((a, b) => M(b.appid).price - M(a.appid).price)[0];
  if (idle) out.push(["Самая дорогая нетронутая", usd(M(idle.appid).price), esc(idle.name)]);
  return out.length ? `<section><h2>Рекорды</h2><dl class="recs">${out.map(([t, v, s]) => `<div><dt>${t}</dt><dd><b>${v}</b> ${s}</dd></div>`).join("")}</dl></section>` : "";
}

export default {
  id: "stats", title: "Когда играю",
  html: `<div id="stbox"></div>`,
  async init() { $("#stbox").innerHTML = rhythm() + records(await need("data/daily.json", {})); },
  draw() {},
};
