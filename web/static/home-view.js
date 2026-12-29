// Live view of a realistic household: rooms with appliances, a battery and a shared timeline.
const LEVELS = [3, 2, 1];
const APPLIANCE_ICONS = [
  [
    /wi-?fi|router|modem|internet/i,
    "M3 9q9-8 18 0M6.5 12.500q5.500-5 11 0M10 16q2-2 4 0M12 19.500v.01",
  ],
  [
    /light|lamp|bulb|led/i,
    "M9 18h6M10 21h4M12 3a6 6 0 0 0-3.500 10.900V16h7v-2.100A6 6 0 0 0 12 3",
  ],
  [/fridge|freezer/i, "M6 3h12v18H6zM6 10h12M9 6v1.500M9 13v3"],
  [
    /pump|water|motor/i,
    "M12 3q6.500 7.500 6.500 11.500a6.500 6.500 0 0 1-13 0Q5.500 10.500 12 3",
  ],
  [/laptop|computer|\bpc\b|monitor|workstation/i, "M5 5h14v10H5zM2 19h20"],
  [
    /fan|cooler/i,
    "M12 12q-5-3-2-9 6 1 2 9M12 12q5.500-2 8 4-5 3.500-8-4M12 12q.500 6-6 6.500-1-6.500 6-6.500",
  ],
  [/\btv\b|television|screen/i, "M3 5h18v12H3zM8 21h8M12 17v4"],
  [/charg|phone|tablet|mobile/i, "M7 2.500h10v19H7zM13 7l-2.500 4h3L11 15"],
  [/wash|laundry|dryer/i, "M5 3h14v18H5zM12 9a4.500 4.500 0 1 0 .01 0M8 6h2"],
  [/iron/i, "M3 18h18l-3-9H9M3 18q1-6 8-6h8"],
  [
    /microwave|oven|kettle|stove|toaster/i,
    "M3 6h18v12H3zM6 9h8v6H6zM18 9v.01M18 12v.01",
  ],
  [/\bac\b|air.?con|heater/i, "M3 5h18v7H3zM6 9h9M7 16v3M12 16v3M17 16v3"],
];
const PLUG = "M8 3v5M16 3v5M6 8h12v3a6 6 0 0 1-12 0zM12 17v4";
function applianceIcon(name) {
  const d = (APPLIANCE_ICONS.find(([re]) => re.test(name)) || [, PLUG])[1];
  return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${d}"/></svg>`;
}
const wh = (n) => Math.round(n).toLocaleString("en") + " Wh";
const watt = (n) => Math.round(n).toLocaleString("en") + " W";
const legend = () =>
  `<div class=legend>${LEVELS.map((p) => `<span><i class="swatch p${p}"></i>${PRIORITY[p]}</span>`).join("")}</div>`;

