const pages = ["Simulation", "Households", "Run history", "Compare"];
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
  activePage = 0;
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
  const res = await fetch("/api/" + url, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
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
  if (current.source === "live") return "CrewAI · " + (current.model || "GPT-4o mini");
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
  page(tab);
}
function page(n = 0) {
  stop();
  activePage = n;
  $("nav").innerHTML = pages
    .map(
      (p, i) =>
        `<button class="${n == i ? "on" : ""}" onclick="page(${i})">${icon(["network", "home", "clock", "chart"][i])}${p}</button>`,
    )
    .join("");
  $("main").innerHTML =
    `<div class=row><div><h1>${["Simulation studio", ...pages.slice(1)][n]}</h1><p class=flex style="margin-top:5px">${icon("home")}<span id=family></span></p></div><div class=flex><button onclick="page(1)">${icon("settings")}Configure</button><button class=primary onclick="launch()">${icon("plus")}New simulation</button></div></div><div id=body></div><footer>${paid ? "Live AI enabled · " + safe(live.model || "") + " · Only live runs you start use the provider" : "Local workspace · Offline decisions and recorded study runs · No provider calls"}</footer>`;
  $("#family").textContent =
    current && !(n === 1 || n === 2)
      ? current.home.name + " · " + current.scenario.name + " · 2-hour outage"
      : "Your local workspace";
  const body = $("#body");
  if (n === 1) {
    body.innerHTML = ["homes", "cases"]
      .map(
        (kind, i) =>
          `<section class=panel><div class=row><h2>${i ? "Outage scenarios" : "Households & appliances"}</h2><button onclick="edit('${kind}')">+ Add ${i ? "scenario" : "household"}</button></div>${library[kind].map((x) => `<div class="listing row"><div><h2>${safe(x.name)}</h2><p>${i ? (x.study ? "Study" : "Household") + " · " + x.wh + " Wh · " + x.watts + " W · " + x.steps + " outages · " + policies[x.policy] : x.people.map((p) => safe(p.name) + " · " + safe(p.device) + " (" + p.watts + " W)").join(" / ")}</p></div><div class=buttons><button onclick="edit('${kind}',${x.id})">Edit</button><button onclick="edit('${kind}',${x.id},true)">Duplicate</button><button class=warning onclick="removeItem('${kind}',${x.id})">Delete</button></div></div>`).join("") || "<p>Add one to begin.</p>"}</section>`,
      )
      .join("");
    return;
  }
  if (n === 2) {
    body.innerHTML =
      `<section class=panel><h2>Saved runs</h2>${library.runs.map((r) => `<div class="listing row"><div><b>#${r.id} · ${safe(r.family)} / ${safe(r.name)}</b><p>${new Date(r.created).toLocaleString()} · ${r.models.map((m) => (m === "rules" ? "Rules" : r.source === "live" ? "CrewAI " + safe(r.model || "GPT-4o mini") : "CrewAI preview")).join(" + ")}</p></div><div class=buttons><button onclick="openRun(${r.id})">Replay</button><button onclick="openRun(${r.id},3)">Results</button><button class=warning onclick="removeItem('runs',${r.id})">Delete</button></div></div>`).join("") || "<p>No saved simulations yet.</p>"}</section>` +
      studyPicker();
    return;
  }
  if (!current) {
    body.innerHTML =
      '<section class=panel><h2>Start with a household</h2><p>Create a simulation or reopen a recorded run.</p><br><button onclick="launch()">Start simulation</button></section>' +
      studyPicker();
    return;
  }
  body.innerHTML = `<div class=toolbar><div class=actions><select aria-label="Agent engine" onchange="model=this.value;step=0;page(activePage)">${Object.keys(
    current.results,
  )
    .map((k) => option(k, label(k), model))
    .join(
      "",
    )}</select><select aria-label="Outage number" onchange="turn=+this.value;step=0;page(activePage)">${current.results[model].map((_, i) => option(i, "Outage " + (i + 1) + " of " + current.results[model].length, turn)).join("")}</select><small>${policies[current.scenario.policy]}</small></div><button onclick="page(${n === 0 ? 3 : 0})">${n === 0 ? "View results →" : "← Simulation"}</button></div><div id=stage></div>`;
  if (n === 3) {
    compareRuns();
    seriesOverview();
  } else {
    player();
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
    `<div class=toolbar><p>${current.source === "live" ? safe(current.model || "GPT-4o mini") + " · Saved response" : current.source === "recorded" ? "Recorded GPT-4o mini responses · Historical usage" : "Offline · Preview runs use scripted responses."} </p><div class=actions><button onclick="downloadRun()">Export JSON</button><button onclick="downloadRun(true)">Metrics CSV</button></div></div>
 <div class=grid style="grid-template-columns:repeat(auto-fit,minmax(min(390px,100%),1fr))">${models
   .map((k) => {
     const m = stats(k, turn);
     return `<section class=panel><div class=row><h2>${label(k)}</h2><button onclick="model='${k}';step=0;page()">Replay</button></div><br><h2>${m.served} of ${current.home.people.length} served · ${m.energy_wh} Wh used</h2><p>${m.full} full sessions · ${m.minimum} min minimum · Jain fairness ${m.fairness ?? "—"}</p><p>${m.repeated_cuts} repeat cuts · ${m.calls} provider calls · ${m.tokens} tokens</p>${schedule(k)}<details><summary>Negotiation transcript</summary>${current.results[k][turn].messages.map(([r, n, m]) => "<p><b>" + safe(n) + "</b> · " + safe(m) + "</p>").join("")}</details></section>`;
   })
   .join(
     "",
   )}</div><p>Bars show minutes from outage start. Jain fairness reaches 1 when everyone gets equal time. A repeat cut is a shortened session after another shortened session.</p>${studyPicker()}`;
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
  if (activePage === 0 && current) paint();
  const d = $("dialog");
  d.innerHTML = `<form><div class=row><h2>${title}</h2><button type=button onclick="this.closest('dialog').close()" aria-label="Close">✕</button></div>${contents}<p role=alert class=warning></p><br><button class=primary>${action}</button></form>`;
  const form = d.querySelector("form");
  form.onsubmit = async (e) => {
    e.preventDefault();
    const b = form.querySelector(".primary");
    b.disabled = true;
    b.textContent = "Working…";
    d.querySelector("[role=alert]").textContent = "";
    try {
      await submit(form);
      d.close();
    } catch (err) {
      d.querySelector("[role=alert]").textContent = err.message;
    } finally {
      b.disabled = false;
      b.textContent = action;
    }
  };
  d.showModal();
}
function field(k, title, v, min = 0, max = 100000, inc = 1) {
  const type = typeof v === "number" ? "number" : "text";
  return `<label>${title}<input required name="${k}" type="${type}" value="${safe(v)}" min="${min}" max="${max}" step="${inc}" maxlength="${k === "name" ? 24 : 32}"></label>`;
}
function addResident(
  p = {
    name: "",
    device: "Laptop",
    watts: 100,
    minimum: 30,
    earliest: 0,
    deadline: 120,
  },
) {
  const container = $("#people");
  if (container.children.length >= 6) return;
  container.insertAdjacentHTML(
    "beforeend",
    `<div class=personEditor><div class=row><b>Resident & device</b><button type=button onclick="this.closest('.personEditor').remove()">Remove</button></div><div class=fields>
 ${field("name", "Resident name", p.name)}${field("device", "Device", p.device)}${field("watts", "Power (W)", p.watts, 1, 10000)}
 ${field("minimum", "Minimum (min)", p.minimum, 15, 60, 15)}${field("earliest", "Earliest (min)", p.earliest, 0, 60, 15)}${field("deadline", "Deadline (min)", p.deadline, 60, 120, 15)}</div>
 <label><input type=checkbox style="width:auto" name=essential ${p.essential ? "checked" : ""}> Essential request</label></div>`,
  );
}
function readFields(node) {
  return Object.fromEntries(
    Array.from(node.querySelectorAll("input,select")).map((el) => [
      el.name,
      el.type === "number"
        ? +el.value
        : el.type === "checkbox"
          ? el.checked
          : el.value,
    ]),
  );
}
function edit(kind, id, copy = false) {
  let home = kind === "homes",
    x = library[kind].find((item) => item.id === id) || {
      name: "",
      wh: 300,
      reserve: 0,
      watts: 200,
      steps: 1,
      study: true,
      policy: "counter",
      people: [],
    };
  dialog(
    (id && !copy ? "Edit " : "New ") + (home ? "household" : "outage scenario"),
    `<label>Name<input name=title required maxlength=60 value="${safe(x.name + (copy ? " copy" : ""))}"></label>
 ${
   home
     ? `<p>Each person requests 60 minutes. Minimum is the shortest useful session. Times start at minute zero of the outage. Allow at least 60 minutes per window.</p><br><div id=people></div><button type=button onclick="addResident()">+ Add resident (up to 6)</button>`
     : `<label>Simulation mode<select name=mode>${option(1, "Study · 100 W per appliance", +x.study)}${option(0, "Household · Custom wattages", +x.study)}</select></label>
 <div class=fields>${field("wh", "Battery (Wh)", x.wh)}${field("reserve", "Keep unused (Wh)", x.reserve)}${field("watts", "Peak power (W)", x.watts, 1)}${field("steps", "Outages", x.steps, 1, 12)}</div>
 <label>Negotiation strategy<select name=policy>${Object.entries(policies)
   .map(([k, l]) => option(k, l, x.policy))
   .join(
     "",
   )}</select></label><p>Each outage starts with the same battery. Memory raises a resident’s minimum to one hour after two consecutive cuts.</p>`
 }`,
    "Save " + (home ? "household" : "scenario"),
    async (form) => {
      const data = readFields(form);
      let item = home
        ? {
            name: data.title,
            people: Array.from(form.querySelectorAll(".personEditor")).map(
              readFields,
            ),
          }
        : {
            name: data.title,
            wh: data.wh,
            reserve: data.reserve,
            watts: data.watts,
            steps: data.steps,
            study: data.mode === "1",
            policy: data.policy,
          };
      await api(
        kind + (id && !copy ? "/" + id : ""),
        id && !copy ? "PUT" : "POST",
        item,
      );
      await refresh();
      page(1);
    },
  );
  if (home) (x.people.length ? x.people : [undefined]).forEach(addResident);
}
async function removeItem(kind, id) {
  if (
    !confirm(
      kind === "runs"
        ? "Permanently delete this saved run?"
        : "Delete this entry? Existing runs keep their own copy.",
    )
  )
    return;
  await api(kind + "/" + id, "DELETE");
  if (kind === "runs" && id === runId) current = null;
  await refresh();
  page(activePage);
}
function launch() {
  if (!library.homes.length || !library.cases.length) {
    page(1);
    notice("Add a household and an outage scenario first.");
    return;
  }
  dialog(
    "New simulation",
    `<label>Household<select name=home>${library.homes.map((h) => option(h.id, h.name + " · " + h.people.length + " residents", null)).join("")}</select></label>
 <label>Outage scenario<select name=scenario>${library.cases.map((c) => option(c.id, c.name + " · " + (c.wh - c.reserve) + " Wh · " + c.watts + " W", null)).join("")}</select></label>
 <label>Agent model<select name=engine><option value=both>Compare both · matched inputs</option><option value=rules>Rule-based</option><option value=crew>CrewAI · Scripted preview</option>${paid ? "<option value=live>Rules + live CrewAI · " + safe(live.model || "GPT-4o mini") + "</option>" : ""}</select></label>
 <p>CrewAI runs resident tasks with a scripted maximum-duration response. For real GPT-4o mini decisions open Run history → Recorded experiments.</p><br><p id=hint></p>`,
    "Run & save",
    async (form) => {
      const v = readFields(form);
      if (
        v.engine === "live" &&
        !confirm(
          "This sends simulation inputs to " +
            (live.service || "OpenAI") +
            ". It uses your API quota and may incur charges on a paid account. Runs with many conflicts can take over a minute. Continue?",
        )
      )
        return;
      const saved = await api("runs", "POST", {
        home: +v.home,
        scenario: +v.scenario,
        engine: v.engine,
      });
      await refresh();
      await openRun(saved.id);
    },
  );
  const form = $("dialog form");
  form.onchange = () => {
    const v = readFields(form),
      c = library.cases.find((c) => c.id == v.scenario),
      h = library.homes.find((h) => h.id == v.home);
    const error =
      c.study && h.people.some((p) => p.watts !== 100)
        ? "Choose household mode for custom wattages."
        : v.engine !== "rules" && !["memory", "counter"].includes(c.policy)
          ? "Select rule-based or a counteroffer scenario."
          : "";
    $("#hint").textContent =
      error ||
      policies[c.policy] +
        " · " +
        c.steps +
        " outage(s) · " +
        h.people.reduce((a, p) => a + p.watts, 0) +
        " Wh requested";
    form.querySelector(".primary").disabled = !!error;
  };
  form.onchange();
}
async function init() {
  live = await api("mode");
  paid = live.live;
  await refresh();
  if (library.runs.length) await openRun(library.runs[0].id);
  else if (library.homes.length && library.cases.length) {
    const h = library.homes.at(-1),
      c = library.cases.at(-1);
    if (
      c.reserve <= c.wh &&
      (!c.study || h.people.every((p) => p.watts === 100))
    ) {
      const run = await api("runs", "POST", {
        home: h.id,
        scenario: c.id,
        engine: "rules",
      });
      await refresh();
      await openRun(run.id);
    } else page();
  } else page();
}
init();

function seriesOverview() {
  const summary = document.createElement("section");
  summary.className = "panel";
  summary.innerHTML =
    "<h2>Across all outages</h2><p>Each bar shows total minutes delivered. A zero-minute outage counts as a denial.</p>";
  for (const [k, events] of Object.entries(current.results)) {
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
