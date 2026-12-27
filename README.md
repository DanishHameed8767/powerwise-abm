# PowerWise AI · Compare CrewAI and rule-based residents

Read [CREWAI.md](CREWAI.md) first. Use requirements.txt for CrewAI. The resident study in ABM.md remains the rule-based baseline. Run resident simulation, open Rules vs CrewAI and choose Free preview for a no-charge walkthrough. GPT-4o mini requires explicit paid confirmation.

## Start here

Open a terminal in the folder containing app.py. If the existing environment is already active, skip setup. For a fresh copy use Python 3.12 with the dependencies available locally or install them once:

    python3.12 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt

For everyday use, run these from the project folder:

    source .venv/bin/activate
    python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8503

Open http://127.0.0.1:8503 in your browser. Stop the server with Ctrl+C. M1 and M2 run locally. All steps in the walkthrough use M2.

## Your first outage, step by step

1. Open the sidebar (top left on small screens). Type Practice under Household ID and press Enter. A new name starts a separate ledger. Keep the same name across outages to see history affect planning.
2. Leave the settings at 500 Wh usable output, 100 Wh protected reserve, 600 W inverter, and 2 hours remaining. Choose M2 · Fair optimizer. You now have 400 Wh to distribute. If you already used Practice, choose a new ID for the sample.
3. In Outage workspace, keep the four example requests. Ali's exam needs 180 Wh, lighting needs 100 Wh, and Sara and Ahmed each need 120 Wh. The total is 520 Wh. The household is short by 120 Wh.
4. Scroll to 3. Check the energy budget. Click Generate schedule. This makes a preview. Nothing has been recorded yet.
5. Look for the offers to Sara and Ahmed. Their two 30-minute sessions consume 60 Wh each. Alongside the exam and lighting that makes 400 Wh. Use **Ask about this decision** for a local explanation. The schedule lists the start of every 15-minute block. For example, 00:00 and 00:15 together mean the first half hour. The graph shows simultaneous demand in watts.
6. Check each Accept box if the proposed changes are acceptable. If you choose Reject, the app removes that particular alternative. Click Generate schedule again to see what fits. You can also reopen the request, edit it and choose Save request.
7. Choose **Approve and simulate completion** once. This records a complete outage. Open **Fairness & history** to check the ledger. Approval is the step that records a simulated completion. Grid restored · clear proposal discards the preview.
8. To see history in action, choose another new ID, such as Rotation. Set output to 200 Wh, reserve to 100 Wh, inverter to 100 W and hours to 1. Choose Start with an empty list. Add two different residents with identical 100 W, 60-minute, flexible requests. Use start 0, finish 60 and no alternatives. Save each request. Generate and approve the first schedule. Generate the next schedule under the same ID. The person who missed out should receive the next turn.

## Enter your own activity

Open ＋ Add an activity. For example, Sara wants 45 minutes of laptop work during the first hour.

| Field | What to enter | Example |
|---|---|---|
| Who needs it? | Use the same spelling in every outage so history follows the person. | Sara |
| What will they do? | A short activity name. | Laptop work |
| Device power | Watts drawn while running. | 60 |
| How many minutes? | Total running time, in 15-minute increments. | 45 |
| Can start after | Earliest allowed start measured from now. | 0 |
| Must finish by | Latest allowed end measured from now. | 60 |
| Importance | Essential goes first, then urgent. Flexible activities share remaining resources. | Flexible |
| Allow pauses | Enable only if the activity can stop and restart. | Off |
| Shorter session | One permitted reduced duration. 0 disables it. | 30 |
| Lower power setting | An actual supported wattage. 0 disables it. | 0 |
| Ask me before using a compromise | Require a checkbox before recording reduced service. | On |

Choose **Save request** before moving to another form. At 60 W for 45 minutes the laptop needs 45 Wh. A shortened 30-minute version needs 30 Wh. The scheduler considers shorter time and lower power separately.

If the outage starts at 6 pm and you want 6:30 to 7:30 pm, enter 30 and 90. The time window can be longer than the requested duration. A deferred request competed with others. An individually impossible request needs a different time window, duration, power rating or battery setting.

## Choose a planner

| Method | When to use it |
|---|---|
| M1 | Demonstrate fixed priority and submission order. |
| M2 | Plan locally with the household's service history. Recommended first run. |


## History and research

Fairness & history shows served requests divided by individually feasible requests. An accepted compromise counts once. Debt counts unmet eligible requests. The denial streak counts successive missed eligible requests. For a fresh demo change the household name. A household ID is a local label, not a login.

In Research lab keep M1 and M2 selected. Enter 500, 400, 500, 360 and two trials. Run comparison and select a metric, then Export observations. This gives 16 observations: four outages × two methods × two trials. Each trial begins empty and carries history across its own outages. Identical deterministic repetitions do not add independent households. The lab uses separate records from household approvals.

## How to read the code

Follow one click on Generate schedule:

1. app.py connects the sidebar to the three tabs. powerwise/ui/theme.py controls appearance.
2. powerwise/ui/sidebar.py loads the household. powerwise/ui/requests.py builds each Activity. powerwise/ui/workspace.py combines them into an Outage and handles draft review.
3. powerwise/planner.py calls plan(). It checks the full requests first. During a conflict it selects alternatives by policy, then verifies the schedule and projects the ledger.
4. powerwise/scheduler.py defines Activity and Outage. Read options(), schedule(), validate() and update() in that order. Every slot lasts 15 minutes. Loads are measured in W and the budget in Wh.
5. powerwise/storage.py commits approved outages to powerwise.db. powerwise/ui/history.py reads completed records. powerwise/ui/lab.py compares policies.
6. tests/test_system.py covers physical limits and fairness. tests/test_study.py checks matched policies. tests/test_ui.py and tests/test_workflow.py exercise the interface with temporary databases. Run python -m pytest -q from the root.

## Research files

Run research utilities as modules from the project root. python -m research.study defaults to local execution. python -m research.offline_cases writes runs/offline/offline.csv. python -m research.summarize_final reads the archived final_study directory. The source-only archive excludes the database, keys, archived observations and API logs. Keep archived observations separate from fresh runs.

research/pilot.py generates test sequences. research/study.py handles offers, consent and evaluation. research/bounded_flow.py preserves the original bounded CrewAI protocol. research/final_run.py and research/live_compare.py are paid experiment entry points guarded by an explicit live flag. The dashboard does not import these experiments.