// What one appliance is doing at this step: [state class, short text].
function applianceState(i, t) {
  const a = current.home.appliances[i],
    r = eventData.results[i];
  if (r.status === "impossible") return ["none", "Cannot run"];
  if (t < 0) {
    const frame = eventData.frames?.[step];
    if (!frame) return ["wait", watt(a.watts)];
    const mode = frame.plan[i];
    if (mode === "short") return ["change", `${a.shorter} min`];
    if (mode === "eco") return ["change", `Low ${a.eco_watts} W`];
    if (mode) return ["plan", "Fits"];
    return frame.offers.some(([j]) => j === i)
      ? ["change", "Offers to cut back"]
      : ["none", "No power yet"];
  }
  if (!r.slots.length) return ["none", "No power"];
  if (r.slots.includes(t)) return ["on", watt(r.watts)];
  const next = r.slots.find((s) => s > t);
  return next === undefined
    ? ["done", "Finished"]
    : ["wait", "At " + clock(next * 15)];
}
function room(title, owner, extra, i) {
  const items = current.home.appliances
    .map((a, j) => [a, j])
    .filter(([a]) => a.owner === owner);
  return `<div class="room-card ${i < 0 ? "shared" : "tint" + (i % 4)}" data-room="${i}"><div class=room-head>${i < 0 ? `<div class=bot>${icon("home")}</div>` : portrait(i)}<div><b>${safe(title)}</b><p title="${safe(extra)}">${safe(extra)}</p></div><span class=room-now></span></div>
<div class=chips>${items.map(([a, j]) => `<div class=chip data-a="${j}" title="${safe(a.name)} · ${PRIORITY[a.priority]} · ${a.watts} W for ${a.minutes} min"><span class=chip-icon>${applianceIcon(a.name)}</span><div><b><i class="swatch p${a.priority}"></i>${safe(a.name)}</b><small></small></div></div>`).join("") || "<p>No personal appliances</p>"}</div></div>`;
}
function householdPlayer() {
  const ev = eventData;
  $("#stage").innerHTML = `
<div class=phases>${["Requests", "Negotiation", "Plan", "Power delivery"].map((p, i) => `<button onclick="seek(phaseStep(${i}))"><b>${i + 1}</b>${p}</button>`).join("")}</div>
<div class="grid home-grid"><section><div class="row cap"><h2 class=flex>${icon("home")}The home, live</h2>${legend()}<span class=pill id=phase></span></div>
<div class=rooms data-size="${names.length}">${names.map((n, i) => room(n, n, current.home.people[i].role || "Resident", i)).join("")}
${room("Shared home", SHARED, "Used by everyone", -1)}
<div class=battery><div class=cell role=meter aria-label="Battery charge" aria-valuemin=0 aria-valuemax=100><div class=fill></div><div class=floor-line><span>Protected</span></div></div><div><small id=storage-label>Battery</small><strong id=charge></strong><p id=charge-text></p></div></div></div>
<div class="flex controls"><button class=primary id=play onclick="toggle()"></button><button title="Previous step" aria-label="Previous step" onclick="seek(step-1)">${icon("back")}</button><button title="Next step" aria-label="Next step" onclick="seek(step+1)">${icon("next")}</button><input aria-label="Simulation progress" type=range min=0 max=${last} oninput="seek(+this.value)"><small id=count></small><select aria-label="Playback speed" onchange="speed=+this.value;if(timer){stop();toggle()}">${[0.5, 1, 2, 4].map((v) => `<option ${v == speed ? "selected" : ""} value=${v}>${v}×</option>`).join("")}</select></div></section>
<section class=chat><div class="cap row"><h2 class=flex>${icon("chat")}Conversation</h2><small id=round></small></div><div class=feed></div><button class=jump onclick="seek(step<delivery?delivery:step<last?last:0)"></button></section></div>
<section class=metrics>${[
    ["battery", "Energy left for appliances", "m-left"],
    ["bolt", "Power in use", "m-power"],
    ["users", "Requests with power", "m-served"],
    ["bolt", "Critical needs covered", "m-critical"],
  ]
    .map(
      ([k, l, id]) =>
        `<div class="metric flex"><i>${icon(k)}</i><div><small>${l}</small><br><strong id=${id}></strong></div></div>`,
    )
    .join("")}</section>
<section class=panel><div class=row><h2>Final power plan</h2>${legend()}</div><p>Power used in each 15 minutes, with the appliances behind it. Select a column to jump to that time.</p>${timeline(model, true)}</section>`;
  $(".feed").innerHTML =
    ev.messages
      .map(
        ([round, who, m]) =>
          `<div class=msg>${portrait(names.indexOf(who))}<div><b>${safe(who)}</b><small>Round ${round}</small>${m
            .split(" · ")
            .map((part, i) =>
              i ? `<p class=quote>“${safe(part)}”</p>` : `<p>${safe(part)}</p>`,
            )
            .join("")}</div></div>`,
      )
      .join("") + resultCard();
  bindTips();
  paint();
}
// Plain-language ending of a replay, with the other version of the same run beside it.
function resultCard() {
  const ev = eventData,
    m = ev.metrics,
    items = current.home.appliances,
    short = (k) => ({ rules: "Rules", crew: "AI", you: "Your choices" })[k],
    who = (a) => safe(a.owner === SHARED ? a.name : `${a.owner}’s ${a.name}`),
    list = (found) => found.join(", ") || "None",
    pick = (...states) =>
      items
        .map((a, i) => [a, ev.results[i]])
        .filter(([, r]) => states.includes(r.status));
  const cut = pick("short", "eco").map(
    ([a, r]) =>
      `${who(a)} (${r.status === "short" ? `${a.shorter} of ${a.minutes} min` : "low setting"})`,
  );
  const without = pick("deferred", "impossible").map(([a]) => who(a));
  const critical = !m.critical
    ? ""
    : m.critical_served === m.critical
      ? " Every critical need was met."
      : ` <b>${m.critical - m.critical_served} of ${m.critical} critical needs went without power.</b>`;
  const other = Object.keys(current.results).find((k) => k !== model);
  return `<div class=result hidden><h3>Result: ${{ rules: "fixed rules", crew: "AI residents", you: `you as ${safe(current.player)}` }[model]}</h3>
<p><b>${m.served} of ${m.requests} requests got power.</b>${critical}</p>
<dl><dt>Ran as asked</dt><dd>${m.full} appliance${m.full === 1 ? "" : "s"}</dd><dt>Cut back</dt><dd>${list(cut)}</dd><dt>No power</dt><dd>${list(without)}</dd><dt>Energy</dt><dd>${wh(m.energy_wh)} of ${wh(ev.available_wh)} used</dd></dl>
${other ? versus(other, short, who) : `<p class=versus>${model === "rules" ? "This run has no AI version. To compare, create a new simulation and choose “Fixed rules, then live AI”." : "This run has no rules version to compare with."}</p>`}</div>`;
}
function versus(other, short, who) {
  const a = current.results[model][turn],
    b = current.results[other][turn],
    items = current.home.appliances,
    count = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
  const changed = items
    .map((x, i) => [x, a.results[i].status, b.results[i].status])
    .filter(([, x, y]) => x !== y);
  const lead = (key, word) => {
    const d = a.metrics[key] - b.metrics[key];
    return (
      d &&
      `${short(d > 0 ? model : other)} met ${count(Math.abs(d), word)} more.`
    );
  };
  const verdict = !changed.length
    ? "Both gave every appliance the same result."
    : [lead("critical_served", "critical need"), lead("served", "request")]
        .filter(Boolean)
        .join(" ") ||
      "Both met the same number of requests, but not in the same way.";
  const share = (x) => (x == null ? "—" : Math.round(100 * x) + "%");
  const row = (name, f) =>
    `<tr><th scope=row>${name}</th><td>${f(a.metrics)}</td><td>${f(b.metrics)}</td></tr>`;
  const total = (k) =>
    current.results[k].reduce((n, e) => n + e.metrics.served, 0);
  const steps = current.scenario.steps,
    say = (s) => OUTCOMES[s][1].toLowerCase();
  return `<div class=versus><h3>${short(model)} compared with ${short(other)}</h3><p><b>${verdict}</b></p>
<table><thead><tr><th></th><th scope=col>${short(model)}</th><th scope=col>${short(other)}</th></tr></thead><tbody>${row("Requests met", (x) => `${x.served} of ${x.requests}`)}${row("Critical needs met", (x) => `${x.critical_served} of ${x.critical}`)}${row("Ran as asked", (x) => x.full)}${row("Worst-off person got", (x) => share(x.lowest_resident))}${steps > 1 ? `<tr><th scope=row>All ${steps} outages</th><td>${total(model)} met</td><td>${total(other)} met</td></tr>` : ""}</tbody></table>
${changed.length ? `<p>What was different:</p><ul>${changed.map(([x, p, q]) => `<li>${who(x)}: <b>${say(p)}</b> with ${short(model)}, <b>${say(q)}</b> with ${short(other)}</li>`).join("")}</ul>` : ""}${turn ? "<p>After the first outage, the two versions can start with different battery levels.</p>" : ""}
<button onclick="model='${other}';step=Infinity;page(0)">See the ${short(other)} result</button></div>`;
}
function phaseStep(i) {
  const asks = eventData.messages.findIndex(([, who]) => names.includes(who));
  return [0, asks < 0 ? 0 : asks, delivery - 1, delivery][i];
}
const phaseAt = () =>
  step >= delivery
    ? 3
    : step === delivery - 1
      ? 2
      : step >= phaseStep(1) && phaseStep(1) > 0
        ? 1
        : 0;
