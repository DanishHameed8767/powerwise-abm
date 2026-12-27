# PowerWise · Supervisor demonstration

## Before the meeting
Use demo.py. This route has no button for paid generation. Keep your network off after installing packages. Never upload or project .env. The project download excludes it. The resident experiment is separate from the general appliance planner in app.py.

1. On the original machine open a terminal in the directory containing demo.py. If the demo is running, go directly to http://127.0.0.1:8507. Otherwise run the local launch script below.
2. On a fresh machine unzip the project first. Install Python 3.12. In the extracted PowerWise folder, create a virtual environment with python -m venv .venv. Activate it with source .venv/bin/activate on Linux or macOS, or .venv\Scripts\activate.bat on Windows Command Prompt. Install once with python -m pip install -r requirements-demo.txt. Installation can require internet. No key is required for the demo.
3. Run python verify_demo.py for an independent preflight. Then run bash present.sh on Linux/macOS or present.bat on Windows. Alternatively use python -m streamlit run demo.py --server.address 127.0.0.1 --server.port 8507 --server.headless true --browser.gatherUsageStats false. Leave this terminal open.
4. Open http://127.0.0.1:8507. Use 85% browser zoom on a small projector. Open the paper to Table II in a second tab. A fresh browser tab resets selections. If the port is busy use --server.port 8508 and open the matching URL. Stop the server with Ctrl+C.

## Six-minute route

### 0:00–0:40 • Define the question
On Study replay say: “Does changing how residents negotiate affect who gets a useful session? Four people each want an hour. Both policies face exactly the same outage. Only the resident decision policy changes.”
Point at 82/96 versus 65/96. A useful session reaches its owner's minimum. It can be shorter than an hour. There are 24 household pairs, with four requests in each. The 96 requests in each arm are not independent households.

### 0:40–1:55 • Show why the decisions matter
Leave Matched household at 2000. Read across the four rows. Opening is 30 minutes each. Minimums are 60, 60, 45 and 15 minutes. The battery has 200 Wh and each appliance draws 100 W, so the household can distribute 120 device-minutes. Two devices may overlap. These are submission positions, not model IDs.
Open both Review offers panels. Point to R3 and R4 in successive rounds. “Rules authorize down to 45 and 15. GPT holds at 60 and 30. After one full hour there are only 60 minutes left. The solver can combine 45 and 15 but cannot combine 60 and 30.” Point to the final allocations. Rules: 60, 0, 45, 15. Crew: 60, 60, 0, 0. Each spends 200 Wh. Initial acceptances are provisional. The approved duration is a permission; the Python scheduler assigns actual service.
Open Check the power limits. Show how no row exceeds 200 W. Sum the eight slot readings and divide by four for Wh. Collapse the panels if the screen gets crowded.

### 1:55–2:40 • Prove where CrewAI enters
Click Replay recorded choices in CrewAI. Wait for the green status confirming four reproduced decisions and no new calls. Say: “The original study used GPT-4o mini to decide residents’ offers. Today the same CrewAI roles run with the saved replies. These are historical decisions. No new text is generated.” Click Verify all 24 pairs. Expect 48 matched schedules. These controls check different things. Only the selected household uses the CrewAI task replay. The batch check regenerates the rules and replays the recorded choices through the controller.
Change Matched household to 2003. There is 300 Wh, everyone can accept 45 minutes and no calls were needed. This is one of seven ties. Choose 2000 again before continuing.

### 2:40–3:40 • Answer the research question
Scroll to All 24 households · Table II. “Rules served more people in 17 households. Seven tied. CrewAI served more in none. The service difference is minus 17.71 percentage points for CrewAI versus rules. The household-paired 95% interval is minus 22.61 to minus 12.81. But CrewAI delivered 31 full hours versus 22.” Explain that 39 of 45 flexible decisions held the ceiling. This suggests a mechanism. It does not prove intent. Download 24 matched households to show the CSV underlying Table II.
Open Why counteroffers matter. This is the second, entirely scripted study. Read 68.59% for refill and 79.95% for counteroffers. The 11.35-point gain comes from unrounded paired rates. It is a comparison between protocols, not an LLM improvement.

### 3:40–4:45 • Run a new simulation in front of the supervisor
Click Resident negotiation. Keep two residents, 150 Wh available, 100 W simultaneous limit, four outages, Sara minimum 30 and Ahmed minimum 60, earliest 0 and 30 respectively. Leave both Essential boxes clear. Choose Counteroffers and click Run resident simulation. Open Negotiation replay by scrolling down. Explain: “The opening is 45 minutes each. Ahmed refuses. Sara releases 15 minutes. Sara receives minutes 0–30, Ahmed 30–90. That serves both within 150 Wh.” This two-person demonstration is freshly computed with local rules. It is not one of the four-person CrewAI pairs.

### 4:45–5:35 • Show agent memory
Change Conversation policy to Counteroffers with memory. Press Run resident simulation again. Scroll down to Choose outage. Select 3 by dragging the slider to its third tick or focus the slider, press Home and then the right arrow twice. Open the previous-outages panel. Sara took two shorter sessions and now requires 60. Ahmed still requires 60. The system serves Sara for 60 minutes and defers Ahmed. In outage 4 the two-person compromise becomes possible again. Show Compare the same outages. Save conversation and Download household comparison export only this example.
Say: “This memory rule prevents a third consecutive short session. It can also shift deprivation to someone else.” The paper measured memory in rule-based sequences, not repeated live GPT trials.

### 5:35–6:00 • Close
“Negotiation helped when reply ranges unlocked a feasible compromise. Our CrewAI residents often withheld that flexibility. Under this prompt, scripted residents served more people while GPT secured more full hours. The choice of objective changes which outcome we prefer.”

## Likely questions
- What is the agent? Each simulated resident has a private minimum, a rule or GPT decision, and a record of earlier service. The mediator shares previous numeric offers. The scheduler enforces the physical restrictions.
- Did you test CrewAI itself? There were 88 real model responses across 22 conflicts in the 24-pair study. Two openings required no bargaining. The current demo reuses those decisions. The comparison estimates the effect of the prompt, model and resident rules together. It does not isolate the orchestration library.
- Were the experiments matched? Each method received the same input and opening offer. The pilot used 12 different seeds and is excluded. Repeated offline trials used nine conditions, 60 household sequences, eight outages and six policies, yielding 25,920 schedules.
- What if the teacher wants another seed? Pick any ID from 2000–2023. Numerical minima are synthetic. Zero allocation means deferral. Household 2003 is a tie. The duration codes are in 15-minute units in the raw file. The screen and CSV use minutes.
- Why not ask everyone for the minimum immediately? That is the fully informed control. Under the scripted interval assumptions it matches the counteroffer count. Dialogue has value relative to restricted offers; the study does not show that GPT beats complete disclosure.
- What is still unknown? Real resident satisfaction, performance of other prompts, and how live LLMs distribute repeated losses. This project simulates outcomes and never controls a physical device.

## Recovery
If a new scenario fails, refresh and return to the defaults. A changed form needs another Run resident simulation click. The step slider replays the saved sequence. If CrewAI fails to load, use the two Review offers panels and the verified schedules. Tell the audience you are inspecting saved evidence. If the server is unavailable, use the accompanying PDF screenshots and comparison.csv. No live provider service is required.
