// Everyday planning sits above the research player. Both use the same saved runs.
function readLocal(key, fallback) {
  try {
    return JSON.parse(localStorage.getItem(key)) ?? fallback;
  } catch (_) {
    return fallback;
  }
}
function writeLocal(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch (_) {}
}
let language = readLocal("powerwise-language", "en"),
  offlineMode = false;
let selection = readLocal("powerwise-selection", {}),
  setupDraft = null,
  setupStep = 0;
let lastHousehold = readLocal("powerwise-household-run", null);
const t = (en, ur) => (language === "ur" ? ur : en);
const priorityName = (n) =>
  ({
    3: t("Essential · protect first", "لازمی · پہلی ترجیح"),
    2: t("Important · if possible", "اہم · اگر ممکن ہو"),
    1: t("Can wait", "انتظار کر سکتا ہے"),
  })[n];
function navTitle(n) {
  return [
    t("Simulation", "سمولیشن"),
    t("My household", "میرا گھر"),
    t("History", "پچھلے منصوبے"),
    t("Results", "نتائج"),
    t("My power plan", "بجلی کا منصوبہ"),
    t("Electricity costs", "بجلی کے اخراجات"),
  ][n];
}
function navShort(n) {
  return {
    4: t("Plan", "منصوبہ"),
    1: t("Household", "گھر"),
    0: t("Simulate", "سمولیشن"),
    2: t("History", "ریکارڈ"),
    5: t("Costs", "اخراجات"),
  }[n];
}
function applyLanguage() {
  document.documentElement.lang = language;
  document.documentElement.dir = language === "ur" ? "rtl" : "ltr";
  $("#language").textContent = language === "ur" ? "English" : "اردو";
  $("#language").setAttribute(
    "aria-label",
    language === "ur" ? "Switch to English" : "اردو میں دیکھیں",
  );
}
function switchLanguage() {
  language = language === "ur" ? "en" : "ur";
  writeLocal("powerwise-language", language);
  applyLanguage();
  page(activePage);
}
function selectedPair() {
  return [
    library.homes.find((h) => h.id === selection.home) || library.homes[0],
    library.cases.find((c) => c.id === selection.scenario) || library.cases[0],
  ];
}
function selectPlan(kind, value) {
  selection[kind] = +value;
  writeLocal("powerwise-selection", selection);
  page(activePage);
}
const sourceName = (s) =>
  ({
    ups: t("UPS & battery", "یو پی ایس اور بیٹری"),
    solar: t("Solar", "سولر"),
    generator: t("Generator", "جنریٹر"),
    hybrid: t("Mixed sources", "مختلف ذرائع"),
    none: t("No backup", "کوئی بیک اپ نہیں"),
  })[s || "ups"];
// Also derive notices for older saved runs, without changing their snapshots.
function sourceNotice(c, ev = {}) {
  if (!["solar", "hybrid"].includes(c.supply) || c.battery_wh > 0) return null;
  const start = ev.start || c.start,
    hours = ev.hours ?? c.hours;
  const slots = Array.from({ length: Math.round(hours * 4) }, (_, i) => i);
  const solarStart = c.solar_start ?? 7,
    solarEnd = c.solar_end ?? 17;
  const solar =
    ev.solar ||
    slots.map((i) => {
      const hour = ((minutesOf(start) + i * 15 + 7.5) % 1440) / 60;
      return hour > solarStart && hour < solarEnd
        ? Math.round(
            (c.solar_watts || 0) *
              Math.sin(
                (Math.PI * (hour - solarStart)) / (solarEnd - solarStart),
              ),
          )
        : 0;
    });
  const generator =
    ev.generator ||
    slots.map((i) =>
      c.supply === "hybrid" &&
      i * 15 >= (c.generator_start || 0) &&
      i * 15 < (c.generator_start || 0) + (c.generator_minutes || 0)
        ? c.generator_watts || 0
        : 0,
    );
  const external = slots.map((i) => solar[i] + generator[i]);
  if (external.every((w) => w > 0)) return null;
  const times = `${start}–${formatTime(minutesOf(start) + hours * 60)}`;
  const daylight = `${String(solarStart).padStart(2, "0")}:00–${String(solarEnd).padStart(2, "0")}:00`;
  if (external.some(Boolean))
    return {
      code: "solar_without_storage_partial_daylight",
      title: t(
        "Solar does not cover the whole outage",
        "سولر پورے دورانیے کے لیے دستیاب نہیں",
      ),
      detail: t(
        `For ${times}, power is unavailable during part of the outage. Solar hours are ${daylight}. Without a battery, appliances can only run while a source is generating power.`,
        `${times} میں کچھ وقت بجلی دستیاب نہیں ہوگی۔ سولر کے اوقات ${daylight} ہیں۔ بیٹری کے بغیر آلات صرف پیداوار کے وقت چل سکتے ہیں۔`,
      ),
      action: t(
        "Check the requested running times. Appliances needed throughout the outage require a source available throughout it.",
        "آلات کا درکار وقت دیکھیں۔ پورے دورانیے کے لیے بجلی کا مسلسل ذریعہ ضروری ہے۔",
      ),
    };
  if (!c.solar_watts)
    return {
      code: "solar_output_not_configured",
      title: t("Solar output is set to 0 W", "سولر کی پیداوار صفر واٹ درج ہے"),
      detail: t(
        `No solar output is configured for ${times}, and there is no battery or active generator to supply power.`,
        `${times} کے لیے سولر کی پیداوار درج نہیں ہے اور کوئی بیٹری یا فعال جنریٹر بھی موجود نہیں۔`,
      ),
      action: t(
        "Enter the expected usable solar output and check the outage time.",
        "سولر کے متوقع قابل استعمال واٹ اور بجلی جانے کا وقت درج کریں۔",
      ),
    };
  return {
    code: "solar_without_storage_at_night",
    title: t(
      "No solar power during this outage",
      "اس وقت سولر کی بجلی دستیاب نہیں",
    ),
    detail: t(
      `Solar is estimated at 0 W throughout ${times}. Your configured solar hours are ${daylight}. With no battery or active generator, no backup power is available.`,
      `${times} میں سولر کی پیداوار صفر واٹ ہے۔ درج شدہ سولر اوقات ${daylight} ہیں۔ بیٹری یا فعال جنریٹر کے بغیر بیک اپ بجلی دستیاب نہیں ہوگی۔`,
    ),
    action: t(
      "Check the actual outage time. An evening outage needs stored energy or another backup source.",
      "بجلی جانے کا اصل وقت دیکھیں۔ شام کی لوڈ شیڈنگ کے لیے ذخیرہ شدہ بجلی یا دوسرا بیک اپ ذریعہ درکار ہے۔",
    ),
  };
}
function sourceNoticeHTML(c, ev = {}) {
  const n = sourceNotice(c, ev);
  return n
    ? `<aside class=supply-notice role=note><div>${icon("bolt")}</div><div><h3>${safe(n.title)}</h3><p>${safe(n.detail)}</p><p>${safe(n.action)}</p></div></aside>`
    : "";
}
function setupOutageAdvice() {
  const advice = $("#setup-source-advice");
  if (!advice || !setupDraft) return;
  const rows = [...document.querySelectorAll(".outage-editor")].map(readFields);
  advice.innerHTML = rows
    .filter((w) => w.start && w.hours > 0)
    .map((w) => sourceNoticeHTML(setupDraft.scenario, w))
    .join("");
}
const cleanRecord = (x) =>
  Object.fromEntries(
    Object.entries(structuredClone(x)).filter(
      ([k]) => !["id", "created"].includes(k),
    ),
  );
