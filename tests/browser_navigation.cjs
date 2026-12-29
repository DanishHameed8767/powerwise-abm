/* Optional UI regression: NODE_PATH=<playwright-core modules> node tests/browser_navigation.cjs
   POWERWISE_TEST_URL should point to a running test workspace. Only records created
   by this test are deleted; the test never runs a live provider. */
const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const base = process.env.POWERWISE_TEST_URL || "http://127.0.0.1:8551";
(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM_PATH || "/usr/bin/chromium",
    headless: true,
    args: ["--no-sandbox"],
  });
  const context = await browser.newContext({
    viewport: { width: 1440, height: 1000 },
    reducedMotion: "reduce",
  });
  const page = await context.newPage();
  const errors = [],
    created = { homes: [], cases: [], runs: [] };
  let runs = 0;
  page.on("pageerror", (e) => errors.push(e.message));
  await page.route("**/api/mode", (route) =>
    route.fulfill({ json: { live: false } }),
  );
  const records = [];
  page.on("response", (response) => {
    const kind = new URL(response.url()).pathname.match(
      /^\/api\/(homes|cases|runs)$/,
    )?.[1];
    if (
      kind &&
      response.request().method() === "POST" &&
      response.status() === 201
    ) {
      const saved = response.json().then((data) => {
        created[kind].push(data.id);
        if (kind === "runs") runs++;
      });
      records.push(saved);
    }
  });
  const waitHeading = (name) =>
    page.getByRole("heading", { name, exact: true }).waitFor();
  try {
    await page.goto(base);
    await waitHeading("Household & appliances");
    assert.equal(
      await page
        .locator(".journey [aria-current=step]")
        .innerText()
        .then((s) => s.includes("Household")),
      true,
    );
    await page
      .getByRole("button", { name: "Create a household", exact: true })
      .first()
      .click();
    await page
      .locator("[name=house_name]")
      .fill("Navigation check " + Date.now());
    await page.locator("#people [name=name]").fill("Sara");
    await page
      .getByRole("button", { name: "Continue to appliances", exact: true })
      .click();
    await page
      .getByRole("button", { name: "Save household & set power", exact: true })
      .click();
    await waitHeading("Power & outages");
    await Promise.all(records);
    assert.equal(runs, 0, "Saving household must not run a simulation");
    const homeId = await page.evaluate(() => selection.home);
    assert.ok(homeId);
    await page
      .getByRole("button", { name: "Add power & outage settings", exact: true })
      .first()
      .click();
    await page.locator("[name=initial_charge]").fill("80");
    await page
      .getByRole("button", { name: "Continue to outage times", exact: true })
      .click();
    await page.locator("#outage-windows [name=hours]").fill("2");
    await page
      .getByRole("button", {
        name: "Save power settings & review",
        exact: true,
      })
      .click();
    await waitHeading("Review & run");
    await Promise.all(records);
    assert.equal(runs, 0, "Saving power settings must not run a simulation");
    const caseId = await page.evaluate(() => selection.scenario);
    assert.ok(caseId);
    assert.equal(
      await page
        .locator(".journey [aria-current=step]")
        .innerText()
        .then((s) => s.includes("Review & run")),
      true,
    );
    assert.equal(
      await page
        .getByRole("button", {
          name: "Run simulation & view results",
          exact: true,
        })
        .count(),
      1,
    );
    await page.goBack();
    await waitHeading("Power & outages");
    assert.equal(await page.evaluate(() => selection.scenario), caseId);
    await page
      .getByRole("button", { name: "Continue to review & run", exact: true })
      .click();
    await waitHeading("Review & run");
    fs.mkdirSync("/tmp/powerwise-navigation", { recursive: true });
    await page.screenshot({
      path: "/tmp/powerwise-navigation/review-desktop.png",
      fullPage: true,
    });
    await page
      .getByRole("button", {
        name: "Run simulation & view results",
        exact: true,
      })
      .click();
    await waitHeading("Results");
    await page.locator(".result-overview .plan-verdict").waitFor();
    await Promise.all(records);
    assert.equal(runs, 1);
    assert.match(page.url(), /#\/results\?run=\d+/);
    await page.screenshot({
      path: "/tmp/powerwise-navigation/results-desktop.png",
      fullPage: true,
    });
    await page.reload();
    await waitHeading("Results");
    await page.locator(".result-overview").waitFor();
    await page.goBack();
    await waitHeading("Review & run");
    await page
      .getByRole("button", { name: "View saved results", exact: true })
      .click();
    await waitHeading("Results");
    await Promise.all(records);
    assert.equal(runs, 1, "Opening saved results must not run again");
    await page
      .getByRole("button", { name: "Watch the simulation", exact: true })
      .click();
    await waitHeading("Simulation");
    await page.locator(".rooms").waitFor();
    await page
      .getByRole("button", { name: "View simulation results →", exact: true })
      .click();
    await waitHeading("Results");
    await page
      .getByRole("button", {
        name: "Change power & outage settings",
        exact: true,
      })
      .click();
    await waitHeading("Power & outages");
    await page
      .locator(".choice-card.selected")
      .getByRole("button", { name: "Edit backup & outage times", exact: true })
      .click();
    await page
      .getByRole("button", { name: "Continue to outage times", exact: true })
      .click();
    await page.locator("#outage-windows [name=hours]").fill("3");
    await page
      .getByRole("button", {
        name: "Save power settings & review",
        exact: true,
      })
      .click();
    await waitHeading("Review & run");
    assert.equal(
      await page
        .getByRole("button", { name: "View saved results", exact: true })
        .count(),
      0,
      "Edited inputs must not offer stale results",
    );
    assert.equal(
      await page.locator(".journey li").last().locator("button").isDisabled(),
      true,
    );
    await Promise.all(records);
    assert.equal(runs, 1);
    await page.setViewportSize({ width: 375, height: 850 });
    assert.equal(
      await page.evaluate(
        () => document.documentElement.scrollWidth > innerWidth,
      ),
      false,
    );
    await page.screenshot({
      path: "/tmp/powerwise-navigation/review-mobile.png",
      fullPage: true,
    });
    await page.locator("#language").click();
    assert.equal(await page.locator("html").getAttribute("dir"), "rtl");
    assert.equal(
      await page.evaluate(
        () => document.documentElement.scrollWidth > innerWidth,
      ),
      false,
    );
    await page.locator("#language").click();
    await page
      .getByRole("button", {
        name: "Run simulation & view results",
        exact: true,
      })
      .click();
    await waitHeading("Results");
    await Promise.all(records);
    assert.equal(runs, 2);
    await page.evaluate(() => navigator.serviceWorker.ready);
    await context.setOffline(true);
    await page.reload();
    await waitHeading("Results");
    await page.locator(".result-overview").waitFor();
    await page
      .getByRole("button", {
        name: "Review settings for a new run",
        exact: true,
      })
      .click();
    await waitHeading("Review & run");
    assert.equal(
      await page
        .getByRole("button", {
          name: "Run simulation & view results",
          exact: true,
        })
        .isDisabled(),
      true,
    );
    await context.setOffline(false);
    await page.reload();
    await waitHeading("Review & run");
    await page
      .getByRole("button", { name: "Saved results & research", exact: true })
      .click();
    await waitHeading("Saved results & research");
    await page
      .getByRole("button", { name: "Compare recorded pair", exact: true })
      .click();
    await page.waitForFunction(() => current?.source === "recorded");
    await page.locator("#stage").waitFor();
    assert.equal(
      await page.locator(".journey").count(),
      0,
      "Historical research is distinct from household setup",
    );
    assert.deepEqual(errors, []);
    console.log(
      "PASS: household → power → review → results, no implicit runs, browser Back/refresh, replay, stale-result protection, mobile/Urdu, offline viewing and recorded research.",
    );
  } finally {
    await Promise.allSettled(records);
    for (const kind of ["runs", "cases", "homes"])
      for (const id of created[kind])
        await context.request
          .delete(base + "/api/" + kind + "/" + id)
          .catch(() => {});
    await browser.close();
  }
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