function paintHousehold() {
  const ev = eventData,
    c = current.scenario,
    slots = ev.load.length,
    t = step - delivery,
    ended = t === slots,
    speaker = t < 0 ? ev.messages[step][1] : "";
  const used = ev.load.slice(0, Math.max(t, 0)).reduce((a, b) => a + b, 0) / 4;
  document.querySelectorAll(".phases button").forEach((b, i) => {
    b.className = i === phaseAt() ? "on" : i < phaseAt() ? "past" : "";
    b.toggleAttribute("aria-current", i === phaseAt());
  });
  document.querySelectorAll(".chip").forEach((el) => {
    const [state, text] = applianceState(+el.dataset.a, t);
    el.className = "chip " + state;
    el.querySelector("small").textContent = text;
  });
  document.querySelectorAll(".room-card").forEach((el) => {
    const i = +el.dataset.room,
      owner = i < 0 ? SHARED : names[i],
      now = ev.results.reduce(
        (n, r, j) =>
          n +
          (current.home.appliances[j].owner === owner && r.slots.includes(t)
            ? r.watts
            : 0),
        0,
      );
    const speaking = speaker === owner;
    el.classList.toggle("speaking", speaking);
    el.classList.toggle("powered", now > 0);
    el.querySelector(".room-now").textContent = speaking
      ? "Speaking"
      : t < 0 || ended
        ? ""
        : now
          ? watt(now)
          : "Idle";
  });
  const charge =
      ev.charge_trace?.[Math.max(0, t)] ??
      ev.charge_start - (used * 100) / c.efficiency,
    pct = c.battery_wh
      ? Math.max(0, Math.min(100, (100 * charge) / c.battery_wh))
      : 0;
  $(".fill").style.height = pct + "%";
  $(".floor-line").style.bottom = 100 - c.depth + "%";
  $(".cell").setAttribute("aria-valuenow", Math.round(pct));
  $("#charge").textContent =
    c.battery_wh && !["none", "generator"].includes(c.supply)
      ? Math.round(pct) + "%"
      : "No battery";
  $("#charge-text").textContent =
    `${wh(charge)} stored. ${ev.solar?.some(Boolean) || ev.generator?.some(Boolean) ? "Solar/generator supply included. " : ""}The last ${100 - c.depth}% is protected${c.reserve_wh ? `, plus ${wh(c.reserve_wh)} for emergencies` : ""}.`;
  if (!c.battery_wh || ["none", "generator"].includes(c.supply)) {
    $(".cell").hidden = true;
    $("#storage-label").textContent = "Power source";
    $("#charge-text").textContent = ["solar", "hybrid"].includes(c.supply)
      ? "No stored energy. Appliances depend on the available source output at each time."
      : "No battery storage is configured.";
  }
  const frame = t < 0 && ev.frames?.[step],
    has = (i) => (frame ? !!frame.plan[i] : !!ev.results[i].slots.length),
    critical = current.home.appliances
      .map((a, i) => [a, i])
      .filter(([a]) => a.priority === 3);
  $("#m-left").textContent = wh(ev.available_wh - used);
  $("#m-power").innerHTML =
    `${watt(ev.load[t] || 0)} <small>of ${watt(c.inverter)}</small>`;
  $("#m-served").innerHTML =
    `${ev.results.filter((_, i) => has(i)).length} <small>of ${ev.results.length}</small>`;
  $("#m-critical").innerHTML = critical.length
    ? `${critical.filter(([, i]) => has(i)).length} <small>of ${critical.length}</small>`
    : "None set";
  $("#phase").textContent = ended
    ? "Outage over"
    : t >= 0
      ? clock(t * 15)
      : ["Requests", "Negotiating", "Plan ready"][phaseAt()];
  $("#round").textContent =
    t >= 0 ? clock(t * 15) : "Round " + ev.messages[step][0];
  const feed = $(".feed");
  feed.querySelectorAll(".msg").forEach((el, i) => {
    el.hidden = i > step;
    el.classList.toggle("latest", i === step);
  });
  const latest = feed.children[Math.min(step, delivery - 1)];
  const card = $(".result");
  card.hidden = !ended;
  feed.scrollTop = ended
    ? card.offsetTop - 12
    : latest.offsetTop + latest.offsetHeight - feed.clientHeight + 16;
  const head = $(".playhead");
  head.hidden = t < 0;
  head.style.left = (100 * Math.max(t, 0)) / slots + "%";
  $("#play").innerHTML = timer
    ? "Ⅱ Pause"
    : step === last
      ? "Replay"
      : icon("play") + "Play";
  $(".jump").textContent =
    t < 0
      ? "Jump to power delivery →"
      : ended
        ? "↺ Back to the conversation"
        : "Skip to the result →";
  $("#count").textContent = step + 1 + " / " + (last + 1);
  $(".controls input").value = step;
}

