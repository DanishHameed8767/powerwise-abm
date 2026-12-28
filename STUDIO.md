# PowerWise simulation studio

## Start locally

Run as your normal Linux user with Python 3.12 or uv, PostgreSQL server tools (initdb and pg_ctl), and Bash installed. A first installation downloads packages. The web app uses FastAPI, PostgreSQL and static HTML/CSS/JavaScript. It has no Streamlit runtime requirement.

```sh
bash setup.sh
bash studio.sh
```

Open http://127.0.0.1:8550/ and keep that terminal running. Use Ctrl+C to stop the web server. Run bash studio.sh again to reopen it. You can use POWERWISE_PORT to change the HTTP port. The local cluster uses a private Unix socket under the PowerWise data directory. See studio.sh for its location. The cluster persists after stopping the web server. With an existing PostgreSQL installation you can instead supply DATABASE_URL as a psycopg connection string to a dedicated empty database with schema creation privileges.

This is a local, single-workspace application. The database contains names and transcripts. Anyone using the local app shares that workspace. API routes are documented at /docs.

## Supervisor demonstration

1. Open Simulation. Press Play to follow the negotiation, then jump to power delivery. Times are clock times. Each step is 15 minutes. The home view shows what each appliance is promised after every message, then what is running. The replay ends with a plain-language result beside the conversation, compared with the other version if the run has one. The four numbered steps jump between requests, negotiation, plan and delivery.
2. Choose Households. A home has up to six residents and 16 appliances. Each appliance has an owner or is Shared, a wattage, a running time, a priority, a time window and optional alternatives: a shorter time, a low setting, or separate intervals. Motors can have a start-up surge.
3. Edit an outage scenario to set its start, length and number of outages, and the battery, inverter and recharge. Usable energy is battery x safe share x inverter efficiency, minus the emergency reserve.
4. New simulation, then choose fixed rules, or fixed rules and live AI. Both begin with the same first outage. Battery charge and service history then evolve separately.
5. View results compares critical needs met, requests served, energy, fairness between residents and appliances that never ran. Export JSON or CSV from there.
6. Run history also opens runs from the earlier one-hour model and the 24 recorded study pairs. Households saved by the earlier model remain in the database but are not listed.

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

Run bash studio.sh --check for PostgreSQL CRUD and snapshot checks in a disposable schema. With pytest installed, run .venv/bin/python -m pytest tests/test_studio.py -q for offline agent checks. The older Streamlit research scripts and their additional dependencies remain in the original repository for reproducing older work.
