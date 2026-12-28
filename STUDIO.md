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

1. Open Simulation. Press Play or step forward to a reply. The speaker lights up. Switch to Show network and back while playing. Jump to power delivery, then advance 15 minutes to see the battery fall. Device times are minutes after the outage starts.
2. Choose Households. Duplicate the sample, rename a resident, change their device wattage, then save. A household has one device request per resident, up to six. Everyone requests 60 continuous minutes. Minimum is the shortest useful uninterrupted time. Earliest start and deadline are offsets from outage start. Essential requests receive priority in the allocation score.
3. Duplicate an outage scenario and choose Household mode for custom wattages. Study mode fixes every device at 100 W. Battery capacity is in Wh. The reserve is excluded before negotiating. Peak power in W limits simultaneous devices. Each two-hour outage has eight intervals. Set three outages and the memory policy for a history example.
4. New simulation → select the household and scenario → Compare both → Run & save. Choose a model or outage in the toolbar. Each outage begins with the same capacity and the same requests. History evolves separately per engine within that saved run. Rule-only runs can also explore the other scheduling baselines.
5. View results to inspect matching schedules, conversation, served requests, utilization, repeat cuts, denial streaks and Jain fairness. Equal allocations have an index of 1. The index is undefined if no one gets service. Export JSON includes full input snapshots and decisions. CSV contains per-outage metrics.
6. Run history reopens saved runs even after their input records are changed or deleted. Deleting a saved run deletes its snapshot. Recorded experiments offers all 24 pairs, the matched service comparison, and task replay. Click Run CrewAI with saved replies. This executes the resident tasks with archived decisions and verifies durations, starts, device loads and choices against the original. Use the engine selector to switch between schedules.

## Agent provenance

The default local pairing uses the existing rules and the actual CrewAI resident roles, tasks and shared scheduler. The preview adapter picks the longest permitted duration when a model decision is needed. Preview outcomes measure scripted behavior only. Recorded study outcomes are the original GPT-4o mini decisions on the 24 matched study households. Each is one outage per household. The rules and offline preview cost zero provider calls. Historical counts refer to the original collection.

Live inference is disabled by default. To enable it, copy .env.example to .env, fill in one key, keep POWERWISE_ALLOW_PAID=1 and restart the server. POWERWISE_PROVIDER selects groq (gpt-oss-20b), gemini or openai. Process environment variables override .env. The free-tier providers are paced to nine requests per rolling minute, so a run with many conflicts can pause. A live run stores its model name and must not be pooled with the recorded GPT-4o mini study. Leave the key blank for the offline demonstration. Do not share key files or household exports.

## Tests

Run bash studio.sh --check for PostgreSQL CRUD and snapshot checks in a disposable schema. With pytest installed, run .venv/bin/python -m pytest tests/test_studio.py -q for offline agent checks. The older Streamlit research scripts and their additional dependencies remain in the original repository for reproducing older work.
