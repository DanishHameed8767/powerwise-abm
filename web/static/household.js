// Realistic households: many appliances per resident, clock times, a battery that carries over.
const SHARED = "Shared";
const PRIORITY = { 3: "Critical", 2: "Important", 1: "Flexible" };
const realistic = () => current.mode === "household";
function clock(minutes) {
  const [h, m] = current.scenario.start.split(":").map(Number),
    t = (h * 60 + m + minutes) % 1440;
  return (
    String(Math.floor(t / 60)).padStart(2, "0") +
    ":" +
    String(t % 60).padStart(2, "0")
  );
}
// Group 15-minute slots into [start, end] minutes.
function spans(slots) {
  const out = [];
  for (const s of slots) {
    if (out.length && out.at(-1)[1] === s * 15) out.at(-1)[1] += 15;
    else out.push([s * 15, s * 15 + 15]);
  }
  return out;
}
function outcome(a, r) {
  return {
    full: "Full request",
    short: `Shortened to ${a.shorter} min`,
    eco: `Low setting, ${a.eco_watts} W`,
    deferred: "No power left for it",
    impossible: "Cannot run in this outage",
  }[r.status];
}
function householdStats(k, i) {
  const ev = current.results[k][i];
  return {
    model: k,
    outage: i + 1,
    ...ev.metrics,
    available_wh: ev.available_wh,
    battery_start_wh: ev.charge_start,
    battery_end_wh: ev.charge_end,
    calls: ev.calls,
    tokens: ev.tokens,
  };
}
function householdSeries(k, events) {
  const rows = [...current.home.people.map((p) => p.name), SHARED]
    .map((name) => {
      const own = current.home.appliances
        .map((a, i) => [a, i])
        .filter(([a]) => a.owner === name);
      if (!own.length) return "";
      const asked = own.length * events.length,
        got = events.reduce(
          (n, ev) => n + own.filter(([, i]) => ev.results[i].slots.length).length,
          0,
        ),
        missed = own
          .filter(([, i]) => events.every((ev) => !ev.results[i].slots.length))
          .map(([a]) => a.name);
      return `<div class="row listing"><div><b>${safe(name)}</b><p>${missed.length ? "Never powered: " + safe(missed.join(", ")) : "Every appliance ran at least once"}</p></div><div class=progress><div style="width:${(100 * got) / asked}%"></div></div><strong>${got} of ${asked}</strong></div>`;
    })
    .join("");
  return `<br><h2>${label(k)} · ${events.length} outage${events.length > 1 ? "s" : ""}</h2><p>Battery at the start of each outage: ${events.map((e) => e.charge_start + " Wh").join(" → ")}</p>${rows}`;
}