// Stacked power columns above appliance lanes, on one time axis.
function timeline(k, interactive, showNotice = true) {
  const ev = current.results[k][turn],
    items = current.home.appliances,
    c = current.scenario,
    slots = ev.load.length;
  const top = Math.max(c.inverter, ...ev.load) * 1.08;
  const at = (t, p) =>
    items.reduce(
      (n, a, i) =>
        n +
        (a.priority === p && ev.results[i].slots.includes(t)
          ? ev.results[i].watts
          : 0),
      0,
    );
  const columns = ev.load
    .map((total, t) => {
      const parts = LEVELS.map((p) => [p, at(t, p)]).filter(([, w]) => w);
      const label = `${clock(t * 15)}: ${watt(total)}. ${parts.map(([p, w]) => PRIORITY[p] + " " + watt(w)).join(", ")}`;
      return `<${interactive ? "button" : "div"} class=column data-k="${k}" data-t="${t}" ${interactive ? `onclick="seek(delivery+${t})"` : ""} aria-label="${label}">${parts.map(([p, w]) => `<span class="p${p}" style="height:${(100 * w) / top}%"></span>`).join("")}</${interactive ? "button" : "div"}>`;
    })
    .join("");
  const hours = ev.hours || c.hours,
    every = Math.ceil(hours / 6),
    ticks = Array.from({ length: Math.ceil(hours) + 1 }, (_, h) =>
      Math.min(h, hours),
    )
      .filter((h) => h % every === 0 || h === hours)
      .map(
        (h) =>
          `<span style="left:${(100 * h) / hours}%">${clock(h * 60)}</span>`,
      )
      .join("");
  const total = hours * 60;
  const lanes = items
    .map((a, i) => {
      const r = ev.results[i],
        parts = spans(r.slots);
      const times = parts.length
        ? parts.length > 2
          ? `${parts.length} intervals from ${clock(parts[0][0])}`
          : parts.map(([s, e]) => clock(s) + "–" + clock(e)).join(", ")
        : "";
      return `<div class=lane-name>${applianceIcon(a.name)}<div><b>${safe(a.name)}</b><small>${safe(a.owner)}</small></div></div>
<div class=lane role=img aria-label="${times || "Not scheduled"}">${parts.map(([s, e]) => `<div class="p${a.priority} ${r.status}" title="${clock(s)}–${clock(e)} · ${watt(r.watts)}" style="left:${(100 * s) / total}%;width:calc(${(100 * (e - s)) / total}% - 2px)"></div>`).join("")}</div>
<div class="lane-result ${r.slots.length ? "" : "warning"}"><b>${outcome(a, r)}</b><small>${times}</small></div>`;
    })
    .join("");
  return `${showNotice ? sourceNoticeHTML(c, ev) : ""}<div class=timeline><div class="lane-name axis-name"><small>Power in use<br>Peak ${watt(Math.max(...ev.load))}</small></div>
<div class=plot><div class=limit style="bottom:${(100 * c.inverter) / top}%"></div><div class=columns>${columns}</div></div><div class=limit-name><small>Inverter limit<br>${watt(c.inverter)}</small></div>
<div></div><div class=axis>${ticks}</div><div></div>${lanes}
${interactive ? "<div class=playbox><div class=playhead hidden></div></div>" : ""}</div>`;
}
function bindTips() {
  let tip = $(".chart-tip");
  if (!tip) {
    tip = document.createElement("div");
    tip.className = "chart-tip";
    tip.hidden = true;
    document.body.append(tip);
  }
  tip.hidden = true;
  document.querySelectorAll(".column").forEach((el) => {
    const show = () => {
      const t = +el.dataset.t,
        ev = current.results[el.dataset.k][turn];
      tip.replaceChildren();
      const add = (tag, text) => {
        const n = document.createElement(tag);
        n.textContent = text;
        tip.append(n);
      };
      add("strong", watt(ev.load[t]));
      add("small", clock(t * 15) + "–" + clock(t * 15 + 15));
      current.home.appliances.forEach((a, i) => {
        if (ev.results[i].slots.includes(t))
          add(
            "p",
            `${watt(ev.results[i].watts)} · ${a.name}${a.owner === SHARED ? "" : " (" + a.owner + ")"}`,
          );
      });
      tip.hidden = false;
      const b = el.getBoundingClientRect();
      tip.style.left =
        Math.min(
          innerWidth - tip.offsetWidth - 8,
          Math.max(8, b.left + b.width / 2 - tip.offsetWidth / 2),
        ) + "px";
      tip.style.top =
        (b.top - tip.offsetHeight - 8 > 0
          ? b.top - tip.offsetHeight - 8
          : b.bottom + 8) + "px";
    };
    el.onpointerenter = el.onfocus = show;
    el.onpointerleave = el.onblur = () => (tip.hidden = true);
  });
}

