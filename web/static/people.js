// Two ways for a person to take part: say what you need, or decide for one resident.
const NEEDS = [
  "I have an exam at 8 and my laptop is nearly dead",
  "It is very hot, I need my fan all evening",
  "My phone is at 5% and I expect a call at 9",
];
const homeSelect = () =>
  `<label>Household<select name=home>${library.homes.map((h) => option(h.id, h.name, chosenHome()?.id)).join("")}</select></label><label>Outage<select name=scenario>${library.cases.map((c) => option(c.id, `${c.name} · ${c.start} for ${c.hours} h`, chosenCase()?.id)).join("")}</select></label>`;
const chosen = (v) => [
  library.homes.find((h) => h.id == v.home),
  library.cases.find((c) => c.id == v.scenario),
];
function ready() {
  if (library.homes.length && library.cases.length) return true;
  plannerStart();
  notice("Choose a household and power settings before participating.");
}
// Keep a resident list in step with the chosen household.
function residentList(form, allowed) {
  const update = () => {
    const [h] = chosen(readFields(form)),
      select = form.person,
      people = h.people.filter((p) => allowed(h, p));
    select.innerHTML = people.map((p) => option(p.name, p.name, select.value)).join("");
    form.querySelector(".primary").disabled = !people.length;
  };
  form.home.onchange = update;
  update();
}
function describeNeed() {
  if (!ready()) return;
  if (!paid) {
    notice(t("AI requests are not enabled. Use Plan an outage → Household to edit appliances and priorities.", "AI درخواستیں فعال نہیں ہیں۔ گھر کی تفصیلات میں آلات اور ترجیحات بدل سکتے ہیں۔"));
    return;
  }
  dialog(
    "Say what you need",
    `<div class=fields>${homeSelect()}<label>Who is asking?<select name=person></select></label></div>
<label>In your own words<textarea name=text required minlength=3 maxlength=400 rows=3 placeholder="${NEEDS[0]}"></textarea></label>
<div class="actions examples">${NEEDS.map((n) => `<button type=button>${n}</button>`).join("")}</div>
<br><p>AI turns this into a request that you check before anything is saved. Your message and this person’s appliances are sent to ${safe(live.service)}, so leave out private details.</p>`,
    "Read my request",
    async (form) => {
      const v = readFields(form);
      const result = await api("understand", "POST", {
        home: +v.home,
        scenario: +v.scenario,
        person: v.person,
        text: v.text,
      });
      if (!result.changes.length)
        throw Error(
          result.covered.length
            ? `Nothing to change. The current request for ${result.covered.join(" and ")} already covers this.`
            : result.question || "I found nothing to change. Try naming the appliance and when you need it.",
        );
      confirmNeed(v, result);
    },
  );
  const form = $("dialog form");
  residentList(form, () => true);
  form.querySelectorAll(".examples button").forEach(
    (b) => (b.onclick = () => (form.text.value = b.textContent)),
  );
}
const minutesOf = (t) => +t.slice(0, 2) * 60 + +t.slice(3);
function confirmNeed(v, result) {
  const [h, c] = chosen(v);
  const at = (m) => {
    const t = (minutesOf(c.start) + m) % 1440;
    return `${String(Math.floor(t / 60)).padStart(2, "0")}:${String(t % 60).padStart(2, "0")}`;
  };
  const describe = (a) =>
    `${a.watts} W for ${a.minutes} min · ${PRIORITY[a.priority]}${a.earliest ? " · from " + at(a.earliest) : ""}${a.deadline <= c.hours * 60 ? " · done by " + at(a.deadline) : ""}`;
  const words = { watts: "power", minutes: "running time", times: "times", priority: "priority" };
  dialog(
    "Did I get this right?",
    `<p class=said>“${safe(v.text)}”</p><p><b>${safe(result.understood)}</b></p>${result.question ? `<p class=warning>${safe(result.question)}</p>` : ""}
${result.changes
  .map(
    ({ after: a, before, notes, guessed }) => `<div class="personEditor draft"><div class=row><b class=flex>${applianceIcon(a.name)}${before ? "Change" : "Add"} ${safe(a.name)}</b><label class=keep><input type=checkbox name=keep checked> Include</label></div>
${before ? `<p>Now: ${describe(before)}</p>` : ""}
<div class=fields>${field("minutes", "Running time (min)", a.minutes, 15, 720, 15)}
<label>Priority<select name=priority>${[3, 2, 1].map((n) => option(n, PRIORITY[n], a.priority)).join("")}</select></label>
<label>Not before<input type=time name=earliest step=900 value="${a.earliest ? at(a.earliest) : ""}"></label>
<label>Done by<input type=time name=deadline step=900 value="${a.deadline <= c.hours * 60 ? at(a.deadline) : ""}"></label>
${field("watts", "Power (W)", a.watts, 1, 10000)}</div>
${guessed.length ? `<p class=guess>AI guessed: ${guessed.map((g) => words[g]).join(", ")}. Please check.</p>` : ""}${notes.map((n) => `<p class=guess>${safe(n)}</p>`).join("")}</div>`,
  )
  .join("")}
<label><input type=checkbox name=run checked style="width:auto"> Run a new simulation with fixed rules straight away</label>
<p>Rules make the power plan. A request is not a promise of power.</p>`,
    "Confirm request",
    async (form) => {
      const { id, created, ...home } = structuredClone(h);
      let count = 0;
      form.querySelectorAll(".draft").forEach((box, i) => {
        const e = readFields(box),
          { after, index } = result.changes[i];
        if (!e.keep) return;
        count++;
        const offset = (t) => (minutesOf(t) - minutesOf(c.start) + 1440) % 1440;
        const item = {
          ...after,
          minutes: e.minutes,
          watts: e.watts,
          priority: +e.priority,
          earliest: e.earliest ? offset(e.earliest) : 0,
          deadline: e.deadline ? offset(e.deadline) : 720,
        };
        // Alternatives must stay below the confirmed values.
        if (item.shorter >= item.minutes) item.shorter = 0;
        if (item.eco_watts >= item.watts) item.eco_watts = 0;
        if (item.surge < item.watts) item.surge = 0;
        if (index === null) home.appliances.push(item);
        else home.appliances[index] = item;
      });
      if (!count) throw Error("Include at least one change, or close this window.");
      await api("homes/" + h.id, "PUT", home);
      if (form.run.checked) {
        const run = await api("runs", "POST", {
          home: h.id,
          scenario: c.id,
          engine: "rules",
        });
        await refresh();
        await openRun(run.id);
      } else {
        await refresh();
        page(1);
      }
      notice("Request saved to " + h.name + ".");
    },
  );
}

