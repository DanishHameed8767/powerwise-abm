const $ = (s) => document.querySelector(s),
  paths = {
    bolt: "M14 2 4 14h7l-1 8 10-13h-7z",
    home: "M3 10 12 3 21 10V21H15V14H9V21H3Z",
    network: "M9 3h6v6H9zM12 9v4M5 16v-3h14v3M2 16h6v5H2zM16 16h6v5h-6z",
    clock: "M3 12a9 9 0 1 0 2-6L3 9M3 4v5h5M12 7v6l3 2",
    chart: "M4 20V10m7 10V4m7 16v-7",
    settings: "M3 7h5m4 0h9M3 17h10m4 0h4M8 5h4v4H8zM13 15h4v4h-4z",
    plus: "M12 4v16M4 12h16",
    chat: "M4 4H20V17H9L4 21ZM8 9h8m-8 4h5",
    bot: "M12 3v4M5 7H19Q21 7 21 10V18Q21 20 19 20H5Q3 20 3 18V10Q3 7 5 7ZM8 12v2m8-2v2M1 12v4m22-4v4",
    play: "M6 4 20 12 6 20Z",
    next: "M5 5 16 12 5 19ZM19 5v14",
    back: "M19 5 8 12 19 19ZM5 5v14",
    battery: "M2 6H19V18H2ZM22 10v4M6 10v4m4-4v4m4-4v4",
    users: "M9 3a4 4 0 1 0 .1 0M2 21v-2q0-5 7-5t7 5v2M16 4q6 4 0 7m2 4q4 1 4 6",
    time: "M12 2a10 10 0 1 0 .1 0M12 6v6l4 2",
  };
const icon = (k) =>
  '<svg viewBox="0 0 24 24" fill="' +
  (["bolt", "play", "next", "back"].includes(k) ? "currentColor" : "none") +
  '" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="' +
  paths[k] +
  '"/></svg>';
$("i").innerHTML = icon("bolt");
let names = [];
const bot = "<div class=bot>" + icon("bot") + "</div>";
function portrait(i) {
  if (i < 0) return bot;
  i = i % 4;
  let skin = ["#ffbd89", "#ce814d", "#f3a573", "#f1b47e"][i],
    hair = ["#392139", "#241c29", "#5a2a20", "#222338"][i];
  return `<svg class=face viewBox="0 0 80 80" style="background:${["#ffdbac", "#bce5ff", "#ffd2de", "#acebdb"][i]}"><defs><clipPath id="cut"><circle cx="40" cy="40" r="40"/></clipPath></defs><g clip-path="url(#cut)">${i % 2 ? "" : '<rect x="14" y="8" width="52" height="62" rx="25" fill="' + hair + '"/>'}<path fill="${["#8654ef", "#287ad3", "#ea596c", "#098e86"][i]}" d="M6 84Q9 57 40 57T74 84"/><rect x="33" y="46" width="14" height="20" rx="7" fill="${skin}"/><ellipse cx="40" cy="35" rx="20" ry="23" fill="${skin}"/><path fill="${hair}" d="${["M18 40Q10 6 40 7T62 40Q55 34 47 19Q37 33 18 40", "M19 38Q4 0 41 7Q69 0 60 39L54 23Q31 31 23 24Z", "M17 38Q9 11 35 9Q58 0 65 40Q43 36 36 18Q28 33 17 38", "M19 38Q6 19 20 14Q24 0 37 8Q47 -2 53 9Q72 12 60 37L55 24Q38 29 25 23Z"][i]}"/><g fill="#291d2a"><circle cx="32" cy="37" r="2"/><circle cx="48" cy="37" r="2"/></g><path d="M35 46Q40 51 45 46" fill="none" stroke="#9d4333" stroke-width="2" stroke-linecap="round"/>${i == 1 || i == 2 ? '<path d="M24 34h13v6q-6 8-13 0ZM43 34h13v6q-6 8-13 0ZM37 36h6" stroke="#342434" stroke-width="1.7" fill="none"/>' : ""}</g></svg>`;
}

