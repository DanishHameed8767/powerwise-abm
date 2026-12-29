# PowerWise household planner

Use [the web studio guide](STUDIO.md) to run the FastAPI and PostgreSQL application. With dependencies installed, use `bash studio.sh` and open http://127.0.0.1:8550/. The app opens with a guided household planner. Follow the numbered journey: Household & appliances → Power & outages → Review & run → Results. Saving settings advances to the next stage; the explicit “Run simulation & view results” action creates the plan. Essentials appear first in the results, with clear links to edit settings or watch the simulation. English/Urdu controls, mobile layouts, partial battery charge, timed recharging, solar/generator estimates, a bill diary and offline saved views are included. The full simulation, rule-based/CrewAI negotiation, resident participation, recorded experiments and exports remain available. Rules are the default and need no AI key.

## Legacy research interfaces and reproduction instructions

# PowerWise AI | Household agent negotiation

Start with [the supervisor walkthrough](SUPERVISOR.md). The paper's primary experiment is a matched comparison of CrewAI with rule-based residents. The repeated simulations in the second experiment are scripted. Both use 15-minute slots and a shared feasibility test.

**To present on Linux**, run `bash setup.sh` once, then `bash studio.sh`. Open http://127.0.0.1:8550. The setup script uses Python 3.12 or uv to create the project environment. On Windows use present.bat after installing dependencies. Its two tabs are Study replay and Resident negotiation. Requires Python 3.12 and requirements-demo.txt. Use python verify_demo.py to check the study records. No key is needed.

**For development** app.py also includes the separate household appliance workspace, ledger and earlier lab. Its live comparison can spend money. Use requirements.txt for that interface. The dashboard's historical study and a newly submitted paid request are different observations. Old planning documents are retained only as historical notes.

## Read in this order
1. demo.py mounts the two presentation tabs. powerwise/ui/study_demo.py displays the recorded experiment. powerwise/evidence.py validates matched inputs and recomputes the schedule from decisions.
2. powerwise/residents.py defines the residents and their consent rules, history, allocation and slot placement.
3. powerwise/crew_residents.py defines one CrewAI agent per resident and a typed authorization. The replay supplies saved choices to its backend. The deterministic scheduler is shared.
4. powerwise/ui/negotiation.py displays the interactive scripted simulation. research/negotiation.py creates the paper's offline matched conditions. research/verify_negotiation.py audits the event file.
5. runs/confirm24 contains the primary comparison. runs/negotiation contains the offline controls. Numeric durations in raw event data count 15-minute slots; comparison.csv uses minutes.
6. Run python -m pytest -q for the local tests. Class labels R1–R4 follow submission order. A model offer identifier of one refers to the first submitted request, regardless of its shuffled name.