const flexible = (h, p) =>
  h.appliances.some((a) => a.owner === p.name && (a.shorter || a.eco_watts));
function startPlay() {
  if (!ready()) return;
  dialog(
    "Play as a resident",
    `<p>Take one person’s place in the first outage. The others make their own choices. At the end you can compare your result with fixed rules.</p>${homeSelect()}
<label>Play as<select name=person></select></label>
<label>The others decide by<select name=others><option value=rules>Fixed rules</option>${paid ? `<option value=live>Live AI · ${safe(live.model)}</option>` : ""}</select></label>
<p>Only people who can shorten or lower an appliance are listed. With live AI, appliance details and each person’s situation are sent to the AI service, without names.</p>`,
    "Start resident simulation",
    async (form) => {
      const v = readFields(form);
      await playTurn({
        home: +v.home,
        scenario: +v.scenario,
        person: v.person,
        others: v.others,
        decisions: [],
      });
    },
  );
  residentList($("dialog form"), flexible);
}
async function playTurn(game) {
  const r = await api("play", "POST", game);
  if (!r.waiting) {
    await refresh();
    await openRun(r.id);
    model = "you";
    // Finish on the result card when the person made a choice.
    step = r.asked ? Infinity : 0;
    page(0);
    if (!r.asked)
      notice("There was enough power, so you were not asked to give anything up.");
    return;
  }
  const f = r.facts,
    people = library.homes.find((h) => h.id === game.home).people;
  const real = (owner) =>
    owner === SHARED ? SHARED : people[+owner.split(" ")[1] - 1].name;
  dialog(
    `${game.person}, what will you give up?`,
    `<p><b>Round ${f.round} of 2.</b> The family asked for ${wh(f.requested_wh)}, but only ${wh(f.energy_wh)} is available.${f.your_situation ? ` You: ${safe(f.your_situation)}.` : ""}</p>
<h3>Without power right now</h3><ul>${f.without_power.map((x) => `<li>${safe(x.appliance)} (${safe(real(x.owner))}) · ${x.priority}</li>`).join("")}</ul>
<details open><summary>Conversation so far</summary>${r.messages.map(([, who, m]) => `<p><b>${safe(who)}</b> · ${safe(m)}</p>`).join("")}</details>
<h3>Your choices</h3>${f.options.map((o) => `<label class=choice><input type=checkbox name="${safe(o.id)}"><span><b>${safe(o.change)}</b><small>${o.priority} · ${o.currently_scheduled ? "has power now" : "no power yet"}</small></span></label>`).join("")}
<label>Tell the others why (optional)<input name=reason maxlength=240></label>
<p>Tick what you allow. It is used only if it helps. Leave everything empty to refuse.</p>`,
    "Send my decision",
    async (form) => {
      const v = readFields(form);
      await playTurn({
        ...game,
        decisions: [
          ...r.decisions,
          {
            person: game.person,
            accept: f.options.map((o) => o.id).filter((id) => v[id]),
            reason: v.reason.trim(),
          },
        ],
      });
    },
  );
}