function stable(value) {
  if (Array.isArray(value)) return value.map(stable);
  return value && typeof value === "object"
    ? Object.fromEntries(
        Object.keys(value)
          .sort()
          .map((k) => [k, stable(value[k])]),
      )
    : value;
}
function matchesPlan(h, c, run = current) {
  if (run?.mode !== "household" || !h || !c) return false;
  const normalizeHome = (x) => ({
    ...cleanRecord(x),
    city: x.city || "",
    appliances: x.appliances.map((a) => ({
      backup: true,
      continuous: false,
      ...a,
    })),
  });
  const normalizeCase = (x) => ({
    ...NEW_CASE,
    initial_charge: 100,
    charger_watts: null,
    ...cleanRecord(x),
  });
  return (
    JSON.stringify(stable(normalizeHome(h))) ===
      JSON.stringify(stable(normalizeHome(run.home))) &&
    JSON.stringify(stable(normalizeCase(c))) ===
      JSON.stringify(stable(normalizeCase(run.scenario)))
  );
}
function houseArt() {
  return `<svg class=house-art viewBox="0 0 320 245" fill="none" aria-hidden="true"><circle cx="172" cy="125" r="112" fill="currentColor" opacity=".04"/><circle cx="257" cy="50" r="20" stroke="currentColor" opacity=".55" stroke-width="2"/><path d="M257 18v-9m0 82v-9m32-32h9m-82 0h9m55-23 6-6m-58 58 6-6m46 0 6 6m-58-58 6 6" stroke="currentColor" opacity=".4" stroke-width="2"/><path d="m44 128 113-88 112 88M63 112v111h187V112" stroke="currentColor" stroke-width="3" stroke-linejoin="round"/><path d="M135 223v-72h46v72M86 138h30v37H86zm114 0h30v37h-30z" stroke="currentColor" stroke-width="2"/><path d="m125 65 66 0 40 31h-65z" fill="currentColor" opacity=".15" stroke="currentColor" stroke-width="2"/><path d="m146 65 40 31m-19-31 40 31m-69-15h64" stroke="currentColor" opacity=".5"/><rect x="21" y="171" width="51" height="33" rx="7" fill="#f4ca75"/><path d="m49 178-10 12h9l-4 9 12-13h-10z" fill="#174e3f"/><path d="M72 187h17v36m-75 1h274" stroke="currentColor" stroke-width="2" opacity=".45"/></svg>`;
}
function homePage(body) {
  const [h, c] = selectedPair();
  if (
    !matchesPlan(h, c) &&
    lastHousehold &&
    library.runs.some((r) => r.id === lastHousehold.id) &&
    matchesPlan(h, c, lastHousehold.data)
  ) {
    current = lastHousehold.data;
    runId = lastHousehold.id;
    model = "rules";
    turn = step = 0;
  }
  const hasRun = matchesPlan(h, c);
  $("#family").textContent = t(
    "A calmer way to get through load-shedding.",
    "لوڈ شیڈنگ کے لیے پہلے سے بہتر تیاری۔",
  );
  if (!h || !c) {
    body.innerHTML = `<section class="welcome-hero"><div><span class=hero-kicker>${t("WELCOME HOME", "خوش آمدید")}</span><h2>${t("Keep the things that matter running.", "ضروری چیزوں کو چلتا رکھیں۔")}</h2><p>${t("Tell us about your home. We’ll help you share the available power.", "اپنے گھر کی تفصیلات بتائیں۔ ہم دستیاب بجلی کا منصوبہ بنانے میں مدد کریں گے۔")}</p><button class=warm onclick="startSetup()">${t("Set up my home", "میرا گھر ترتیب دیں")}${icon("plus")}</button></div>${houseArt()}</section>`;
    return;
  }
  const sample = !selection.home && h.name === "Hameed household";
  const windows = calendarUI(c),
    ev = hasRun ? current.results[model][0] : null;
  body.innerHTML = `${offlineMode ? `<div class=info-strip role=status>${t("You’re viewing a saved copy. Reconnect to the local server to update your plan.", "یہ محفوظ شدہ نقل ہے۔ منصوبہ بدلنے کے لیے مقامی سرور سے رابطہ بحال کریں۔")}</div>` : ""}
<div class=home-selectors><label>${t("Household", "گھر")}<select onchange="selectPlan('home',this.value)">${library.homes.map((x) => option(x.id, x.name, h.id)).join("")}</select></label><label>${t("Outage plan", "بجلی جانے کا منصوبہ")}<select onchange="selectPlan('scenario',this.value)">${library.cases.map((x) => option(x.id, x.name, c.id)).join("")}</select></label><button onclick="startSetup(${h.id},${c.id})">${icon("settings")}${t("Edit my setup", "تفصیلات بدلیں")}</button></div>
<section class=welcome-hero><div><span class=hero-kicker>${t("A PLAN FOR YOUR HOME", "آپ کے گھر کے لیے منصوبہ")}</span><h2>${t("Keep the essentials going.", "ضروری چیزیں چلتی رہیں۔")}</h2><p>${sample ? t("Example household", "نمونہ گھر") : safe(h.name)}${h.city ? " · " + safe(h.city) : ""}. ${t("Plan around your backup, your family and the next outage.", "اپنے بیک اپ، گھر والوں اور اگلی لوڈ شیڈنگ کے مطابق تیاری کریں۔")}</p><div class=actions><button class=warm onclick="${sample ? "startSetup()" : "makePlan(this)"}">${icon("bolt")}${sample ? t("Set up my home", "میرا گھر ترتیب دیں") : t(hasRun ? "Update my plan" : "Make my power plan", hasRun ? "منصوبہ تازہ کریں" : "بجلی کا منصوبہ بنائیں")}</button><button class=hero-link onclick="${sample ? "makePlan(this)" : "startSetup()"}">${sample ? t("Try the example plan", "نمونہ منصوبہ آزمائیں") : t("Set up another home", "دوسرا گھر شامل کریں")} ↗</button></div><small>${t("Uses local rules. You can compare CrewAI in Simulation.", "مقامی قواعد استعمال ہوتے ہیں۔ سمولیشن میں CrewAI کا موازنہ بھی دستیاب ہے۔")}</small></div>${houseArt()}</section>
<div class=overview-cards><section class=overview-card>${icon("battery")}<small>${t("Battery now", "بیٹری کی موجودہ حالت")}</small><strong>${c.battery_wh && !["none", "generator"].includes(c.supply) ? (c.initial_charge ?? 100) + "%" : t("No battery", "بیٹری نہیں")}</strong><span>${t("Your estimate", "آپ کا اندازہ")} · <button class=text-button onclick="quickCharge()">${t("Update", "بدلیں")}</button></span></section><section class=overview-card>${icon("time")}<small>${t("First planned outage", "پہلی متوقع لوڈ شیڈنگ")}</small><strong>${safe(windows[0].start)} <em>· ${windows[0].hours} ${t("hours", "گھنٹے")}</em></strong><span>${t("Day", "دن")} ${windows[0].day + 1} · ${windows.length} ${t("outage(s) in this plan", "بار اس منصوبے میں")}</span></section><section class=overview-card>${icon("home")}<small>${t("Backup setup", "بیک اپ کا انتظام")}</small><strong>${sourceName(c.supply)}</strong><span>${h.appliances.filter((a) => a.backup !== false).length} ${t("appliances connected", "آلات منسلک ہیں")}</span></section></div>
<div class=dashboard-grid><section class="panel plan-card"><div class=row><div><p class=eyebrow>${t("YOUR NEXT OUTAGE", "اگلی لوڈ شیڈنگ")}</p><h2>${t("What can stay on?", "کیا چل سکتا ہے؟")}</h2></div><span class="status-badge ${hasRun ? "ready" : ""}">${hasRun ? t("Plan ready", "منصوبہ تیار") : t("Ready to plan", "منصوبہ بنائیں")}</span></div><div id=plan-summary>${hasRun ? planSummary(ev) : `<div class=empty-plan>${icon("bolt")}<h3>${t("Your home is set up.", "گھر کی تفصیلات تیار ہیں۔")}</h3><p>${t("Make a plan to see which appliances can run and what needs to wait. Changing your setup means you need a fresh plan.", "منصوبہ بنائیں تاکہ معلوم ہو کون سے آلات چلیں گے اور کنہیں انتظار کرنا ہوگا۔ تفصیلات بدلنے کے بعد نیا منصوبہ بنائیں۔")}</p></div>`}</div></section>
<aside class=side-stack><section class="panel next-step"><span class=eyebrow>${t("BE PREPARED", "تیاری کریں")}</span><h2>${t("If power stays off longer…", "اگر بجلی دیر سے آئے…")}</h2><p>${t("Try one extra hour before you rely on the plan. Fans and lights marked “throughout outage” need more energy.", "ایک اضافی گھنٹہ آزما کر دیکھیں۔ پورے وقت چلنے والے پنکھوں اور بتیوں کو زیادہ بجلی درکار ہوگی۔")}</p><button onclick="longerOutage(this)" ${windows[0].hours >= 12 ? "disabled" : ""}>${t("Test +1 hour", "ایک اضافی گھنٹہ آزمائیں")}${icon("time")}</button><div id=stress-result aria-live=polite></div></section>
<section class="panel next-step"><span class=eyebrow>${t("EVERYONE HAS A SAY", "سب کی رائے اہم ہے")}</span><h2>${t("Share power, fairly.", "بجلی منصفانہ بانٹیں۔")}</h2><p>${t("Protect essential needs first. Residents can agree to a lower setting or a shorter turn.", "لازمی ضرورت کو پہلی ترجیح دیں۔ گھر والے کم رفتار یا کم وقت پر رضامند ہو سکتے ہیں۔")}</p><button onclick="startPlay()">${t("Try a resident’s choices", "گھر کے فرد کی جگہ فیصلہ کریں")}${icon("users")}</button></section></aside></div>
<section class="panel preparation"><div><p class=eyebrow>${t("SMALL STEPS THAT HELP", "مددگار چھوٹے اقدامات")}</p><h2>${t("Before the power goes out", "بجلی جانے سے پہلے")}</h2></div><ul><li>${t("Charge phones and work devices while grid power is available.", "بجلی موجود ہو تو فون اور کام کے آلات چارج کریں۔")}</li><li>${t("If the tank is low, plan the water pump before the outage. Check its starting power against your backup.", "ٹینکی خالی ہو تو پانی کی موٹر پہلے چلائیں۔ اس کی ابتدائی طاقت کو بیک اپ کی حد سے ملائیں۔")}</li><li>${t("Check the battery estimate and keep a torch ready for an unexpected delay.", "بیٹری کا اندازہ تازہ کریں اور غیر متوقع تاخیر کے لیے ٹارچ رکھیں۔")}</li></ul></section>
<p class=estimate-note>${t("Planning estimates, not live equipment readings. Solar uses your daylight estimate. Always check real appliance ratings. This simulator is not for medical backup planning.", "یہ اندازے ہیں، آلات کی براہِ راست ریڈنگ نہیں۔ آلے کے اصل واٹ ضرور دیکھیں۔ یہ طبی آلات کی بجلی کی منصوبہ بندی کے لیے نہیں ہے۔")}</p>`;
}
function planSummary(ev) {
  const c = current.scenario,
    m = ev.metrics,
    items = current.home.appliances;
  const rows = [...items.entries()]
    .sort((a, b) => b[1].priority - a[1].priority)
    .map(([i, a]) => {
      const r = ev.results[i],
        ok = r.slots.length > 0;
      const at = (n) => formatTime(minutesOf(ev.start || c.start) + n);
      const times = spans(r.slots)
        .map(([s, e]) => `${at(s)}–${at(e)}`)
        .join(", ");
      const text = !ok
        ? a.backup === false
          ? t("Off backup circuit", "بیک اپ سے منسلک نہیں")
          : r.status === "impossible"
            ? t("Cannot fit this setup", "اس انتظام میں ممکن نہیں")
            : t("Needs to wait", "انتظار ضروری ہے")
        : r.status === "eco"
          ? t("Lower setting", "کم رفتار")
          : r.status === "short"
            ? t("Shorter time", "کم وقت")
            : t("Planned", "منصوبے میں شامل");
      return `<li class=plan-item><span class=appliance-symbol>${applianceIcon(a.name)}</span><div><b>${safe(a.name)}</b><small>${safe(a.owner === SHARED ? t("Shared", "مشترکہ") : a.owner)}${ok ? " · " + times : ""}</small>${!ok && r.reason ? `<small class=reason>${safe(r.reason)}</small>` : ""}</div><span class="outcome-badge ${ok ? "ok" : "wait"}">${text}</span></li>`;
    })
    .join("");
  return `${sourceNoticeHTML(c, ev)}<div class=plan-verdict><strong>${m.served}<span> / ${m.requests}</span></strong><div><b>${t("appliances get power", "آلات کو بجلی ملے گی")}</b><p>${m.critical ? `${m.critical_served} / ${m.critical} ${t("essential needs covered", "لازمی ضرورتیں پوری")}` : t("No essential needs marked", "کوئی لازمی ضرورت درج نہیں")}</p></div></div>${m.critical_served < m.critical ? `<p class=info-strip>${t("Some essential needs are uncovered. Review the backup setup and appliance priorities.", "کچھ لازمی ضرورتوں کے لیے بجلی ناکافی ہے۔ بیک اپ اور آلات کی ترجیحات کا جائزہ لیں۔")}</p>` : ""}<ul class=plan-list>${rows}</ul><div class=plan-end><p>${t("Battery after this outage", "اس لوڈ شیڈنگ کے بعد بیٹری")}: <b>${c.battery_wh ? Math.round((100 * ev.charge_end) / c.battery_wh) + "%" : t("No battery", "بیٹری نہیں")}</b>${ev.fuel_cost_rs ? ` · ${t("Fuel estimate", "ایندھن کا اندازہ")}: Rs ${ev.fuel_cost_rs.toLocaleString()}` : ""}</p><div class=actions><button onclick="turn=0;step=0;page(0)">${t("Watch the simulation", "سمولیشن دیکھیں")}${icon("play")}</button><button class=text-button onclick="page(3)">${t("See all outages & results", "تمام اوقات اور نتائج دیکھیں")} →</button></div></div>`;
}
function formatTime(m) {
  return `${String(Math.floor(m / 60) % 24).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
}
function calendarUI(c) {
  if (c.outages?.length) return c.outages;
  const first = minutesOf(c.start);
  return Array.from({ length: c.steps }, (_, i) => {
    const minute = first + i * (c.hours + (c.grid_hours ?? 4)) * 60;
    return {
      day: Math.floor(minute / 1440),
      start: formatTime(minute),
      hours: c.hours,
    };
  });
}
async function makePlan(btn, engine = "rules") {
  const [h, c] = selectedPair();
  if (!h || !c) return startSetup();
  const old = btn?.innerHTML;
  if (btn) {
    btn.disabled = true;
    btn.textContent = t("Making your plan…", "منصوبہ بن رہا ہے…");
  }
  try {
    const run = await api("runs", "POST", {
      home: h.id,
      scenario: c.id,
      engine,
    });
    selection = { home: h.id, scenario: c.id };
    writeLocal("powerwise-selection", selection);
    await refresh();
    await openRun(run.id, 4);
    notice(t("Your power plan is ready.", "بجلی کا منصوبہ تیار ہے۔"));
  } catch (err) {
    notice(err.message);
  } finally {
    if (btn?.isConnected) {
      btn.disabled = false;
      btn.innerHTML = old;
    }
  }
}
function quickCharge() {
  const [, c] = selectedPair();
  if (!c?.battery_wh || ["none", "generator"].includes(c.supply)) {
    notice(
      t(
        "Add a battery in your backup setup first.",
        "پہلے بیک اپ کی تفصیلات میں بیٹری شامل کریں۔",
      ),
    );
    return;
  }
  dialog(
    t("How much charge is left?", "بیٹری کتنی چارج ہے؟"),
    `<p>${t("Use your UPS display or your best estimate. The plan will keep your protected battery share aside.", "یو پی ایس کی ریڈنگ یا اپنا اندازہ درج کریں۔ بیٹری کا محفوظ حصہ استعمال نہیں ہوگا۔")}</p>${field("initial_charge", t("Battery charge (%)", "بیٹری چارج (%)"), c.initial_charge ?? 100, 0, 100)}`,
    t("Save & update plan", "محفوظ کریں اور منصوبہ بنائیں"),
    async (form) => {
      const item = {
        ...cleanRecord(c),
        initial_charge: +form.elements.initial_charge.value,
      };
      await api("cases/" + c.id, "PUT", item);
      await refresh();
      await makePlan(null);
    },
  );
}
async function longerOutage(btn) {
  const [h, c] = selectedPair();
  btn.disabled = true;
  const text = btn.innerHTML;
  btn.textContent = t("Testing…", "جانچ جاری ہے…");
  try {
    const data = await api("preview", "POST", {
      home: h.id,
      scenario: c.id,
      extra_hours: 1,
    });
    const a = data.baseline,
      b = data.longer;
    if (!$("#stress-result")) return;
    $("#stress-result").innerHTML =
      `<div class=stress-result><b>${t("One extra hour", "ایک اضافی گھنٹہ")}</b><p>${a.metrics.served} → ${b.metrics.served} ${t("appliances served", "آلات کو بجلی")}</p><p>${b.metrics.critical_served} / ${b.metrics.critical} ${t("essential needs covered", "لازمی ضرورتیں پوری")}</p><p>${t("Battery remaining", "باقی بیٹری")}: ${c.battery_wh ? Math.round((b.charge_end / c.battery_wh) * 100) + "%" : "—"}</p><small>${t("Rules only. Same starting charge; the first outage is extended. The saved plan is unchanged. Fixed-time requests keep their original durations.", "صرف قواعد۔ ابتدائی چارج وہی ہے۔ پہلا دورانیہ بڑھایا گیا ہے۔ محفوظ منصوبہ تبدیل نہیں ہوا۔")}</small></div>`;
  } catch (err) {
    notice(err.message);
  } finally {
    btn.disabled = false;
    btn.innerHTML = text;
  }
}

// Four-step setup; input values are retained when moving backwards.
function startSetup(homeId, caseId) {
  const existing = library.homes.find((h) => h.id === homeId);
  const scenario = library.cases.find((c) => c.id === caseId);
  const house = existing
    ? cleanRecord(existing)
    : {
        name: t("My household", "میرا گھر"),
        city: "",
        people: [{ name: t("Me", "میں"), role: "" }],
        appliances: ["LED lights", "Fan", "Wi-Fi router"].map((name) => ({
          name,
          owner: SHARED,
          backup: true,
          ...PRESETS[name],
        })),
      };
  const c = {
    ...NEW_CASE,
    ...(scenario ? cleanRecord(scenario) : {}),
    name: scenario?.name || t("My outage plan", "بجلی جانے کا منصوبہ"),
  };
  // Keep old scenarios' recharge semantics until the user chooses a charger rating.
  if (scenario && scenario.charger_watts == null) c.charger_watts = null;
  setupDraft = {
    house,
    scenario: c,
    homeId,
    caseId,
    batteryEnabled: c.battery_wh > 0,
  };
  setupStep = 0;
  setupScreen();
}
function setupScreen() {
  const d = setupDraft,
    h = d.house,
    c = d.scenario;
  const titles = [
    t("Tell us about your home", "اپنے گھر کے بارے میں بتائیں"),
    t("Choose what needs power", "بجلی کے لیے آلات منتخب کریں"),
    t("What is your backup setup?", "بیک اپ کا کیا انتظام ہے؟"),
    t("When do you expect an outage?", "بجلی کب جانے کی توقع ہے؟"),
  ];
  const intro = `<ol class=wizard-steps>${[t("Home", "گھر"), t("Appliances", "آلات"), t("Backup", "بیک اپ"), t("Outages", "اوقات")].map((x, i) => `<li class="${i === setupStep ? "current" : i < setupStep ? "done" : ""}" ${i === setupStep ? 'aria-current="step"' : ""}><span>${i < setupStep ? "✓" : i + 1}</span>${x}</li>`).join("")}</ol>`;
  let content = "";
  if (setupStep === 0)
    content = `<p>${t("Start with the people who share your electricity. A person can also represent a family group.", "بجلی استعمال کرنے والے افراد شامل کریں۔ ایک نام خاندان کے کسی گروپ کا بھی ہو سکتا ہے۔")}</p><div class=fields><label>${t("Household name", "گھر کا نام")}<input name=house_name required maxlength=60 value="${safe(h.name)}"></label><label>${t("City (optional)", "شہر (اختیاری)")}<input name=city maxlength=60 value="${safe(h.city || "")}" placeholder="Lahore, Karachi, Peshawar…"></label></div><h3>${t("Who lives here?", "گھر میں کون رہتا ہے؟")}</h3><div id=people></div><button type=button onclick="addPerson()">${icon("plus")}${t("Add a person or family group", "فرد یا خاندان کا گروپ شامل کریں")}</button>`;
  if (setupStep === 1)
    content = `<p>${t("We’ve started with common appliances. Add or remove anything. Mark essentials first; open a row to change it.", "عام آلات پہلے سے شامل ہیں۔ ضرورت کے مطابق شامل یا خارج کریں۔ لازمی ضرورت کو پہلی ترجیح دیں؛ تبدیلی کے لیے قطار کھولیں۔")}</p><div class=priority-guide><span><i class="swatch p3"></i>${t("Essential first", "لازمی پہلے")}</span><span><i class="swatch p2"></i>${t("Important next", "پھر اہم")}</span><span><i class="swatch p1"></i>${t("Flexible last", "آخر میں اختیاری")}</span></div><div id=appliances></div><div class=actions><select aria-label="Add a common appliance" onchange="addPreset(this)"><option value="">${t("+ Add a common appliance", "+ عام آلہ شامل کریں")}</option>${Object.keys(
      PRESETS,
    )
      .map((name) => option(name, name, ""))
      .join(
        "",
      )}</select><button type=button onclick="addAppliance()">${icon("plus")}${t("Other appliance", "دوسرا آلہ")}</button></div><p class=helper>${t("Shared means everyone uses it. Unconnected appliances stay in the plan so you can see what must wait for grid power.", "مشترکہ آلہ سب استعمال کرتے ہیں۔ بیک اپ سے غیر منسلک آلات کے لیے بجلی آنے کا انتظار ضروری ہوگا۔")}</p>`;
  if (setupStep === 2) content = backupForm(c, d.batteryEnabled);
  if (setupStep === 3)
    content = `<p>${t("Enter the times you expect. Day 1 is the first day of this plan. Electricity is assumed available between the listed outages. Times are estimates; you can change them later.", "متوقع اوقات درج کریں۔ دن 1 منصوبے کا پہلا دن ہے۔ درج اوقات کے درمیان بجلی موجود فرض ہوتی ہے۔ اوقات بعد میں بدل سکتے ہیں۔")}</p><div id=outage-windows></div><div id=setup-source-advice aria-live=polite></div><button type=button onclick="addWindow()">${icon("plus")}${t("Add another outage", "دوسرا وقت شامل کریں")}</button><div class=review-box><h3>${t("Ready to make your plan", "منصوبہ بنانے کے لیے تیار")}</h3><p>${safe(h.name)} · ${h.people.length} ${t("people/groups", "افراد/گروپ")} · ${h.appliances.length} ${t("appliances", "آلات")} · ${sourceName(c.supply)}</p><label>${t("How should residents decide?", "گھر والوں کے فیصلے کیسے ہوں؟")}<select name=engine onchange="$('#ai-consent').hidden=this.value!=='live';$('#ai-consent input').required=this.value==='live'"><option value=rules>${t("Rules · recommended, no AI needed", "قواعد · تجویز کردہ، AI کی ضرورت نہیں")}</option><option value=live ${paid ? "" : "disabled"}>Rules + CrewAI${paid ? " · " + safe(live.model) : " · provider not configured"}</option></select></label><label id=ai-consent class=check-row hidden><input type=checkbox name=ai_consent>${t("I agree to send appliance details and resident situations to the configured AI provider. This uses API quota and may cost money.", "آلات اور گھر والوں کی صورتحال AI سروس کو بھیجنے سے اتفاق ہے۔ API کا کوٹہ استعمال ہوگا اور خرچ ہو سکتا ہے۔")}</label><p class=helper>${t("You can watch the full negotiation, replay results and compare both engines in Simulation.", "سمولیشن میں پوری گفتگو، نتائج اور دونوں طریقوں کا موازنہ دیکھ سکتے ہیں۔")}</p></div>`;
  dialog(
    titles[setupStep],
    intro + content,
    setupStep === 3
      ? t("Save & make my plan", "محفوظ کریں اور منصوبہ بنائیں")
      : t("Continue", "اگلا مرحلہ"),
    async (form) => {
      collectSetup(form);
      if (setupStep < 3) {
        setupStep++;
        setupScreen();
        return;
      }
      const v = readFields(form);
      const home = await api(
        "homes" + (d.homeId ? "/" + d.homeId : ""),
        d.homeId ? "PUT" : "POST",
        d.house,
      );
      d.homeId = home.id;
      const scenario = await api(
        "cases" + (d.caseId ? "/" + d.caseId : ""),
        d.caseId ? "PUT" : "POST",
        d.scenario,
      );
      d.caseId = scenario.id;
      selection = { home: d.homeId, scenario: d.caseId };
      writeLocal("powerwise-selection", selection);
      await refresh();
      const run = await api("runs", "POST", { ...selection, engine: v.engine });
      await refresh();
      await openRun(run.id, 4);
      setupDraft = null;
    },
  );
  const form = $("dialog form");
  form.classList.add("wizard-form");
  form
    .querySelector(".primary")
    .insertAdjacentHTML(
      "beforebegin",
      `<div class=wizard-bottom><span>${t("Step", "مرحلہ")} ${setupStep + 1} ${t("of 4", "/ 4")}</span>${setupStep ? `<button type=button onclick="setupBack()">← ${t("Back", "واپس")}</button>` : ""}</div>`,
    );
  if (setupStep === 0) {
    h.people.forEach(addPerson);
    form
      .querySelectorAll("#people [name=name]")
      .forEach((input, i) => (input.dataset.original = h.people[i].name));
    form
      .querySelectorAll("#people .personEditor b")
      .forEach((b) => (b.textContent = t("Person or group", "فرد یا گروپ")));
  }
  if (setupStep === 1) {
    h.appliances.forEach(addAppliance);
    form.oninput = () =>
      form
        .querySelectorAll("#appliances > .personEditor")
        .forEach(
          (el) =>
            (el.querySelector("summary").innerHTML = summaryLine(
              readFields(el),
            )),
        );
    form.addEventListener(
      "invalid",
      (e) => {
        let el = e.target.closest("details");
        while (el) {
          el.open = true;
          el = el.parentElement.closest("details");
        }
      },
      true,
    );
  }
  if (setupStep === 2) {
    form.oninput = backupVisibility;
    backupVisibility();
  }
  if (setupStep === 3) {
    calendarUI(c).forEach(addWindow);
    form.oninput = setupOutageAdvice;
    setupOutageAdvice();
  }
}
function collectSetup(form) {
  const d = setupDraft,
    v = readFields(form);
  if (setupStep === 0) {
    d.house.name = v.house_name.trim();
    d.house.city = v.city.trim();
    const people = [...form.querySelectorAll("#people .personEditor")].map(
      readFields,
    );
    if (!people.length)
      throw Error(
        t(
          "Add at least one person or group.",
          "کم از کم ایک فرد یا گروپ شامل کریں۔",
        ),
      );
    const names = people.map((p) => p.name.trim().toLowerCase());
    if (
      new Set(names).size !== names.length ||
      names.some((n) =>
        ["shared", "mediator", "scheduler", "battery"].includes(n),
      )
    )
      throw Error(
        "Use different names, other than Shared, Mediator, Scheduler or Battery.",
      );
    const previousNames = [...form.querySelectorAll("#people [name=name]")].map(
      (el) => el.dataset.original,
    );
    d.house.appliances.forEach((a) => {
      const index = previousNames.indexOf(a.owner);
      if (index >= 0) a.owner = people[index].name.trim();
      else if (
        a.owner !== SHARED &&
        !people.some((p) => p.name.trim() === a.owner)
      )
        a.owner = SHARED;
    });
    d.house.people = people.map((p) => ({
      name: p.name.trim(),
      role: p.role.trim(),
    }));
  }
  if (setupStep === 1) {
    const appliances = [
      ...form.querySelectorAll("#appliances > .personEditor"),
    ].map((el) => {
      const a = readFields(el);
      return { ...a, priority: +a.priority };
    });
    if (!appliances.length)
      throw Error(
        t("Add at least one appliance.", "کم از کم ایک آلہ شامل کریں۔"),
      );
    for (const a of appliances) {
      if (
        a.shorter >= a.minutes ||
        a.eco_watts >= a.watts ||
        (a.surge && a.surge < a.watts) ||
        a.deadline - a.earliest < a.minutes
      )
        throw Error(
          `${a.name}: check the running time, alternatives and power values.`,
        );
    }
    const labels = appliances.map(
      (a) => a.owner + ":" + a.name.trim().toLowerCase(),
    );
    if (new Set(labels).size !== labels.length)
      throw Error(
        "Give each owner's appliances different names, for example Fan 1 and Fan 2.",
      );
    d.house.appliances = appliances;
  }
  if (setupStep === 2) {
    const {
      battery_enabled,
      voltage,
      amp_hours,
      use_legacy_recharge,
      ...values
    } = v;
    d.batteryEnabled = battery_enabled;
    const hasBattery =
      values.supply === "ups" ||
      (["solar", "hybrid"].includes(values.supply) && battery_enabled);
    values.battery_wh = hasBattery ? Math.round(+voltage * amp_hours) : 0;
    values.charger_watts = use_legacy_recharge ? null : +values.charger_watts;
    d.scenario = { ...d.scenario, ...values };
    if (hasBattery && !values.battery_wh)
      throw Error("Enter the battery voltage and capacity.");
    if (d.scenario.solar_end <= d.scenario.solar_start)
      throw Error("Daylight must end after it starts.");
    if (d.scenario.surge < d.scenario.inverter)
      throw Error(
        "Starting power must be at least the continuous power limit.",
      );
  }
  if (setupStep === 3) {
    const windows = [...form.querySelectorAll(".outage-editor")].map((el) => {
      const w = readFields(el);
      return { ...w, day: +w.day };
    });
    if (!windows.length) throw Error("Add at least one outage.");
    for (let i = 1; i < windows.length; i++) {
      const prev = windows[i - 1],
        next = windows[i];
      if (
        next.day * 1440 + minutesOf(next.start) <
        prev.day * 1440 + minutesOf(prev.start) + prev.hours * 60
      )
        throw Error(
          t(
            "Put outages in time order and check that they do not overlap.",
            "اوقات ترتیب سے درج کریں اور ایک دوسرے پر نہ آنے دیں۔",
          ),
        );
    }
    Object.assign(d.scenario, {
      name: v.scenario_name.trim(),
      outages: windows,
      start: windows[0].start,
      hours: windows[0].hours,
      steps: windows.length,
    });
  }
}
function setupBack() {
  try {
    collectSetup($("dialog form"));
    setupStep--;
    setupScreen();
  } catch (err) {
    $("dialog [role=alert]").textContent = err.message;
  }
}
function addWindow(w) {
  const box = $("#outage-windows");
  if (box.children.length >= 12) {
    notice("A plan can contain up to 12 outages.");
    return;
  }
  if (!w) {
    const previous = box.lastElementChild && readFields(box.lastElementChild);
    const m = previous
      ? previous.day * 1440 +
        minutesOf(previous.start) +
        (previous.hours + 2) * 60
      : 18 * 60;
    w = {
      day: Math.min(6, Math.floor(m / 1440)),
      start: formatTime(m),
      hours: 2,
    };
  }
  if (!box.children.length && !$("[name=scenario_name]"))
    box.insertAdjacentHTML(
      "beforebegin",
      `<label>${t("Plan name", "منصوبے کا نام")}<input name=scenario_name required maxlength=60 value="${safe(setupDraft.scenario.name)}"></label>`,
    );
  box.insertAdjacentHTML(
    "beforeend",
    `<div class=outage-editor><div class=fields><label>${t("Day", "دن")}<select name=day>${Array.from({ length: 7 }, (_, i) => option(i, `${t("Day", "دن")} ${i + 1}`, w.day)).join("")}</select></label><label>${t("Power goes off at", "بجلی جانے کا وقت")}<input required type=time name=start value="${safe(w.start)}"></label>${field("hours", t("Off for (hours)", "دورانیہ (گھنٹے)"), w.hours, 0.25, 12, 0.25)}</div><button type=button class="text-button warning" onclick="this.closest('.outage-editor').remove();setupOutageAdvice()">${t("Remove", "ہٹائیں")}</button></div>`,
  );
  setupOutageAdvice();
}
function backupForm(c, enabled) {
  const v =
    c.battery_wh % 48 === 0 && c.battery_wh >= 4800
      ? 48
      : c.battery_wh >= 2400
        ? 24
        : 12;
  return `<p>${t("Choose what can actually supply your appliances when grid power is off. These are manual estimates; the app does not control equipment.", "وہ بیک اپ منتخب کریں جو بجلی جانے پر آلات کو چلاتا ہے۔ یہ دستی اندازے ہیں؛ ایپ آلات کنٹرول نہیں کرتی۔")}</p>
<label>${t("Power available during an outage", "بجلی جانے پر دستیاب ذریعہ")}<select name=supply>${["ups", "solar", "generator", "hybrid", "none"].map((s) => option(s, sourceName(s), c.supply)).join("")}</select></label>
<div data-backup="battery-toggle"><label class=check-row><input type=checkbox name=battery_enabled ${enabled ? "checked" : ""}>${t("This setup includes a battery", "اس انتظام میں بیٹری شامل ہے")}</label></div>
<div data-backup=battery><h3>${t("Battery label", "بیٹری کا لیبل")}</h3><p class=helper>${t("Use the total battery-bank voltage and the Ah rating. For two 12 V, 150 Ah batteries in series, enter 24 V and 150 Ah.", "پورے بیٹری بینک کے وولٹ اور Ah درج کریں۔ سیریز میں دو 12 V، 150 Ah بیٹریوں کے لیے 24 V اور 150 Ah درج کریں۔")}</p><div class=fields><label>${t("Battery bank voltage", "بیٹری بینک کے وولٹ")}<select name=voltage>${[12, 24, 48].map((n) => option(n, n + " V", v)).join("")}</select></label>${field("amp_hours", t("Capacity on label (Ah)", "لیبل پر گنجائش (Ah)"), c.battery_wh ? c.battery_wh / v : 150, 1, 8333, 0.01)}${field("initial_charge", t("Charge right now (%)", "موجودہ چارج (%)"), c.initial_charge ?? 100, 0, 100)}</div><div class=info-strip id=battery-explainer></div><details class=advanced><summary>${t("Battery protection & charging", "بیٹری کا تحفظ اور چارجنگ")}</summary><p class=helper>${t("Use values recommended for your battery and charger. Charging is estimated from grid-on time between outages.", "بیٹری اور چارجر کے تجویز کردہ اعداد استعمال کریں۔ چارجنگ کا اندازہ اوقات کے درمیان بجلی کی دستیابی سے ہوتا ہے۔")}</p><div class=fields>${field("depth", "Safe share of full battery to use (%)", c.depth, 10, 100)}${field("efficiency", "Inverter efficiency (%)", c.efficiency, 50, 100)}${field("reserve_wh", "Extra emergency reserve (Wh)", c.reserve_wh, 0, 100000)}${field("charger_watts", "Grid charger input (watts)", c.charger_watts ?? 300, 0, 20000)}${field("charge_efficiency", "Charging efficiency (%)", c.charge_efficiency ?? 90, 50, 100)}</div>${c.charger_watts == null ? `<label class=check-row><input type=checkbox name=use_legacy_recharge checked>Keep the older fixed recharge of ${c.recharge_wh} Wh between outages</label>` : ""}</details></div>
<div data-backup=solar><h3>${t("Solar during outages", "لوڈ شیڈنگ میں سولر")}</h3><p class=helper>${t("Only count solar that your system can supply during a grid outage. Ordinary grid-tied panels may not do this. Enter expected usable midday power, not just panel size. This is a daylight curve, not a weather forecast.", "صرف وہ سولر شمار کریں جو بجلی جانے پر چل سکے۔ متوقع قابل استعمال دوپہر کے واٹ درج کریں۔ یہ موسم کی پیش گوئی نہیں ہے۔")}</p><div class=fields>${field("solar_watts", "Expected midday output (W)", c.solar_watts || 1000, 0, 100000)}${field("solar_start", "Daylight starts (hour, 0–23)", c.solar_start ?? 7, 0, 23)}${field("solar_end", "Daylight ends (hour, 1–24)", c.solar_end ?? 17, 1, 24)}</div></div>
<div id=backup-source-advice aria-live=polite></div><div data-backup=generator><h3>${t("Generator run", "جنریٹر کا دورانیہ")}</h3><p class=helper>${t("The same generator run is applied to each outage. All sources share the output limit below. Check ratings for the actual wiring.", "جنریٹر کا یہی دورانیہ ہر لوڈ شیڈنگ میں استعمال ہوگا۔ تمام ذرائع نیچے دی گئی مشترکہ حد میں رہیں گے۔")}</p><div class=fields>${field("generator_watts", "Available generator power (W)", c.generator_watts || 1500, 0, 100000)}${field("generator_start", "Start after outage begins (min)", c.generator_start || 0, 0, 705, 15)}${field("generator_minutes", "Run for (minutes)", c.generator_minutes || 120, 0, 720, 15)}${field("fuel_litres_hour", "Fuel used per hour (litres)", c.fuel_litres_hour || 0, 0, 100, 0.01)}${field("fuel_price", "Fuel price you pay (Rs/litre)", c.fuel_price || 0, 0, 10000, 0.01)}</div></div>
<div data-backup=none class=info-strip>${t("Your plan will show what needs to wait for grid power, plus a preparation checklist.", "منصوبہ بتائے گا کہ کن آلات کو بجلی آنے کا انتظار کرنا ہے اور پہلے کیا تیاری کرنی ہے۔")}</div>
<details class=advanced><summary>${t("Output limits & household fairness", "بجلی کی حد اور منصفانہ تقسیم")}</summary><div class=fields>${field("inverter", "Combined continuous output limit (W)", c.inverter, 1, 100000)}${field("surge", "Motor starting limit (W)", c.surge, 1, 300000)}</div><label class=check-row><input type=checkbox name=fairness ${c.fairness ? "checked" : ""}>Favour people who missed out in earlier outages</label></details>`;
}
function backupVisibility() {
  const form = $("dialog form"),
    v = readFields(form),
    s = v.supply;
  const battery =
    s === "ups" || (["solar", "hybrid"].includes(s) && v.battery_enabled);
  const show = {
    battery,
    "battery-toggle": ["solar", "hybrid"].includes(s),
    solar: ["solar", "hybrid"].includes(s),
    generator: ["generator", "hybrid"].includes(s),
    none: s === "none",
  };
  form.querySelectorAll("[data-backup]").forEach((el) => {
    el.hidden = !show[el.dataset.backup];
    el.querySelectorAll("input,select").forEach(
      (input) =>
        (input.required = !el.hidden && !["checkbox"].includes(input.type)),
    );
  });
  const candidate = {
    ...setupDraft.scenario,
    ...v,
    battery_wh: battery ? Math.round(+v.voltage * v.amp_hours) : 0,
  };
  $("#backup-source-advice").innerHTML = sourceNoticeHTML(
    candidate,
    calendarUI(candidate)[0],
  );
  $("#battery-explainer").textContent =
    `${t("Estimated full capacity", "مکمل گنجائش کا اندازہ")}: ${Math.round(+v.voltage * v.amp_hours).toLocaleString()} Wh. ${t("Only the charge above your protected reserve can be used.", "صرف محفوظ حصے سے اوپر کا چارج استعمال ہو سکتا ہے۔")}`;
}

// A manual bill diary and transparent, user-entered cost assumptions.
function costsPage(body) {
  const [home] = selectedPair();
  $("#family").textContent = t(
    "Understand your units and what you pay.",
    "استعمال شدہ یونٹ اور اخراجات سمجھیں۔",
  );
  if (!home) {
    body.innerHTML = `<section class="panel empty-state"><h2>${t("Set up your household first", "پہلے گھر کی تفصیلات درج کریں")}</h2><button class=primary onclick="startSetup()">${t("Set up my home", "میرا گھر ترتیب دیں")}</button></section>`;
    return;
  }
  const bills = (library.bills || [])
    .filter((b) => b.home === home.id)
    .sort((a, b) => b.month.localeCompare(a.month) || b.id - a.id);
  const latest = bills[0],
    previous = bills.find((b) => b.month !== latest?.month);
  const money = (x) =>
    "Rs " + x.toLocaleString("en", { maximumFractionDigits: 0 });
  const assumptions = readLocal("powerwise-costs-" + home.id, {
    units: latest?.units || 200,
    rate: 0,
    fixed: 0,
    adjustments: 0,
    peak_units: 0,
    peak_rate: 0,
  });
  body.innerHTML = `<div class="home-selectors"><label>${t("Household", "گھر")}<select onchange="selectPlan('home',this.value)">${library.homes.map((h) => option(h.id, h.name, home.id)).join("")}</select></label><button class=primary onclick="billForm()">${icon("plus")}${t("Add a bill", "بل شامل کریں")}</button></div><div class=overview-cards><section class=overview-card><small>${t("Latest recorded bill", "تازہ درج شدہ بل")}</small><strong>${latest ? money(latest.total_rs) : "—"}</strong><span>${latest?.month || t("Add your first bill", "پہلا بل شامل کریں")}</span></section><section class=overview-card><small>${t("Units used", "استعمال شدہ یونٹ")}</small><strong>${latest ? latest.units.toLocaleString() : "—"}<em> kWh</em></strong><span>${t("One unit = one kWh", "ایک یونٹ = ایک کلوواٹ گھنٹہ")}</span></section><section class=overview-card><small>${t("Change from previous recorded month", "پچھلے درج شدہ مہینے سے فرق")}</small><strong>${previous ? (latest.total_rs - previous.total_rs >= 0 ? "+" : "−") + money(Math.abs(latest.total_rs - previous.total_rs)) : "—"}</strong><span>${previous ? `${previous.month} → ${latest.month}` : t("Add two different months to compare", "موازنے کے لیے دو مختلف مہینے درج کریں")}</span></section></div>
<div class=dashboard-grid><section class=panel><h2>${t("Your bill diary", "بلوں کا ریکارڈ")}</h2><p>${t("Enter totals from your electricity bill. No reference number or CNIC needed.", "بجلی کے بل سے یونٹ اور رقم درج کریں۔ ریفرنس نمبر یا شناختی کارڈ درکار نہیں۔")}</p>${bills.length ? `<div class=scroll><table><thead><tr><th>${t("Month", "مہینہ")}</th><th>${t("Units", "یونٹ")}</th><th>${t("Bill total", "کل رقم")}</th><th>${t("Actions", "اختیارات")}</th></tr></thead><tbody>${bills.map((b) => `<tr><th>${safe(b.month)}${b.note ? `<small>${safe(b.note)}</small>` : ""}</th><td>${b.units.toLocaleString()}</td><td>${money(b.total_rs)}</td><td><button onclick="billForm(${b.id})">${t("Edit", "بدلیں")}</button><button class="text-button warning" onclick="removeItem('bills',${b.id})">${t("Delete", "حذف")}</button></td></tr>`).join("")}</tbody></table></div>` : `<div class=empty-plan><h3>${t("A clear picture starts with one bill.", "ایک بل سے اخراجات سمجھنا شروع کریں۔")}</h3><p>${t("Record a few months to compare your usage and spending.", "استعمال اور خرچ کا موازنہ کرنے کے لیے چند ماہ درج کریں۔")}</p></div>`}</section>
<section class=panel><p class=eyebrow>${t("A SIMPLE ESTIMATE", "ایک آسان اندازہ")}</p><h2>${t("What might these units cost?", "ان یونٹوں کا اندازاً خرچ؟")}</h2><p>${t("Enter your own rates. This is a flat-rate estimate, not an official DISCO bill or slab calculator.", "اپنے نرخ درج کریں۔ یہ یکساں شرح پر اندازہ ہے، سرکاری بل یا سلیب کیلکولیٹر نہیں۔")}</p><form id=cost-form><div class=fields>${field("units", t("Total units (kWh)", "کل یونٹ"), assumptions.units, 0, 1000000, 0.01)}${field("rate", t("Rate (Rs/unit)", "شرح (روپے فی یونٹ)"), assumptions.rate, 0, 10000, 0.01)}${field("fixed", t("Fixed charges (Rs)", "مقررہ چارجز (روپے)"), assumptions.fixed, 0, 1000000, 0.01)}${field("adjustments", t("Taxes & adjustments (Rs)", "ٹیکس اور دیگر چارجز (روپے)"), assumptions.adjustments, -1000000, 1000000, 0.01)}</div><details><summary>${t("Separate peak-time units", "پیک اوقات کے یونٹ الگ کریں")}</summary><div class=fields>${field("peak_units", "Peak units (part of total)", assumptions.peak_units, 0, 1000000, 0.01)}${field("peak_rate", "Peak rate (Rs/unit)", assumptions.peak_rate, 0, 10000, 0.01)}</div></details><output id=cost-result aria-live=polite></output><p class=helper>${t("Check rates and conditions on your own bill. Fixed charges, slabs, protected status and monthly adjustments can change the amount.", "اپنے بل سے نرخ اور شرائط دیکھیں۔ سلیب، مقررہ چارجز اور ماہانہ تبدیلیاں رقم بدل سکتی ہیں۔")}</p></form></section></div>`;
  const form = $("#cost-form");
  form.onsubmit = (e) => e.preventDefault();
  form.oninput = () => {
    const v = readFields(form);
    writeLocal("powerwise-costs-" + home.id, v);
    $("#cost-result").textContent =
      v.peak_units > v.units
        ? t(
            "Peak units cannot exceed total units.",
            "پیک یونٹ کل یونٹوں سے زیادہ نہیں ہو سکتے۔",
          )
        : v.rate <= 0 && v.units > v.peak_units
          ? t(
              "Enter a rate to see your estimate.",
              "اندازے کے لیے شرح درج کریں۔",
            )
          : money(
              (v.units - v.peak_units) * v.rate +
                v.peak_units * v.peak_rate +
                v.fixed +
                v.adjustments,
            );
  };
  form.oninput();
}
function billForm(id) {
  const [home] = selectedPair(),
    bill = library.bills.find((b) => b.id === id);
  const now = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Karachi",
    year: "numeric",
    month: "2-digit",
  }).formatToParts(new Date());
  const month =
    now.find((p) => p.type === "year").value +
    "-" +
    now.find((p) => p.type === "month").value;
  dialog(
    t("Record an electricity bill", "بجلی کا بل درج کریں"),
    `<p>${safe(home.name)}</p><label>${t("Billing month", "بل کا مہینہ")}<input required name=month type=month value="${bill?.month || month}"></label><div class=fields>${field("units", t("Units consumed (kWh)", "استعمال شدہ یونٹ"), bill?.units ?? 0, 0, 1000000, 0.01)}${field("total_rs", t("Total bill (Rs)", "بل کی کل رقم (روپے)"), bill?.total_rs ?? 0, 0, 100000000, 0.01)}</div><label>${t("Note (optional)", "نوٹ (اختیاری)")}<input name=note maxlength=240 value="${safe(bill?.note || "")}"></label>`,
    t("Save bill", "بل محفوظ کریں"),
    async (form) => {
      const item = { home: home.id, ...readFields(form) };
      if (
        library.bills.some(
          (b) => b.home === home.id && b.month === item.month && b.id !== id,
        )
      )
        throw Error(
          t(
            "This month is already recorded. Edit that bill instead.",
            "اس مہینے کا بل پہلے سے درج ہے۔ اسی بل کو تبدیل کریں۔",
          ),
        );
      await api("bills" + (id ? "/" + id : ""), id ? "PUT" : "POST", item);
      await refresh();
      page(5);
    },
  );
}
function showHelp() {
  dialog(
    t("A plan you can understand", "آسان اور واضح منصوبہ"),
    `<ol class=help-list><li><b>${t("Set up your home", "گھر کی تفصیلات درج کریں")}</b><p>${t("Add people and appliances. Mark what is essential and what is connected to backup.", "افراد، آلات، لازمی ضرورتیں اور بیک اپ سے منسلک آلات درج کریں۔")}</p></li><li><b>${t("Check available power", "دستیاب بجلی دیکھیں")}</b><p>${t("Enter current battery charge, source ratings and expected outage times. All values are estimates you control.", "بیٹری، ذرائع اور متوقع اوقات کے اندازے درج کریں۔")}</p></li><li><b>${t("Make a plan", "منصوبہ بنائیں")}</b><p>${t("Rules protect essential needs first, then important needs. Residents must agree before their requests are shortened or lowered.", "قواعد میں پہلے لازمی اور پھر اہم ضرورتیں پوری ہوتی ہیں۔ وقت یا رفتار کم کرنے سے پہلے رضامندی ضروری ہے۔")}</p></li><li><b>Simulation & CrewAI</b><p>The full player, resident participation, recorded experiments and results comparison are available in Simulation and History. Detailed transcripts remain in English. Live AI uses the configured provider; rules and saved study replays make no provider calls.</p></li></ol><p>This is a local shared workspace. Household records are stored on this computer; the browser may keep an offline copy. Clear that copy on shared devices. The app provides estimates and does not switch appliances.</p>`,
    t("Got it", "ٹھیک ہے"),
    async () => {},
  );
}
async function clearOffline() {
  if (
    !confirm(
      t(
        "Clear saved household and plan copies from this browser? Records in the local database will remain.",
        "براؤزر سے محفوظ شدہ نقلیں مٹا دیں؟ مقامی ڈیٹا بیس کا ریکارڈ برقرار رہے گا۔",
      ),
    )
  )
    return;
  [
    "powerwise-library",
    "powerwise-last-run",
    "powerwise-household-run",
  ].forEach((key) => localStorage.removeItem(key));
  Object.keys(localStorage)
    .filter((key) => key.startsWith("powerwise-costs-"))
    .forEach((key) => localStorage.removeItem(key));
  if ("caches" in window)
    for (const name of await caches.keys())
      if (name.startsWith("powerwise-")) await caches.delete(name);
  if ("serviceWorker" in navigator)
    for (const registration of await navigator.serviceWorker.getRegistrations())
      if (registration.active?.scriptURL.endsWith("/sw.js"))
        await registration.unregister();
  notice(
    t(
      "Offline copies cleared. Reopening PowerWise while connected creates a new copy.",
      "آف لائن نقلیں مٹا دی گئیں۔ رابطہ موجود ہونے پر دوبارہ کھولنے سے نئی نقل بنے گی۔",
    ),
  );
}