// Playback facts for runs saved by the earlier one-hour model.
function oneHourPlayback() {
  const { lengths, starts } = eventData,
    on = (i, t) => lengths[i] && t >= starts[i] && t < starts[i] + lengths[i];
  return {
    slots: 8,
    capacity: current.scenario.wh,
    served: lengths.filter(Boolean).length,
    asked: names.length,
    planned: (i) => lengths[i] > 0,
    watts: (i, t) => (on(i, t) ? current.home.people[i].watts : 0),
    later: (i, t) => t < starts[i],
    running: (t) => names.filter((_, i) => on(i, t)),
    time: (t) => t * 15 + " min",
  };
}
let step = 0,
  timer = null,
  speed = 1,
  eventData,
  delivery,
  last,
  plan;
function stop() {
  clearTimeout(timer);
  timer = null;
}
function player() {
  stop();
  eventData = current.results[model][turn];
  names = current.home.people.map((p) => p.name);
  delivery = eventData.messages.length;
  last = delivery + (realistic() ? eventData.load.length : 8);
  step = Math.min(step, last);
  if (realistic()) return householdPlayer();
  plan = oneHourPlayback();
  $("#stage").innerHTML =
    `<div class=grid><section><div class="row cap"><h2 class=flex>${icon("network")}<span id="title"></span></h2><button class=switch onclick="changeView()"></button><span class=pill id=phase></span></div><div class=map></div>
<div class="flex controls"><button class=primary id=play onclick="toggle()"></button><button title="Previous step" aria-label="Previous step" onclick="seek(step-1)">${icon("back")}</button><button title="Next step" aria-label="Next step" onclick="seek(step+1)">${icon("next")}</button><input aria-label="Simulation progress" type=range min=0 max=${last} oninput="seek(+this.value)"><small id=count></small><select aria-label="Playback speed" onchange="speed=+this.value;if(timer){stop();toggle()}">${[0.5, 1, 1.5, 2].map((v) => "<option " + (v == speed ? "selected" : "") + ' value="' + v + '">' + v + "×</option>").join("")}</select></div></section>
<section class=chat><div class="cap row"><h2 class=flex>${icon("chat")}Agent conversation</h2><small id=round></small></div><div class=feed></div><button class=jump onclick="seek(step<delivery?delivery:0)"></button></section></div><section class=metrics></section>`;
  paint();
}
function seek(v) {
  stop();
  step = Math.max(0, Math.min(last, v));
  paint();
}
function toggle() {
  if (timer) stop();
  else {
    if (step === last) step = 0;
    const tick = () => {
      step++;
      if (step >= last) stop();
      else queueStep();
      paint();
    };
    // Reading takes longer than watching 15 minutes of power go by.
    const queueStep = () =>
      (timer = setTimeout(
        tick,
        (realistic() && step >= delivery ? 1200 : 3100) / speed,
      ));
    queueStep();
  }
  paint();
}
function floorplan() {
  const plant = (x, y) =>
    `<g transform="translate(${x} ${y})"><circle r="17" fill="#bd9678"/>${[0, 60, 120, 180, 240, 300].map((a, j) => '<ellipse rx="7" ry="13" cy="-9" fill="' + (j % 2 ? "#439477" : "#74b990") + '" transform="rotate(' + a + ')"/>').join("")}<circle r="6" fill="#2d7357"/></g>`;
  const desk = `<g stroke="#bc936d" stroke-width="1.5"><rect x="-56" y="-25" width="112" height="50" rx="5" fill="#efc69a"/><rect x="-24" y="-19" width="48" height="32" rx="3" fill="#45485f"/><rect x="-20" y="-15" width="40" height="22" rx="1" fill="#b7dfff"/><path d="M-27 14h54v5h-54z" fill="#fafafa"/><rect x="-23" y="29" width="46" height="30" rx="10" fill="#8491ab"/><rect x="-27" y="50" width="54" height="10" rx="5" fill="#57657a"/><circle cx="38" cy="-6" r="8" fill="white"/><circle cx="38" cy="-6" r="5" fill="#8b5b3b"/></g>`;
  return `<svg class=floor viewBox="0 0 800 480" preserveAspectRatio="none" aria-hidden="true"><defs>
<pattern id=wood width="128" height="32" patternUnits="userSpaceOnUse"><path d="M0 0H128M0 16H128M40 0V16M98 16V32" stroke="#835837" stroke-opacity=".1" fill="none"/></pattern></defs>
<rect width="800" height="480" fill="#f6e7d5"/><path d="M400 0H800V240H400ZM0 240H400V480H0Z" fill="#f1ddc6"/><rect width="800" height="480" fill="url(#wood)"/>
<g fill="none" stroke="#414961" stroke-width="10"><rect x="5" y="5" width="790" height="470"/><path d="M400 0V137M400 343V480M0 240H291M509 240H800"/></g>
<path d="M400 137A66 66 0 0 1 334 203V137H400M400 343A66 66 0 0 1 466 277V343H400" fill="none" stroke="#96836e" stroke-width="2"/>
<path stroke="#96ccdb" stroke-width="7" d="M124 5H243M558 5H677M124 475H243M558 475H677M5 132V206M795 266V340"/>
<g stroke-width="2" stroke="#fff" stroke-dasharray="5 4" opacity=".7">${["#cab7ee", "#b2d6e6", "#f3bdb5", "#98d8c7"].map((c, i) => `<rect x="${i % 2 ? 472 : 88}" y="${i < 2 ? 44 : 286}" width="240" height="148" rx="28" fill="${c}"/>`).join("")}</g>
<g transform="translate(45 93) rotate(-90)">${desk}</g><g transform="translate(750 380) rotate(90)">${desk}</g>
<g transform="translate(690 36)"><rect width="84" height="148" fill="#fffaf1" stroke="#ceae93" stroke-width="4" rx="9"/><rect x="11" y="9" rx="7" width="62" height="30" fill="#ebebff"/><rect y="45" width="84" height="102" rx="6" fill="#799edd"/><rect y="45" width="84" height="15" rx="4" fill="#aac8fb"/></g>
<g transform="translate(25 305)" stroke="#ba6955" fill="#ef9c7f" stroke-width="2"><rect width="54" height="145" rx="12"/><rect width="55" height="62" y="9" rx="9"/><rect width="55" height="62" y="73" rx="9"/><rect width="18" height="145" rx="8"/><rect x="20" y="19" width="28" height="28" rx="6" fill="#ffdfa1" transform="rotate(15 34 33)"/></g>
${plant(47, 196)}${plant(750, 208)}${plant(54, 272)}${plant(748, 276)}${plant(364, 442)}${plant(437, 42)}
</svg>`;
}

