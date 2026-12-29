# PowerWise simulation studio

## Start locally

Run as your normal Linux user with Python 3.12 or uv, PostgreSQL server tools (initdb and pg_ctl), and Bash installed. A first installation downloads packages. The web app uses FastAPI, PostgreSQL and static HTML/CSS/JavaScript. It has no Streamlit runtime requirement.

```sh
bash setup.sh
bash studio.sh
```

Open http://127.0.0.1:8550/ and keep that terminal running. Use Ctrl+C to stop the web server. Run bash studio.sh again to reopen it. You can use POWERWISE_PORT to change the HTTP port. The local cluster uses a private Unix socket under the PowerWise data directory. See studio.sh for its location. The cluster persists after stopping the web server. With an existing PostgreSQL installation you can instead supply DATABASE_URL as a psycopg connection string to a dedicated empty database with schema creation privileges.

This is a local, single-workspace application. The database contains names and transcripts. Anyone using the local app shares that workspace. API routes are documented at /docs.

## Everyday household planning

The app opens on **My power plan**, with a clearly labelled example household on a fresh workspace. Choose **Set up my home** for a four-step setup:

1. Name the household, optionally enter a city, and add up to 12 people or family groups.
2. Choose appliances from editable presets. Mark what is essential, important or able to wait. Mark which appliances are actually connected to backup. “Keep on throughout each outage” makes the duration grow with the outage; fixed-time tasks retain their requested duration. Up to 30 appliances are supported.
3. Choose UPS/battery, solar, generator, mixed sources or no backup. Battery setup uses the bank voltage and Ah rating and asks for **current** charge. Battery protection, charging and output limits are under expandable settings. Solar must actually be available during grid outages; an ordinary grid-tied installation should not be assumed to provide backup.
4. Enter individual outage times, days and durations in 15-minute increments, from 15 minutes to 12 hours. Day 1 is the first day of this relative calendar. Put outages in order without overlaps. Grid power is assumed available between them. Save and make a plan using local rules, or explicitly choose a rules/CrewAI comparison if a provider is configured.

The home screen lists essentials first and explains which appliances get power or must wait. Update battery charge and regenerate the plan as conditions change. **Test +1 hour** compares the first outage with one extra hour using rules only. It creates no saved run and makes no AI call. Fixed-time requests keep the same duration; appliances marked “throughout outage” require more energy. The plan is an estimate, not a live connection or an equipment controller.

English and Urdu are available for the guided setup and everyday planner. Detailed simulation transcripts and some technical settings remain in English. The interface supports mobile layouts, keyboard focus and reduced motion.

## Simulation and research workflow

1. Open **Simulation**, then make a plan or open a run from **History**. Press Play to follow the negotiation, or jump between requests, negotiation, plan and delivery. Each delivery step is 15 minutes. The home view shows what each appliance is promised after every message and then what is running.
2. Switch between engines and individual outages. Each outage uses its own clock time, duration and battery state. The replay ends with a plain-language result beside the conversation, compared with the other version if one exists.
3. **View results** compares essential needs met, requests served, energy, fairness and appliances that never ran. Export JSON or CSV; exports include the household/scenario snapshot, and CSV includes outage times, charging and estimated fuel cost.
4. **Play as a resident** lets a person make concessions during the first outage and compares that result with rules. **Say what you need** uses live AI to draft an editable appliance request.
5. **History** also contains the 24 recorded study pairs and the older one-hour model. Households saved by the earlier model remain in the database but are not listed. Recorded experiments stay separate from the newer household simulation.

Old scenarios keep their original full initial battery and fixed `recharge_wh` defaults. When editing one in the setup wizard, a checkbox preserves fixed recharge until the user switches to a charger input. New guided scenarios use charger watts × grid-on hours × charging efficiency, capped at full capacity. Existing run snapshots are not rewritten.

## Power sources and model limits

Battery usable energy respects the protected share, inverter efficiency and emergency reserve. Initial charge is an estimate supplied by the user, not assumed full for a newly guided setup. Charge and fairness history carry across outages independently for each engine.

Solar follows a simple sine-shaped daylight profile scaled by the user's expected usable midday output and daylight hours. It is not a weather forecast. Solar-only setups without batteries show a clear notice when an outage is outside those hours or only partly covered by daylight. The setup wizard previews this notice before saving; existing saved results also show the explanation without rewriting their snapshots. Generator power is available for the configured start offset and running duration in each outage; fuel cost is running hours × user-entered litres/hour × Rs/litre. All sources share one continuous and motor starting output limit, so the user must configure values appropriate to the actual wiring.

