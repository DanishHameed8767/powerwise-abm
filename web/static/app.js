const pages = [
  "Simulation",
  "My household",
  "History",
  "Results",
  "My power plan",
  "Electricity costs",
];
const policies = {
  direct: "Original requests only",
  once: "One offer",
  refill: "One offer + full-hour refill",
  counter: "Counteroffers",
  memory: "Counteroffers with memory",
  informed: "Fully informed optimizer",
};
let paid = false,
  live = {},
  library,
  current,
  model,
  turn = 0,
  runId,
  activePage = 4;
const safe = (v) =>
  String(v)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
function notice(msg) {
  let t = document.createElement("div");
  t.className = "toast";
  t.setAttribute("role", "alert");
  t.textContent = msg;
  document.body.append(t);
  setTimeout(() => t.remove(), 6000);
}
async function api(url, method = "GET", data) {
  let res;
  try {
    res = await fetch("/api/" + url, {
      method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
  } catch (_) {
    throw Error(
      t(
        "Cannot reach PowerWise. Start the local server and try again.",
        "پاور وائز سے رابطہ نہیں ہو سکا۔ مقامی سرور چلائیں اور دوبارہ کوشش کریں۔",
      ),
    );
  }
  if (res.headers.get("X-PowerWise-Offline")) offlineMode = true;
  if (res.status === 204) return;
  if (!res.ok) {
    let err = await res
      .json()
      .catch(() => ({ detail: "Simulation failed. Check the server log." }));
    throw Error(
      Array.isArray(err.detail)
        ? err.detail
            .map((x) => x.loc.slice(1).join(" ") + ": " + x.msg)
            .join(" · ")
        : err.detail,
    );
  }
  return res.json();
}
window.addEventListener("unhandledrejection", (e) => notice(e.reason.message));
async function refresh() {
  library = await api("library");
  library.bills ||= [];
  writeLocal("powerwise-library", library);
}
function option(k, label, v) {
  return (
    '<option value="' +
    safe(k) +
    '" ' +
    (v == k ? "selected" : "") +
    ">" +
    safe(label) +
    "</option>"
  );
}
function label(k) {
  if (k === "rules") return "Rule-based";
  if (k === "you")
    return `You as ${current.player} · others ${current.model ? "AI" : "rules"}`;
  if (current.source === "live")
    return "CrewAI · " + (current.model || "GPT-4o mini");
  return current.source === "recorded"
    ? "CrewAI · Recorded GPT-4o mini"
    : "CrewAI · Scripted preview";
}
async function openRun(id, tab = 0) {
  const data = await api(id < 0 ? "study/" + -id : "runs/" + id);
  runId = id;
  current = data;
  model = data.results.rules ? "rules" : "crew";
  turn = step = 0;
  try {
    localStorage.setItem("powerwise-last-run", JSON.stringify({ id, data }));
  } catch (_) {}
  if (data.mode === "household") {
    lastHousehold = { id, data };
    writeLocal("powerwise-household-run", lastHousehold);
  }
  page(tab);
}
function page(n = 0) {
  stop();
  activePage = n;
  const navPages = [4, 1, 0, 2, 5];
  $("nav").innerHTML = navPages
    .map(
      (i) =>
        `<button class="${n === i || (n === 3 && i === 0) ? "on" : ""}" ${n === i ? 'aria-current="page"' : ""} aria-label="${navTitle(i)}" onclick="page(${i})">${icon(["network", "home", "clock", "chart", "bolt", "chart"][i])}<span class=nav-long>${navTitle(i)}</span><span class=nav-short>${navShort(i)}</span></button>`,
    )
    .join("");
  $("main").innerHTML =
    `<div class="row page-heading"><div><p class=eyebrow>${t("HOUSEHOLD ENERGY, MADE SIMPLE", "گھر کی بجلی کی آسان منصوبہ بندی")}</p><h1>${navTitle(n)}</h1><p class=flex style="margin-top:8px"><span id=family></span></p></div><div class="flex top-actions">${n === 4 || n === 5 ? "" : `<button class=primary onclick="launch()">${icon("plus")}${t("Make a power plan", "بجلی کا منصوبہ بنائیں")}</button>`}</div></div><div id=body></div><footer><span>${offlineMode ? t("Saved offline view · reconnect to make changes", "محفوظ شدہ منصوبہ · تبدیلی کے لیے رابطہ بحال کریں") : paid ? "Local workspace · CrewAI available · " + safe(live.model || "") : t("Local workspace · Rules work without an AI key", "مقامی ورک اسپیس · قواعد کے لیے AI کی ضرورت نہیں")}</span><span><a href="/docs" target="_blank" rel="noopener">API docs</a> · <button class=text-button onclick="showHelp()">${t("How it works", "یہ کیسے کام کرتا ہے")}</button> · <button class=text-button onclick="clearOffline()">${t("Clear offline copy", "آف لائن نقل مٹائیں")}</button></span></footer>`;
  $("main").setAttribute("aria-busy", "false");
  $("main").classList.toggle("research", n === 0 || n === 3);
  $("main").setAttribute(
    "dir",
    n === 0 || n === 3 ? "ltr" : language === "ur" ? "rtl" : "ltr",
  );
  $("#family").textContent =
    current && !(n === 1 || n === 2)
      ? current.home.name +
        " · " +
        current.scenario.name +
        (realistic()
          ? ` · ${current.results[model]?.[turn]?.start || current.scenario.start} for ${current.results[model]?.[turn]?.hours || current.scenario.hours} h`
          : " · 2-hour outage")
      : "Your local workspace";
  const body = $("#body");
  if (n === 4) return homePage(body);
  if (n === 5) return costsPage(body);
  if (n === 1) {
    body.innerHTML =
      `<section class=setup-banner><div><h2>${t("A few details. A plan that fits your home.", "گھر کی چند تفصیلات سے بہتر منصوبہ بنائیں۔")}</h2><p>${t("Set up your family, appliances, backup and outage times in four short steps.", "چار آسان مراحل میں گھر، آلات، بیک اپ اور بجلی جانے کے اوقات درج کریں۔")}</p></div><button class=primary onclick="startSetup()">${t("Set up my home", "میرا گھر ترتیب دیں")}</button></section>` +
      ["homes", "cases"]
        .map(
          (kind, i) =>
            `<section class=panel><div class=row><h2>${i ? "Outage scenarios" : "Households & appliances"}</h2><button onclick="edit('${kind}')">+ Add ${i ? "scenario" : "household"}</button></div>${library[kind].map((x) => `<div class="listing row"><div><h2>${safe(x.name)}</h2><p>${libraryLine(kind, x)}</p></div><div class=buttons><button onclick="startSetup(${kind === "homes" ? x.id : selectedPair()[0]?.id},${kind === "cases" ? x.id : selectedPair()[1]?.id})">${t("Edit setup", "تفصیلات بدلیں")}</button><button onclick="edit('${kind}',${x.id},true)">Duplicate</button><button class=warning onclick="removeItem('${kind}',${x.id})">Delete</button></div></div>`).join("") || "<p>Add one to begin.</p>"}</section>`,
        )
        .join("");
    return;
  }
  if (n === 2) {
    body.innerHTML =
      `<section class=panel><h2>Saved runs</h2>${library.runs.map((r) => `<div class="listing row"><div><b>#${r.id} · ${safe(r.family)} / ${safe(r.name)}</b><p>${new Date(r.created).toLocaleString(undefined, { timeZone: "Asia/Karachi" })} · ${r.mode === "household" ? "" : "Older one-hour model · "}${r.models.map((m) => (m === "rules" ? "Rules" : m === "you" ? "Played by a person" : r.source === "live" ? "CrewAI " + safe(r.model || "GPT-4o mini") : "CrewAI preview")).join(" + ")}</p></div><div class=buttons><button onclick="openRun(${r.id})">Replay</button><button onclick="openRun(${r.id},3)">Results</button><button class=warning onclick="removeItem('runs',${r.id})">Delete</button></div></div>`).join("") || "<p>No saved simulations yet.</p>"}</section>` +
      studyPicker();
    return;
  }
  if (!current) {
    body.innerHTML =
      `<section class="panel empty-state"><div class=empty-icon>${icon("network")}</div><h2>See how your household shares power</h2><p>Watch requests become a power plan. Use fixed rules, compare live CrewAI residents, or take a resident’s place.</p><div class=actions><button class=primary onclick="launch()">Start a simulation</button><button onclick="startPlay()">Play as a resident</button></div><details><summary>About rules and CrewAI</summary><p>Both use the same scheduler and physical constraints. Rules make local decisions. CrewAI asks one AI agent per resident to offer changes.${paid ? " Live AI is configured." : " Live AI is currently unavailable. Configure a provider key in .env and restart the server to enable it."}</p></details></section>` +
      studyPicker();
    return;
  }
  body.innerHTML = `<div class="actions simulation-actions"><button onclick="describeNeed()">${icon("chat")}Say what you need</button><button onclick="startPlay()">${icon("users")}Play as a resident</button><span class=helper>Rules and CrewAI share the same scheduler.</span></div><div class=toolbar><div class=actions><select aria-label="Agent engine" onchange="model=this.value;step=0;page(activePage)">${Object.keys(
    current.results,
  )
    .map((k) => option(k, label(k), model))
    .join(
      "",
    )}</select><select aria-label="Outage number" onchange="turn=+this.value;step=0;page(activePage)">${current.results[model].map((_, i) => option(i, "Outage " + (i + 1) + " of " + current.results[model].length, turn)).join("")}</select><small>${realistic() ? `Battery starts at ${current.results[model][turn].charge_start} Wh${current.scenario.fairness ? " · Fairness on" : ""}` : policies[current.scenario.policy]}</small></div><button onclick="page(${n === 0 ? 3 : 0})">${n === 0 ? "View results →" : "← Simulation"}</button></div><div id=stage></div>`;
  if (n === 3) {
    compareRuns();
    seriesOverview();
  } else {
    player();
    if (realistic()) return;
    $("#body").insertAdjacentHTML(
      "beforeend",
      "<section class=panel><h2>Device schedule</h2>" +
        schedule(model) +
        "</section>",
    );
  }
}
async function showStudy(btn) {
  const data = await api("cohort");
  const panel = btn.closest("section");
  const render = (k) => {
    const [served, full, minutes] = data.totals[k];
    return (
      "<p><b>" +
      (k === "rules" ? "Rules" : "CrewAI") +
      "</b> · " +
      served +
      " of 96 requests served · " +
      full +
      " full sessions · " +
      minutes +
      " minutes</p>"
    );
  };
  panel.insertAdjacentHTML(
    "beforeend",
    `<br><h2>Matched service difference</h2>
 ${render("rules")}${render("crew")}
 <p>CrewAI minus rules · ${data.mean.toFixed(2)} percentage points, paired 95% interval [${data.lower.toFixed(2)}, ${data.upper.toFixed(2)}]. Each household contributes one matched outage.</p>
 <br><div class=actions>${data.pairs.map((p) => '<button onclick="openRun(-' + p.seed + ',3)">' + p.seed + " · " + (p.difference > 0 ? "+" : "") + p.difference + " pp</button>").join("")}</div>`,
  );
  btn.remove();
}
function studyPicker() {
  return `<section class=panel><h2>Recorded CrewAI experiments</h2><p>24 matched households · Original GPT-4o mini decisions and rule-based schedules. Recorded usage is historical.</p><br><div class=actions><select id=seed aria-label="Experiment seed">${Array.from({ length: 24 }, (_, i) => option(i + 2000, "Household " + (2000 + i), i + 2000)).join("")}</select><button onclick="openRun(-$('#seed').value,3)">Compare recorded pair</button><button onclick="taskReplay(this)">Run CrewAI with saved replies</button><button onclick="showStudy(this)">All 24 results</button></div></section>`;
}
async function taskReplay(btn) {
  btn.disabled = true;
  btn.textContent = "Checking decisions…";
  const id = +$("#seed").value;
  try {
    const data = await api("study/" + id + "?verify=true");
    current = data;
    runId = -id;
    model = "crew";
    step = turn = 0;
    page(0);
    notice("CrewAI reproduced the recorded schedule offline.");
  } finally {
    btn.disabled = false;
    btn.textContent = "Run CrewAI with saved replies";
  }
}
function schedule(k) {
  let ev = current.results[k][turn];
  return current.home.people
    .map((p, i) => {
      const len = ev.lengths[i] * 15,
        start = ev.starts[i] * 15;
      return `<div class="row listing"><div><b>${safe(p.name)} · ${safe(p.device)}</b><p>${p.watts} W · Minimum ${p.minimum} min</p></div><div class=progress><div style="margin-left:${start / 1.2}%;width:${len / 1.2}%;background:${k === "rules" ? "#6845ec" : "#008676"}"></div></div><strong>${len ? start + "–" + (start + len) + " min" : "Deferred"}</strong></div>`;
    })
    .join("");
}
function stats(k, i) {
  if (realistic()) return householdStats(k, i);
  const ev = current.results[k][i],
    mins = ev.lengths.map((n) => n * 15),
    sum = mins.reduce((a, b) => a + b, 0);
  return {
    model: k,
    outage: i + 1,
    served: mins.filter(Boolean).length,
    full: mins.filter((n) => n === 60).length,
    minutes: sum,
    minimum: Math.min(...mins),
    energy_wh: ev.load.reduce((a, b) => a + b, 0) / 4,
    fairness: sum
      ? +(
          sum ** 2 /
          (mins.length * mins.reduce((a, b) => a + b * b, 0))
        ).toFixed(3)
      : null,
    repeated_cuts: mins.filter(
      (m, j) =>
        m > 0 &&
        m < 60 &&
        i &&
        [1, 2, 3].includes(current.results[k][i - 1].lengths[j]),
    ).length,
    calls: ev.calls || 0,
    tokens: ev.tokens || 0,
  };
}
function compareRuns() {
  const models = Object.keys(current.results).sort().reverse();
  $("#stage").innerHTML =
    `<div class=toolbar><p>${current.source === "live" ? safe(current.model || "GPT-4o mini") + " · Saved response" : current.source === "recorded" ? "Recorded GPT-4o mini responses · Historical usage" : realistic() ? (current.player ? `Played as ${safe(current.player)} · No AI used` : "Fixed rules · No AI used") : "Offline · Preview runs use scripted responses."} </p><div class=actions><button onclick="downloadRun()">Export JSON</button><button onclick="downloadRun(true)">Metrics CSV</button></div></div>
 ${
   realistic()
     ? householdCompare()
     : `<div class=grid style="grid-template-columns:repeat(auto-fit,minmax(min(390px,100%),1fr))">${models
         .map((k) => {
           const m = stats(k, turn);
           return `<section class=panel><div class=row><h2>${label(k)}</h2><button onclick="model='${k}';step=0;page()">Replay</button></div><br><h2>${m.served} of ${current.home.people.length} served · ${m.energy_wh} Wh used</h2><p>${m.full} full sessions · ${m.minimum} min minimum · Jain fairness ${m.fairness ?? "—"}</p><p>${m.repeated_cuts} repeat cuts · ${m.calls} provider calls · ${m.tokens} tokens</p>${schedule(k)}<details><summary>Negotiation transcript</summary>${current.results[k][turn].messages.map(([r, n, m]) => "<p><b>" + safe(n) + "</b> · " + safe(m) + "</p>").join("")}</details></section>`;
         })
         .join("")}</div>`
 }<p>${realistic() ? "Both versions start from the same first outage. Later outages can differ because each version drains its own battery. Fairness compares the share of requests served per resident and reaches 1 when all shares are equal." : "Bars show minutes from outage start. Jain fairness reaches 1 when everyone gets equal time. A repeat cut is a shortened session after another shortened session."}</p>${realistic() ? "<div></div>" : studyPicker()}`;
  if (realistic()) bindTips();
}
function downloadRun(csv = false) {
  let data = JSON.stringify(current, null, 2);
  if (csv) {
    const rows = Object.keys(current.results).flatMap((k) =>
      current.results[k].map((_, i) => stats(k, i)),
    );
    data = [Object.keys(rows[0]), ...rows.map(Object.values)]
      .map((row) => row.join(","))
      .join("\n");
  }
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([data], { type: csv ? "text/csv" : "application/json" }),
  );
  a.download = "PowerWise-" + runId + (csv ? ".csv" : ".json");
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

function dialog(title, contents, action, submit) {
  stop();
  if (activePage === 0 && current && eventData && $("#stage")) paint();
  const d = $("dialog");
  d.innerHTML = `<form><div class="row dialog-heading"><h2 id=dialog-title>${title}</h2><button type=button onclick="this.closest('dialog').close()" aria-label="Close">✕</button></div>${contents}<p role=alert class=warning></p><br><button class=primary>${action}</button></form>`;
  const form = d.querySelector("form");
  form.onsubmit = async (e) => {
    e.preventDefault();
    const b = form.querySelector(".primary");
    b.disabled = true;
    b.textContent = "Working…";
    d.querySelector("[role=alert]").textContent = "";
    try {
      await submit(form);
      // A submit handler may already have opened the next dialog.
      if (d.contains(form)) d.close();
    } catch (err) {
      d.querySelector("[role=alert]").textContent = err.message;
    } finally {
      b.disabled = false;
      b.textContent = action;
    }
  };
  if (!d.open) d.showModal();
  d.scrollTop = 0;
}
function field(k, title, v, min = 0, max = 100000, inc = 1) {
  const type = typeof v === "number" ? "number" : "text";
  return `<label>${title}<input required name="${k}" type="${type}" value="${safe(v)}" min="${min}" max="${max}" step="${inc}" maxlength="${k === "name" ? 24 : 32}"></label>`;
}
function readFields(node) {
  return Object.fromEntries(
    Array.from(
      node.querySelectorAll("input[name],select[name],textarea[name]"),
    ).map((el) => [
      el.name,
      el.type === "number"
        ? +el.value
        : el.type === "checkbox"
          ? el.checked
          : el.value,
    ]),
  );
}
async function removeItem(kind, id) {
  if (
    !confirm(
      kind === "runs"
        ? "Permanently delete this saved run?"
        : kind === "homes"
          ? "Delete this household and its bill diary? Saved runs keep their own copy."
          : "Delete this entry? Existing runs keep their own copy.",
    )
  )
    return;
  await api(kind + "/" + id, "DELETE");
  if (kind === "runs" && id === runId) {
    current = null;
    localStorage.removeItem("powerwise-last-run");
  }
  await refresh();
  page(activePage);
}
async function init() {
  applyLanguage();
  try {
    live = await api("mode");
    paid = live.live;
    await refresh();
    const saved = readLocal("powerwise-last-run", null);
    if (saved && library.runs.some((r) => r.id === saved.id)) {
      current = await api("runs/" + saved.id);
      runId = saved.id;
      model = current.results.rules ? "rules" : "crew";
    }
    writeLocal("powerwise-library", library);
  } catch (err) {
    library = readLocal("powerwise-library", null);
    const saved = readLocal("powerwise-last-run", null);
    if (!library) {
      $("main").setAttribute("aria-busy", "false");
      $("main").innerHTML =
        `<section class="panel empty-state"><h1>PowerWise is unavailable</h1><p>${safe(err.message)}</p><button class=primary onclick="location.reload()">Try again</button></section>`;
      return;
    }
    offlineMode = true;
    paid = false;
    if (saved) {
      current = saved.data;
      runId = saved.id;
      model = current.results.rules ? "rules" : "crew";
    }
  }
  library.bills ||= [];
  page(4);
  if ("serviceWorker" in navigator)
    navigator.serviceWorker.register("/sw.js").catch(() => {});
}
init();

function seriesOverview() {
  const summary = document.createElement("section");
  summary.className = "panel";
  summary.innerHTML =
    "<h2>Across all outages</h2><p>" +
    (realistic()
      ? "Each bar shows the share of requests that got power."
      : "Each bar shows total minutes delivered. A zero-minute outage counts as a denial.") +
    "</p>";
  for (const [k, events] of Object.entries(current.results)) {
    if (realistic()) {
      summary.insertAdjacentHTML("beforeend", householdSeries(k, events));
      continue;
    }
    const totals = current.home.people.map((person, i) => {
      let streak = 0,
        longest = 0,
        total = 0,
        missed = 0;
      for (const ev of events) {
        const n = ev.lengths[i];
        total += 15 * n;
        streak = n ? 0 : streak + 1;
        if (!n) missed++;
        longest = Math.max(streak, longest);
      }
      return { person, total, missed, longest };
    });
    const sum = totals.reduce((a, x) => a + x.total, 0);
    const sumSquares = totals.reduce((a, x) => a + x.total ** 2, 0);
    const fairness = sum
      ? ((sum * sum) / (totals.length * sumSquares)).toFixed(3)
      : "—";
    summary.insertAdjacentHTML(
      "beforeend",
      `<br><h2>${label(k)} · ${events.length} outages · Jain fairness ${fairness}</h2>` +
        totals
          .map(
            (x) => `
  <div class="row listing"><div><b>${safe(x.person.name)}</b><p>${x.missed} missed · Longest denial streak ${x.longest}</p></div>
  <div class=progress><div style="width:${(100 * x.total) / (60 * events.length)}%;background:${k === "rules" ? "#6345ed" : "#008676"}"></div></div>
  <strong>${x.total} min</strong></div>`,
          )
          .join(""),
    );
  }
  $("#stage").insertBefore(summary, $("#stage").lastElementChild);
}