// Compare page: headline numbers side by side, then what every appliance got.
const OUTCOMES = {
  full: ["●", "Full"],
  short: ["◐", "Shorter"],
  eco: ["▽", "Low"],
  deferred: ["✕", "None"],
  impossible: ["–", "Can't run"],
};
function householdCompare(showNotice = true) {
  const engines = Object.keys(current.results).sort().reverse(),
    m = engines.map((k) => householdStats(k, turn)),
    count = current.scenario.steps;
  const share = (x) => (x == null ? "—" : Math.round(100 * x) + "%");
  const rows = [
    ["Critical needs met", (x) => `${x.critical_served} of ${x.critical}`],
    ["Requests served", (x) => `${x.served} of ${x.requests}`],
    ["Served in full", (x) => x.full],
    ["Lowest share for one resident", (x) => share(x.lowest_resident)],
    ["Fairness (1 is equal)", (x) => x.fairness ?? "—"],
    ["Energy used", (x) => `${wh(x.energy_wh)} of ${wh(x.available_wh)}`],
    ["Peak power", (x) => watt(x.peak_w)],
    ["AI requests", (x) => x.calls || "None"],
  ];
  const head = engines
    .map((k) => `<th scope=col>${safe(label(k))}</th>`)
    .join("");
  const outages = Array.from({ length: count }, (_, i) => i);
  return `${showNotice ? sourceNoticeHTML(current.scenario, current.results[model][turn]) : ""}<section class=panel><h2>Outage ${turn + 1} at a glance</h2><div class=scroll><table class=compare><thead><tr><th></th>${head}</tr></thead><tbody>${rows.map(([name, f]) => `<tr><th scope=row>${name}</th>${m.map((x) => `<td>${f(x)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>
${engines.map((k) => (current.results[k][turn].approximate ? `<p>${safe(label(k))}: this is a large household. The number served is proven best, but slightly more full-length sessions may be possible.</p>` : "")).join("")}</section>
<section class=panel><h2>What each appliance got</h2><p>${Object.entries(
    OUTCOMES,
  )
    .map(([, [g, l]]) => g + " " + l)
    .join(
      " · ",
    )}</p><div class=scroll><table class=matrix><thead><tr><th rowspan=2 scope=col>Appliance</th>${engines.map((k) => `<th colspan=${count} scope=colgroup>${safe(label(k))}</th>`).join("")}</tr><tr>${engines.map(() => outages.map((i) => `<th scope=col class="${i === turn ? "now" : ""}">${i + 1}</th>`).join("")).join("")}</tr></thead><tbody>${current.home.appliances
    .map(
      (a, j) =>
        `<tr><th scope=row><i class="swatch p${a.priority}"></i>${safe(a.name)}<small>${safe(a.owner)}</small></th>${engines
          .map((k) =>
            outages
              .map((i) => {
                const s = current.results[k][i].results[j].status,
                  [g, l] = OUTCOMES[s];
                return `<td class="o-${s} ${i ? "" : "first"}" title="${safe(outcome(a, current.results[k][i].results[j]))}"><span aria-hidden=true>${g}</span><small>${l}</small></td>`;
              })
              .join(""),
          )
          .join("")}</tr>`,
    )
    .join("")}</tbody></table></div>${legend()}</section>
${engines.map((k) => `<section class=panel><div class=row><h2>${safe(label(k))} · Outage ${turn + 1}</h2><button onclick="model='${k}';step=0;page()">Replay</button></div>${timeline(k, false, false)}<details><summary>Negotiation transcript</summary>${current.results[k][turn].messages.map(([, n, x]) => `<p><b>${safe(n)}</b> · ${safe(x)}</p>`).join("")}</details></section>`).join("")}`;
}