function addPerson(p = { name: "", role: "" }) {
  const box = $("#people");
  if (box.children.length >= 6) return;
  box.insertAdjacentHTML(
    "beforeend",
    `<div class=personEditor><div class=row><b>Resident</b><button type=button onclick="this.closest('.personEditor').remove();owners()">Remove</button></div><div class=fields><label>Name<input name=name required maxlength=24 value="${safe(p.name)}" oninput="owners()"></label><label>Situation (optional)<input name=role maxlength=80 placeholder="Student with an exam" value="${safe(p.role)}"></label></div></div>`,
  );
}
// Follow renamed residents so their appliances stay with them.
function owners() {
  const inputs = [...document.querySelectorAll("#people [name=name]")];
  const renamed = Object.fromEntries(
    inputs.map((i) => [i.dataset.old, i.value.trim()]),
  );
  document.querySelectorAll("#appliances [name=owner]").forEach((s) => {
    const v = renamed[s.value] || s.value;
    const list = [SHARED, ...inputs.map((i) => i.value.trim()).filter(Boolean)];
    s.innerHTML = list.map((n) => option(n, n, v)).join("");
  });
  inputs.forEach((i) => (i.dataset.old = i.value.trim()));
}
function addAppliance(a) {
  const box = $("#appliances");
  if (box.children.length >= 16) return;
  const fresh = !a;
  a = {
    name: "",
    owner: SHARED,
    watts: 60,
    minutes: 60,
    priority: 2,
    earliest: 0,
    deadline: 720,
    shorter: 0,
    eco_watts: 0,
    surge: 0,
    interruptible: false,
    ...a,
  };
  box.insertAdjacentHTML(
    "beforeend",
    `<details class=personEditor ${fresh ? "open" : ""}><summary>${summaryLine(a)}</summary><div class=fields>
<label>Appliance<input name=name required maxlength=32 value="${safe(a.name)}"></label>
<label>Used by<select name=owner>${option(a.owner, a.owner, a.owner)}</select></label>
<label>Priority<select name=priority>${[3, 2, 1].map((n) => option(n, PRIORITY[n], a.priority)).join("")}</select></label>
${field("watts", "Power (W)", a.watts, 1, 10000)}${field("minutes", "Running time (min)", a.minutes, 15, 720, 15)}
${field("earliest", "Not before (min into outage)", a.earliest, 0, 705, 15)}${field("deadline", "Finish by (min into outage)", a.deadline, 15, 720, 15)}
${field("shorter", "Shortest useful time (0 = none)", a.shorter, 0, 705, 15)}${field("eco_watts", "Low setting W (0 = none)", a.eco_watts, 0, 10000)}${field("surge", "Start-up surge W (0 = none)", a.surge, 0, 30000)}</div>
<label><input type=checkbox style="width:auto" name=interruptible ${a.interruptible ? "checked" : ""}> Can run in separate intervals</label>
<button type=button onclick="this.closest('.personEditor').remove()">Remove appliance</button></details>`,
  );
  owners();
}
// Typical values to start from. The label on the appliance is always better.
const PRESETS = {
  Fan: { watts: 75, minutes: 240, priority: 2, eco_watts: 40 },
  "LED lights": { watts: 40, minutes: 240, priority: 3, eco_watts: 20 },
  "Wi-Fi router": { watts: 10, minutes: 240, priority: 3 },
  Laptop: { watts: 65, minutes: 120, priority: 2, shorter: 60 },
  "Phone charger": { watts: 10, minutes: 90, priority: 2, interruptible: true },
  Fridge: { watts: 150, minutes: 120, priority: 2, shorter: 60, interruptible: true, surge: 600 },
  TV: { watts: 100, minutes: 120, priority: 1, shorter: 60, interruptible: true },
  "Water pump": { watts: 750, minutes: 15, priority: 2, surge: 1800 },
  "Washing machine": { watts: 400, minutes: 60, priority: 1, shorter: 30, surge: 900 },
  Iron: { watts: 1000, minutes: 15, priority: 1 },
  Microwave: { watts: 1200, minutes: 15, priority: 1 },
};
function addPreset(select) {
  if (!select.value) return;
  addAppliance({ name: select.value, ...PRESETS[select.value] });
  select.value = "";
  const added = $("#appliances").lastElementChild;
  added.open = true;
  select.form.oninput();
  added.scrollIntoView({ block: "center" });
}
const summaryLine = (a) =>
  `${applianceIcon(a.name)}<b>${safe(a.name || "New appliance")}</b><span>${safe(a.owner)} · ${a.watts} W · ${a.minutes} min</span><i class="swatch p${a.priority}"></i><span>${PRIORITY[a.priority]}</span>`;
const NEW_CASE = {
  name: "",
  start: "18:00",
  hours: 4,
  steps: 1,
  battery_wh: 2400,
  depth: 50,
  efficiency: 85,
  reserve_wh: 0,
  recharge_wh: 1200,
  inverter: 1200,
  surge: 2400,
  fairness: true,
};
function edit(kind, id, copy = false) {
  const home = kind === "homes",
    x = library[kind].find((item) => item.id === id) ||
      (home ? { name: "", people: [undefined], appliances: [undefined] } : NEW_CASE);
  dialog(
    (id && !copy ? "Edit " : "New ") + (home ? "household" : "outage scenario"),
    `<label>Name<input name=title required maxlength=60 value="${safe((x.name + (copy ? " copy" : "")).slice(0, 60))}"></label>` +
      (home
        ? `<h2>Residents</h2><br><div id=people></div><button type=button onclick="addPerson()">+ Add resident (up to 6)</button><br><h2>Appliances</h2><p>Use the wattage on each label. Choose Shared for things everyone needs, such as lights.</p><br><div id=appliances></div><div class=actions><select aria-label="Add a common appliance" onchange="addPreset(this)"><option value="">+ Add a common appliance</option>${Object.keys(PRESETS).map((n) => option(n, n, null)).join("")}</select><button type=button onclick="addAppliance()">+ Add another appliance</button></div><p id=total></p>`
        : `<div class=fields><label>Outage starts<input type=time name=start required value="${x.start}"></label>${field("hours", "Length (hours)", x.hours, 1, 12)}${field("steps", "Number of outages", x.steps, 1, 12)}</div>
<h2>Battery</h2><div class=fields>${field("battery_wh", "Full battery (Wh)", x.battery_wh, 1)}${field("depth", "Safe to use (%)", x.depth, 10, 100)}${field("efficiency", "Inverter efficiency (%)", x.efficiency, 50, 100)}${field("reserve_wh", "Emergency reserve (Wh)", x.reserve_wh)}${field("recharge_wh", "Recharge between outages (Wh)", x.recharge_wh)}</div><p id=usable></p>
<br><h2>Inverter</h2><div class=fields>${field("inverter", "Continuous limit (W)", x.inverter, 1)}${field("surge", "Start-up limit (W)", x.surge, 1, 300000)}</div>
<label><input type=checkbox style="width:auto" name=fairness ${x.fairness ? "checked" : ""}> Favour residents who were refused in earlier outages</label>`),
    "Save " + (home ? "household" : "scenario"),
    async (form) => {
      const { title, ...data } = readFields(form);
      const rows = (box) =>
        [...form.querySelectorAll(box + " .personEditor")].map(readFields);
      const item = home
        ? {
            name: title,
            people: rows("#people"),
            appliances: rows("#appliances").map((a) => ({
              ...a,
              priority: +a.priority,
            })),
          }
        : { name: title, ...data };
      await api(
        kind + (id && !copy ? "/" + id : ""),
        id && !copy ? "PUT" : "POST",
        item,
      );
      await refresh();
      page(1);
    },
  );
  const form = $("dialog form");
  if (home) {
    x.people.forEach(addPerson);
    owners();
    x.appliances.forEach(addAppliance);
    const refreshSummaries = () => {
      const all = [...form.querySelectorAll("#appliances .personEditor")];
      all.forEach(
        (el) =>
          (el.querySelector("summary").innerHTML = summaryLine(readFields(el))),
      );
      $("#total").textContent =
        `${all.length} of 16 appliances · ${wh(demandWh({ appliances: all.map(readFields) }))} requested per outage`;
    };
    form.oninput = refreshSummaries;
    form.onclick = () => setTimeout(() => form.isConnected && refreshSummaries());
    refreshSummaries();
    // A required field inside a closed <details> cannot be focused by the browser.
    form.addEventListener(
      "invalid",
      (e) => (e.target.closest("details") || {}).setAttribute?.("open", ""),
      true,
    );
  } else {
    form.oninput = () => {
      const v = readFields(form);
      $("#usable").textContent =
        `About ${usableWh(v)} Wh reaches appliances in the first outage.`;
    };
    form.oninput();
  }
}
const usableWh = (c) =>
  Math.max(
    0,
    Math.floor((c.battery_wh * c.depth * c.efficiency) / 10000 + 1e-6) -
      c.reserve_wh,
  );