The scheduler enforces energy **at every time slot**, including a finite battery store and source curtailment. It cannot use future solar to power an earlier task, store energy without a battery, or discharge below the protected reserve. Surplus sources can recharge the simplified store during an outage. Storage uses an AC-equivalent energy budget with fixed inverter efficiency; separate source-to-battery charging losses and charger power limits during outages are omitted. Grid recharging uses the separate configured charging efficiency. Battery ageing, chemistry, temperature, discharge-rate effects and detailed appliance duty cycles are also omitted. Presets are editable estimates, not measurements. Do not use this simulator to plan power for medical equipment.

## Electricity costs and offline use

**Electricity costs** stores one bill per household and month: units, total rupees and an optional note. The database rejects duplicate months. Editing a bill updates it; deleting a household deletes its bill diary while saved runs retain their snapshots. No bill reference number or CNIC is collected.

The calculator uses user-entered normal/peak rates, fixed charges and taxes/adjustments. Peak units are part of total units, not extra. It is a transparent flat-rate estimate, **not an official tariff, slab, protected-consumer eligibility or solar settlement calculator**. Check the current bill for applicable rates and conditions.

After an online visit, a service worker caches the app files and read-only library/run responses. The browser also stores the latest household plan so that viewing a research replay does not replace the everyday plan. Saved views can reopen without the local server; creating or editing plans still needs the server. Writes and AI requests are never queued or replayed offline. **Clear offline copy** removes this app's cached data and unregisters its worker. A later connected visit creates a new copy. This remains a local shared workspace, not a hosted multi-household account service.

## How the household model decides

1. The scheduler tries every request in full. If all possible requests fit, nobody is asked anything.
2. Otherwise the mediator names what has no power and asks residents which of their own alternatives they offer. There are at most two rounds.
3. Rule-based residents offer changes to flexible appliances first. In round two they offer changes to important ones, and to a critical one only if it would otherwise fail. AI residents choose for themselves.
4. Shared appliances follow one fixed house rule for both resident types.
5. The scheduler serves critical, then important, then flexible requests. It favours residents with a lower service record when fairness is on, then prefers more requests served and more full requests. It enforces energy, continuous power, surge, time windows and consent.

The example wattages are typical values, not measurements. The battery model leaves out ageing, temperature and discharge rate. This is a simulation. Do not use it to plan power for medical equipment.

## Say what you need

Pick a resident and type a sentence such as "I have an exam at 8 and my laptop is nearly dead". Live AI turns it into an appliance, a time and a priority. Nothing is saved until the person confirms the form, where every value can be edited and guessed values are listed. The confirmed request is saved to the household, and fixed rules can run a new simulation straight away. This feature needs an AI key and sends the sentence to the configured AI service.

AI can misjudge a request. In testing it marked a cricket match as critical because the sentence demanded it, so check the priority before confirming.

## Play as a resident

Choose one person and make that person's decisions during the first outage of the scenario. The other residents follow fixed rules or live AI. The result card compares the outcome with the same outage decided entirely by rules, and the run is kept in Run history. No AI key is needed when the others use rules.

## Agent provenance

Rule-based runs make no provider calls. Live runs use one CrewAI agent per resident. The provider receives appliance details and each resident's situation, not names. Recorded study outcomes are the original GPT-4o mini decisions from the earlier one-hour model. They say nothing about the realistic household model, which needs its own experiment.

Live inference is disabled by default. To enable it, copy .env.example to .env, fill in one key, keep POWERWISE_ALLOW_PAID=1 and restart the server. POWERWISE_PROVIDER selects groq (gpt-oss-20b), gemini or openai. Process environment variables override .env. The free-tier providers are paced to nine requests per rolling minute, so a run with many conflicts can pause. A live run stores its model name and must not be pooled with the recorded GPT-4o mini study. Leave the key blank for the offline demonstration. Do not share key files or household exports.

## Tests

Run bash studio.sh --check for PostgreSQL CRUD and snapshot checks in a disposable schema. With pytest installed, run .venv/bin/python -m pytest -q for the full suite. tests/test_energy_planner.py covers partial charge, calendar gaps, source timing, battery capacity, disconnected circuits, continuous loads and first-outage resident play. The older Streamlit research scripts and their additional dependencies remain in the original repository for reproducing older work.
