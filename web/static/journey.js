// One planning journey; global navigation keeps playback and saved research separate.
let restoringRoute = false;
const routeNames = {
  1: "household",
  6: "power",
  4: "review",
  3: "results",
  0: "simulation",
  2: "history",
  5: "costs",
};
let reviewEngine = "rules";
function chosenHome() {
  return library?.homes.find((h) => h.id === selection.home);
}
function chosenCase() {
  return library?.cases.find((c) => c.id === selection.scenario);
}
function mainNavTitle(n) {
  return {
    4: t("Plan an outage", "بجلی کا منصوبہ"),
    0: t("Simulation", "سمولیشن"),
    2: t("Saved results & research", "نتائج اور تحقیق"),
    5: t("Electricity costs", "بجلی کے اخراجات"),
  }[n];
}
function pageDescription(n) {
  return {
    1: t(
      "Choose who and what needs power. Next, set your backup and outage times.",
      "افراد اور آلات منتخب کریں۔ پھر بیک اپ اور لوڈ شیڈنگ کے اوقات درج کریں۔",
    ),
    6: t(
      "Choose your power source and when electricity is expected to be off.",
      "بجلی کا ذریعہ اور متوقع لوڈ شیڈنگ کے اوقات منتخب کریں۔",
    ),
    4: t(
      "Check your settings, choose how residents decide, then run the simulation.",
      "تفصیلات دیکھیں، فیصلوں کا طریقہ منتخب کریں، پھر سمولیشن چلائیں۔",
    ),
    3: t(
      "Your simulation is complete. See what gets power and explore the decisions.",
      "سمولیشن مکمل ہے۔ آلات کا منصوبہ اور فیصلے دیکھیں۔",
    ),
    0: t(
      "Watch resident decisions become a feasible power schedule.",
      "گھر والوں کے فیصلوں سے بجلی کا منصوبہ بنتے دیکھیں۔",
    ),
    2: t(
      "Reopen saved simulations or explore the original recorded experiments.",
      "محفوظ سمولیشن یا اصل تحقیق کے تجربات دوبارہ دیکھیں۔",
    ),
    5: t(
      "Record your electricity bills and estimate costs using your own rates.",
      "بجلی کے بل درج کریں اور اپنے نرخوں سے خرچ کا اندازہ لگائیں۔",
    ),
  }[n];
}
function plannerStart() {
  page(chosenHome() ? (chosenCase() ? 4 : 6) : 1);
}
function routeURL(n) {
  return (
    "#/" +
    routeNames[n] +
    ([0, 3].includes(n) && current && runId ? "?run=" + runId : "")
  );
}
function recordRoute(n) {
  if (!restoringRoute && location.hash !== routeURL(n))
    history.pushState({ page: n }, "", routeURL(n));
}
async function restoreRoute() {
  const [path, query = ""] = location.hash.replace(/^#\//, "").split("?");
  const entry = Object.entries(routeNames).find(([, name]) => name === path);
  const n = entry ? +entry[0] : chosenHome() ? (chosenCase() ? 4 : 6) : 1;
  const id = Number(new URLSearchParams(query).get("run"));
  restoringRoute = true;
  try {
    if (
      [0, 3].includes(n) &&
      Number.isSafeInteger(id) &&
      id !== 0 &&
      id !== runId
    )
      await openRun(id, n);
    else page(n);
    history.replaceState({ page: activePage }, "", routeURL(activePage));
  } catch (err) {
    notice(err.message);
    page(2);
    history.replaceState({ page: 2 }, "", routeURL(2));
  } finally {
    restoringRoute = false;
  }
}
window.addEventListener("popstate", () => {
  if (typeof library !== "undefined" && library) restoreRoute();
});
function chooseHousehold(id) {
  selection.home = id;
  const profiles = readLocal("powerwise-home-scenarios", {});
  const saved = profiles[id];
  if (saved && library.cases.some((c) => c.id === saved))
    selection.scenario = saved;
  else delete selection.scenario;
  writeLocal("powerwise-selection", selection);
  page(1);
  document
    .querySelector(`[name=household-choice][value="${id}"]`)
    ?.focus({ preventScroll: true });
}
function choosePower(id) {
  selection.scenario = id;
  rememberPair();
  page(6);
  document
    .querySelector(`[name=power-choice][value="${id}"]`)
    ?.focus({ preventScroll: true });
}
function rememberPair() {
  writeLocal("powerwise-selection", selection);
  if (chosenHome() && chosenCase()) {
    const profiles = readLocal("powerwise-home-scenarios", {});
    profiles[selection.home] = selection.scenario;
    writeLocal("powerwise-home-scenarios", profiles);
  }
}
function configureHousehold(id) {
  startSetup(id, chosenCase()?.id, "household");
}
function configurePower(id) {
  if (!chosenHome()) return page(1);
  startSetup(chosenHome().id, id, "power");
}
function restoreHouseholdResult() {
  const h = chosenHome(),
    c = chosenCase();
  if (matchesPlan(h, c)) return true;
  if (
    lastHousehold &&
    library.runs.some((r) => r.id === lastHousehold.id) &&
    matchesPlan(h, c, lastHousehold.data)
  ) {
    current = lastHousehold.data;
    runId = lastHousehold.id;
    model = "rules";
    turn = step = 0;
    return true;
  }
  return false;
}
function viewPlanResults() {
  if (restoreHouseholdResult()) page(3);
  else {
    page(4);
    notice(
      t(
        "Run the simulation to create results for these settings.",
        "ان تفصیلات کے نتائج کے لیے سمولیشن چلائیں۔",
      ),
    );
  }
}
function journeyBar(n) {
  const stages = [1, 6, 4, 3],
    index = stages.indexOf(n),
    result = restoreHouseholdResultAvailable();
  const titles = [
    t("Household", "گھر"),
    t("Power & outages", "بجلی اور اوقات"),
    t("Review & run", "جائزہ اور سمولیشن"),
    t("Results", "نتائج"),
  ];
  const hints = [
    t("People & appliances", "افراد اور آلات"),
    t("Backup & outage times", "بیک اپ اور لوڈ شیڈنگ"),
    t("Check, then simulate", "تفصیلات دیکھ کر چلائیں"),
    t("Power plan & comparison", "منصوبہ اور موازنہ"),
  ];
  const available = [
    true,
    !!chosenHome(),
    !!chosenHome() && !!chosenCase(),
    result,
  ];
  return `<ol class=journey aria-label="${t("Planning steps", "منصوبے کے مراحل")}">${stages.map((stage, i) => `<li class="${i === index ? "current" : i < index ? "complete" : ""}"><button type=button ${i === index ? 'aria-current="step"' : ""} ${available[i] ? "" : "disabled"} onclick="${stage === 3 ? "viewPlanResults()" : `page(${stage})`}"><span class=journey-number>${i + 1}</span><span><b>${titles[i]}</b><small>${hints[i]}</small></span></button></li>`).join("")}</ol>`;
}
function restoreHouseholdResultAvailable() {
  return (
    matchesPlan(chosenHome(), chosenCase()) ||
    !!(
      lastHousehold &&
      library.runs.some((r) => r.id === lastHousehold.id) &&
      matchesPlan(chosenHome(), chosenCase(), lastHousehold.data)
    )
  );
}
function journeyActions(back, next, nextAction, disabled = false) {
  return `<div class=journey-actions>${back !== null ? `<button type=button onclick="page(${back})">← ${back === 1 ? t("Back to household", "گھر کی تفصیلات پر واپس") : t("Back to power & outages", "بجلی اور اوقات پر واپس")}</button>` : "<span></span>"}<button type=button class=primary onclick="${nextAction}" ${disabled ? "disabled" : ""}>${next}<span aria-hidden=true>→</span></button></div>`;
}
function householdPage(body) {
  const h = chosenHome();
  body.innerHTML = `<section class="panel step-intro"><div><p class=eyebrow>${t("STEP 1 OF 4", "مرحلہ 1 از 4")}</p><h2>${t("Who needs power?", "بجلی کس کو چاہیے؟")}</h2><p>${t("Create a household or choose one below. Saving a household takes you to power and outage settings.", "نیا گھر بنائیں یا نیچے موجود گھر منتخب کریں۔ محفوظ کرنے کے بعد بیک اپ اور اوقات درج کریں۔")}</p></div><button onclick="configureHousehold()">${icon("plus")}${t("Create a household", "نیا گھر بنائیں")}</button></section>
<div class=choice-list>${library.homes.map((x) => `<section class="choice-card ${x.id === h?.id ? "selected" : ""}"><label class=choice-heading><input type=radio name=household-choice value=${x.id} ${x.id === h?.id ? "checked" : ""} onchange="chooseHousehold(${x.id})"><span><b>${safe(x.name)}</b><small>${x.people.length} ${t("people or groups", "افراد یا گروپ")} · ${x.appliances.length} ${t("appliances", "آلات")}${x.city ? " · " + safe(x.city) : ""}</small></span>${x.id === h?.id ? `<span class=status-badge>${t("Selected", "منتخب")}</span>` : ""}</label><p>${safe(x.people.map((p) => p.name).join(", "))}</p><div class=actions><button onclick="configureHousehold(${x.id})">${t("Edit people & appliances", "افراد اور آلات بدلیں")}</button><details class=record-options><summary>${t("More options", "مزید اختیارات")}</summary><button class=warning onclick="removeItem('homes',${x.id})">${t("Delete household", "گھر حذف کریں")}</button></details></div></section>`).join("") || `<section class="panel empty-state"><h2>${t("Start by creating your household", "پہلے اپنے گھر کی تفصیلات بنائیں")}</h2><p>${t("Add the people and appliances that share your backup power.", "بیک اپ استعمال کرنے والے افراد اور آلات شامل کریں۔")}</p><button class=primary onclick="configureHousehold()">${t("Create a household", "نیا گھر بنائیں")}</button></section>`}</div>
${!h ? `<p class=step-hint>${t("Select a household to continue.", "آگے بڑھنے کے لیے گھر منتخب کریں۔")}</p>` : `<p class=step-hint>${t("Selected household", "منتخب گھر")}: <b>${safe(h.name)}</b>. ${t("Next: choose its backup supply and outage times.", "اگلا مرحلہ: بیک اپ اور اوقات۔")}</p>`}
${journeyActions(null, t("Continue to power & outages", "بجلی اور اوقات پر جائیں"), "page(6)", !h)}`;
}
function powerPage(body) {
  const h = chosenHome(),
    c = chosenCase();
  body.innerHTML = `<section class="panel step-intro"><div><p class=eyebrow>${t("STEP 2 OF 4", "مرحلہ 2 از 4")}</p><h2>${t("How will this household get power?", "اس گھر کو بجلی کیسے ملے گی؟")}</h2><p>${safe(h.name)} · ${t("Choose saved settings or create a backup and outage setup for this household.", "محفوظ تفصیلات منتخب کریں یا اس گھر کے لیے نیا بیک اپ اور اوقات درج کریں۔")}</p></div><button onclick="configurePower()">${icon("plus")}${t("Add power & outage settings", "بجلی اور اوقات شامل کریں")}</button></section>
<div class=choice-list>${
    library.cases
      .map((x) => {
        const windows = calendarUI(x);
        return `<section class="choice-card ${x.id === c?.id ? "selected" : ""}"><label class=choice-heading><input type=radio name=power-choice value=${x.id} ${x.id === c?.id ? "checked" : ""} onchange="choosePower(${x.id})"><span><b>${safe(x.name)}</b><small>${sourceName(x.supply)} · ${windows.length} ${t("outage(s)", "بار لوڈ شیڈنگ")}</small></span>${x.id === c?.id ? `<span class=status-badge>${t("Selected", "منتخب")}</span>` : ""}</label><div class=setting-facts><span>${t("Battery", "بیٹری")}: <b>${x.battery_wh && !["none", "generator"].includes(x.supply) ? (x.initial_charge ?? 100) + "%" : t("No storage", "ذخیرہ نہیں")}</b></span><span>${t("First outage", "پہلا وقت")}: <b>${safe(windows[0].start)} · ${windows[0].hours} h</b></span><span>${t("Output limit", "بجلی کی حد")}: <b>${x.inverter} W</b></span></div><div class=actions><button onclick="configurePower(${x.id})">${t("Edit backup & outage times", "بیک اپ اور اوقات بدلیں")}</button><details class=record-options><summary>${t("More options", "مزید اختیارات")}</summary><button class=warning onclick="removeItem('cases',${x.id})">${t("Delete power settings", "بجلی کی تفصیلات حذف کریں")}</button></details></div></section>`;
      })
      .join("") ||
    `<section class="panel empty-state"><h2>${t("Add your backup supply and outage times", "بیک اپ اور اوقات درج کریں")}</h2><button class=primary onclick="configurePower()">${t("Add power & outage settings", "بجلی اور اوقات شامل کریں")}</button></section>`
  }</div>
${
  c
    ? calendarUI(c)
        .map((w) => sourceNoticeHTML(c, w))
        .join("")
    : `<p class=step-hint>${t("Choose or add power settings to continue.", "آگے بڑھنے کے لیے بجلی کی تفصیلات منتخب یا شامل کریں۔")}</p>`
}
${journeyActions(1, t("Continue to review & run", "جائزہ اور سمولیشن پر جائیں"), "page(4)", !c)}`;
}
function reviewPage(body) {
  const h = chosenHome(),
    c = chosenCase(),
    hasRun = restoreHouseholdResultAvailable(),
    windows = calendarUI(c);
  body.innerHTML = `${offlineMode ? `<p class=info-strip>${t("Saved offline view. Reconnect to run or edit a simulation.", "آف لائن نقل۔ سمولیشن چلانے یا تفصیلات بدلنے کے لیے رابطہ بحال کریں۔")}</p>` : ""}
<section class="panel review-intro"><p class=eyebrow>${t("STEP 3 OF 4", "مرحلہ 3 از 4")}</p><h2>${t("Check the setup before you simulate", "سمولیشن سے پہلے تفصیلات دیکھیں")}</h2><p>${t("These are your inputs. Running the simulation will calculate which appliances get power and save the results.", "یہ آپ کی درج شدہ تفصیلات ہیں۔ سمولیشن سے آلات کا منصوبہ بنے گا اور نتائج محفوظ ہوں گے۔")}</p></section>
<div class=review-settings><section class=panel><div class=row><h2>${t("Household & appliances", "گھر اور آلات")}</h2><button onclick="page(1)">${t("Change household", "گھر بدلیں")}</button></div><h3>${safe(h.name)}</h3><p>${h.people.length} ${t("people or groups", "افراد یا گروپ")} · ${h.appliances.length} ${t("appliances", "آلات")} · ${h.appliances.filter((a) => a.priority === 3).length} ${t("essential needs", "لازمی ضرورتیں")}</p><ul class=review-appliances>${[
    ...h.appliances,
  ]
    .sort((a, b) => b.priority - a.priority)
    .map(
      (a) =>
        `<li>${applianceIcon(a.name)}<span><b>${safe(a.name)}</b><small>${safe(a.owner)} · ${a.watts} W · ${a.continuous ? t("Throughout outage", "پورے وقت") : a.minutes + " min"}</small></span><span class=review-priority>${priorityName(a.priority)}</span></li>`,
    )
    .join(
      "",
    )}</ul><button class=text-button onclick="configureHousehold(${h.id})">${t("Edit people or appliances", "افراد یا آلات بدلیں")}</button></section>
<section class=panel><div class=row><h2>${t("Power & outage times", "بجلی اور لوڈ شیڈنگ کے اوقات")}</h2><button onclick="page(6)">${t("Change power settings", "بجلی کی تفصیلات بدلیں")}</button></div><h3>${sourceName(c.supply)}</h3><p>${safe(c.name)}</p><dl class=review-facts><dt>${t("Battery charge", "بیٹری چارج")}</dt><dd>${c.battery_wh && !["none", "generator"].includes(c.supply) ? (c.initial_charge ?? 100) + "% · " + c.battery_wh + " Wh capacity" : t("No battery storage", "بیٹری نہیں ہے")}</dd><dt>${t("Continuous output limit", "مسلسل بجلی کی حد")}</dt><dd>${c.inverter} W</dd><dt>${t("Household fairness", "منصفانہ تقسیم")}</dt><dd>${c.fairness ? t("Enabled", "فعال") : t("Disabled", "بند")}</dd></dl><ol class=review-outages>${windows.map((w) => `<li><b>${t("Day", "دن")} ${w.day + 1} · ${w.start}–${formatTime(minutesOf(w.start) + w.hours * 60)}</b><span>${w.hours} ${t("hours", "گھنٹے")}</span></li>`).join("")}</ol><button class=text-button onclick="configurePower(${c.id})">${t("Edit backup or outage times", "بیک اپ یا اوقات بدلیں")}</button></section></div>
${windows.map((w) => sourceNoticeHTML(c, w)).join("")}
<form id=run-form class="panel run-panel"><p class=eyebrow>${t("CHOOSE HOW RESIDENTS DECIDE", "فیصلوں کا طریقہ منتخب کریں")}</p><h2>${t("Run this household simulation", "اس گھر کی سمولیشن چلائیں")}</h2><div class=engine-choices><label class=engine-choice><input type=radio name=engine value=rules ${reviewEngine === "rules" ? "checked" : ""}><span><b>${t("Rules only", "صرف قواعد")}</b><small>${t("Recommended to start. Local decisions; no AI key needed.", "ابتدا کے لیے تجویز کردہ۔ مقامی فیصلے، AI درکار نہیں۔")}</small></span></label><label class="engine-choice ${paid ? "" : "unavailable"}"><input type=radio name=engine value=live ${reviewEngine === "live" && paid ? "checked" : ""} ${paid ? "" : "disabled"}><span><b>${t("Compare rules with CrewAI", "قواعد اور CrewAI کا موازنہ")}</b><small>${paid ? safe(live.model) + " · " + t("Runs both versions from the same starting setup.", "ایک ہی ابتدائی تفصیلات سے دونوں طریقے چلتے ہیں۔") : t("Live AI is not configured. Recorded comparisons are available in Saved results & research.", "AI فعال نہیں ہے۔ محفوظ نتائج میں اصل موازنے دستیاب ہیں۔")}</small></span></label></div><label id=review-ai-consent class=check-row ${reviewEngine === "live" && paid ? "" : "hidden"}><input type=checkbox name=consent>${t("I agree to send appliance details and resident situations to the configured AI provider. This uses API quota and may cost money.", "آلات اور افراد کی صورتحال AI کو بھیجنے سے اتفاق ہے۔ کوٹہ استعمال ہوگا اور خرچ ہو سکتا ہے۔")}</label><p class=helper>${t("Both versions use the same scheduler and physical limits. You will land on Results when the simulation finishes.", "دونوں میں ایک ہی شیڈیولر اور بجلی کی حدود ہیں۔ مکمل ہونے پر نتائج کھلیں گے۔")}</p><p id=run-status role=status aria-live=polite></p><p id=run-error role=alert class=warning></p><div class=journey-actions><button type=button onclick="page(6)">← ${t("Back to power & outages", "بجلی اور اوقات پر واپس")}</button><button class=primary type=submit ${offlineMode ? "disabled" : ""}>${icon("play")}${t("Run simulation & view results", "سمولیشن چلائیں اور نتائج دیکھیں")}</button></div></form>
<section class="panel next-step"><h2>${t("Check a longer outage", "زیادہ دیر کی لوڈ شیڈنگ آزمائیں")}</h2><p>${t("Test the first outage with one extra hour using local rules. This check does not save or change your setup.", "مقامی قواعد سے پہلے دورانیے میں ایک گھنٹہ بڑھا کر دیکھیں۔ تفصیلات تبدیل نہیں ہوں گی۔")}</p><button type=button onclick="longerOutage(this)" ${windows[0].hours >= 12 ? "disabled" : ""}>${t("Test one extra hour", "ایک اضافی گھنٹہ آزمائیں")}</button><div id=stress-result aria-live=polite></div></section>
${hasRun ? `<section class="panel previous-result"><div><h2>${t("A saved result matches these settings", "ان تفصیلات کے نتائج محفوظ ہیں")}</h2><p>${t("Open it without running the simulation again.", "دوبارہ سمولیشن چلائے بغیر دیکھیں۔")}</p></div><button onclick="viewPlanResults()">${t("View saved results", "محفوظ نتائج دیکھیں")}<span aria-hidden=true>→</span></button></section>` : ""}`;
  const form = $("#run-form");
  form.onchange = () => {
    reviewEngine = form.querySelector("[name=engine]:checked").value;
    $("#review-ai-consent").hidden = reviewEngine !== "live";
    form.elements.consent.required = reviewEngine === "live";
  };
  form.onchange();
  form.onsubmit = async (event) => {
    event.preventDefault();
    const button = form.querySelector("[type=submit]");
    $("#run-error").textContent = "";
    $("#run-status").textContent =
      reviewEngine === "live"
        ? t(
            "Running rules, then CrewAI. This may take a few minutes. Results will open automatically.",
            "پہلے قواعد اور پھر CrewAI چل رہا ہے۔ نتائج خود کھلیں گے۔",
          )
        : t(
            "Calculating your household power plan. Results will open automatically…",
            "منصوبہ بن رہا ہے۔ نتائج خود کھلیں گے…",
          );
    await makePlan(button, reviewEngine, 3);
  };
}