const demandWh = (h) =>
  Math.round(h.appliances.reduce((n, a) => n + (a.watts * a.minutes) / 60, 0));
function libraryLine(kind, x) {
  if (kind === "cases")
    return `${x.start} for ${x.hours} h · ${x.steps} outage${x.steps > 1 ? "s" : ""} · about ${usableWh(x)} Wh usable · ${x.inverter} W limit${x.fairness ? " · Fairness on" : ""}`;
  return `${x.people.length} residents · ${x.appliances.length} appliances · ${wh(demandWh(x))} requested per outage</p><div class=owner-list>${[...x.people.map((p) => p.name), SHARED]
    .map((n) => {
      const own = x.appliances.filter((a) => a.owner === n);
      return own.length
        ? `<div><b>${safe(n)}</b>${own.map((a) => `<span class=mini title="${PRIORITY[a.priority]} · ${a.watts} W">${applianceIcon(a.name)}${safe(a.name)}</span>`).join("")}</div>`
        : "";
    })
    .join("")}</div><p>`;
}
function launch() {
  if (!library.homes.length || !library.cases.length) {
    page(1);
    notice("Add a household and an outage scenario first.");
    return;
  }
  dialog(
    "New simulation",
    `<label>Household<select name=home>${library.homes.map((h) => option(h.id, h.name + " · " + h.appliances.length + " appliances", null)).join("")}</select></label>
<label>Outage scenario<select name=scenario>${library.cases.map((c) => option(c.id, c.name + " · " + c.hours + " h · " + c.steps + " outage(s)", null)).join("")}</select></label>
<label>Residents decide by<select name=engine><option value=rules>Fixed rules</option>${paid ? "<option value=live>Fixed rules, then live AI · " + safe(live.model) + "</option>" : ""}</select></label><p id=hint></p>`,
    "Run & save",
    async (form) => {
      const v = readFields(form);
      if (
        v.engine === "live" &&
        !confirm(
          `This sends appliance details and each resident's situation, but not their names, to ${live.service}. It uses your API quota and may incur charges on a paid account. Continue?`,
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
      h = library.homes.find((h) => h.id == v.home),
      askable = h.people.filter((p) =>
        h.appliances.some(
          (a) => a.owner === p.name && (a.shorter || a.eco_watts),
        ),
      ).length;
    $("#hint").textContent =
      `The family asks for ${demandWh(h)} Wh. About ${usableWh(c)} Wh is available in the first outage.` +
      (v.engine === "live"
        ? ` Up to ${askable * 2 * c.steps} AI requests. The free limit is 9 a minute, so this can take a few minutes. Keep the page open.`
        : "");
  };
  form.onchange();
}