let house = location.hash !== "#network";
function changeView() {
  house = !house;
  location.hash = house ? "house" : "network";
  paint();
}
function paint() {
  if (realistic()) return paintHousehold();
  let t = step - delivery,
    log = eventData.messages
      .slice(0, step + 1)
      .map(([round, role, m]) => [names.indexOf(role), m, role, round]);
  let speaker = log.at(-1)[0];
  let used =
      eventData.load.slice(0, Math.max(t, 0)).reduce((a, b) => a + b, 0) / 4,
    watts = eventData.load[t] || 0;
  $("#title").textContent = house ? "House floor plan" : "Agent simulation";
  $(".switch").textContent = house ? "Show network" : "Show floor plan";
  $(".map").className =
    "map" + (house ? " house" : "") + (t >= 0 ? " power" : "");
  let pos =
    names.length > 4
      ? [
          [22, 25],
          [78, 25],
          [22, 75],
          [78, 75],
          [50, 21],
          [50, 79],
        ]
      : house
        ? [
            [26, 26],
            [74, 26],
            [26, 74],
            [74, 74],
          ]
        : [
            [21, 26],
            [79, 26],
            [21, 75],
            [79, 75],
          ];
  let links = "",
    cards = "";
  // Additional residents share the common rooms on larger household runs.
  if (names.length === 1) pos[0] = [25, 50];
  if (names.length === 2)
    pos = [
      [25, 50],
      [75, 50],
    ];
  pos.slice(0, names.length).forEach(([x, y], i) => {
    let run = t >= 0 && plan.watts(i, t) > 0,
      lit = t < 0 ? speaker === i : run;

    links += `<path d="M${x} ${y} H${x < 50 ? 36 : 64} Q${x < 50 ? 40 : 60} ${y} ${x < 50 ? 40 : 60} ${y < 50 ? y + 6 : y - 6} V50 H50" stroke="${lit ? (t >= 0 ? "#008565" : "#7353ff") : "#b2b9d2"}" fill="none" vector-effect="non-scaling-stroke" stroke-width="${lit ? 3 : 2}" stroke-dasharray="${lit ? "10 6" : "5 6"}" class="${lit ? "flow" : ""}"/>`;
    let status =
      t >= 0
        ? !plan.planned(i)
          ? "Deferred"
          : run
            ? "Using " + plan.watts(i, t) + " W"
            : plan.later(i, t)
              ? "Waiting"
              : "Finished"
        : step === delivery - 1
          ? plan.planned(i)
            ? "Scheduled"
            : "Deferred"
          : lit
            ? "Speaking"
            : "Listening";
    cards += `<div class="person ${lit ? "active" : ""}" style="left:${x}%;top:${y}%">${portrait(i)}<div class=tag><b></b><br><small style="color:${lit ? (t >= 0 ? "#00795e" : "#633ee6") : status === "Accepted" ? "#00795e" : "#59637c"}">${lit ? "● " : ""}${status}</small></div></div>`;
  });
  $(".map").dataset.size = names.length;
  $(".map").innerHTML =
    (house
      ? floorplan() +
        ["Study", "Bedroom", "Lounge", "Office"]
          .slice(0, names.length <= 2 ? 0 : Math.min(names.length, 4))
          .map(
            (r, i) =>
              '<span class=room style="top:' +
              (i < 2 ? 3 : 92) +
              "%;left:" +
              pos[i][0] +
              '%">' +
              r +
              "</span>",
          )
          .join("")
      : "") +
    '<svg class=wire viewBox="0 0 100 100" preserveAspectRatio=none>' +
    links +
    "</svg>" +
    cards +
    "<div class=hub>" +
    bot +
    "<b>" +
    (t < 0 ? "Mediator" : "Battery") +
    "</b></div>";
  $(".map")
    .querySelectorAll(".tag b")
    .forEach((b, i) => (b.textContent = names[i]));
  $("#phase").textContent =
    t === plan.slots
      ? "Complete"
      : t >= 0
        ? "Power delivery"
        : step === delivery - 1
          ? "Schedule"
          : "Negotiating";
  $("#round").textContent = t >= 0 ? plan.time(t) : "Round " + log.at(-1)[3];
  if (t >= 0) {
    const active = plan.running(t);
    log.push([
      -1,
      t === plan.slots
        ? "Outage complete. " +
          plan.served +
          " of " +
          plan.asked +
          " served."
        : active.length
          ? "Supplying " + active.join(", ") + " for 15 minutes."
          : "No devices scheduled this interval.",
      "Battery",
      0,
    ]);
  }
  let feed = $(".feed");
  feed.innerHTML = log
    .map(
      ([i, m], j) =>
        `<div class=msg>${portrait(i)}<div><b></b><small>${j >= delivery ? "Delivery" : "Round " + log[j][3]}</small><p></p></div></div>`,
    )
    .join("");
  feed.querySelectorAll("b").forEach((b, j) => {
    b.textContent = log[j][2];
    b.parentNode.querySelector("p").textContent = log[j][1];
  });
  feed.scrollTop = feed.scrollHeight;
  $("#play").innerHTML = timer
    ? "Ⅱ Pause"
    : step === last
      ? "Replay"
      : icon("play") + "Play";
  $(".jump").innerHTML =
    t < 0 ? "Jump to power delivery →" : "↺ Back to negotiation";
  $("#count").textContent = step + 1 + " / " + (last + 1);
  $(".controls input").value = step;
  $(".metrics").innerHTML = [
    ["battery", "Battery remaining", plan.capacity - used + " Wh"],
    ["bolt", "Power draw", watts + " W"],
    ["users", "Resident agents", names.length],
    ["bot", "Agent model", model === "rules" ? "Rule-based" : "CrewAI"],
  ]
    .map(
      ([k, l, v]) =>
        `<div class="metric flex"><i>${icon(k)}</i><div><small>${l}</small><br><strong>${v}</strong></div></div>`,
    )
    .join("");
}
