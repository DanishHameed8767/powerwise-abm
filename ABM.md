# Repeated outages • offline reproduction

PowerWise supplies a two-round bargaining game. No model keys are needed. The dialogue comes from local decision rules. Changes to a minimum, a window or an earlier concession can change the next reply. Original household data and experiment calls are unnecessary.

## Try it

1. Start the app with python -m streamlit run app.py. Select Resident negotiation. Ignore the appliance sidebar while in this tab.
2. Keep 2 residents, 150 Wh and 100 W. Each person requests 60 minutes. Sara needs at least 30 and Ahmed needs 60. Ahmed can start after 30 minutes. Leave both Essential boxes clear.
3. Choose Counteroffers and click Run resident simulation. The opening is 45 minutes each. Ahmed declines. Sara can release 15 minutes. The final allocation should be Sara 0–30 and Ahmed 30–90. Each device draws 100 W.
4. Open Compare the same outages. One offer serves Sara for 45 minutes. Refill cannot fit Ahmed into the 45 minutes left. Negotiation permits a change to Sara's duration.
5. Choose the memory policy, run again and select outage 3. Sara insists on an hour after two shorter sessions. Ahmed is denied. Outage 4 resets Sara's minimum. Each run starts with a clean state. The app uses fixed order and identical outages for this walkthrough. The study changes order and varies the battery.
6. Try four residents, 150 Wh, 200 W, earliest 0, no priorities and minimums 15/15/15/60. Resident 3 receives a tentative 15 minutes. In round 2 the full-hour request displaces that tentative commitment. Review the final table before counting service.
7. Download the text conversation or CSV policy comparison. Paper results shows the experimental means, separate from the household you entered.

## Reproduce from this directory with Python 3.12

Install the project requirements first. Then use:

    python -m pytest -q
    python -m research.negotiation
    python -m research.verify_negotiation
    python -m research.mechanisms

These commands are offline. The first research command overwrites runs/negotiation. The data folder contains no household database. The earlier Research lab is the M1/M2 appliance study and uses different rules. The ABM uses 100 W per person, a two-hour horizon, flexible duration and an optional essential flag. There is no shared state between those workspaces.

## Read the results

* events.csv: one row per request. step and resident start at 0. Durations, windows and start use 15-minute slots. Zero delivery means denied. first is the initial vector for interactive policies and the final vector for direct/informed.
* paired.csv: one row per policy and eight-outage sequence. No independent replication is inferred from individual requests.
* means.csv: across-sequence averages. service = useful session fraction, minimum = lowest resident rate, minutes = mean per request, full = 60-minute fraction, streak = longest denial streak, repeat = adjacent shortened pairs, critical = essential service where applicable.
* contrasts.csv: policy minus baseline. Multiply proportions by 100 for percentage points. Wins mean numerically greater, which is adverse for denial streaks. All 95% intervals use paired household resampling.
* coverage_by_outage.csv: aligned useful-service counts across all policies. The informed benchmark has the same coverage as ordinary counteroffers by construction. It can allocate additional minutes differently.

The simulated agents are in powerwise/residents.py. The Streamlit replay lives in powerwise/ui/negotiation.py. The scenario generator and analysis live in research/negotiation.py. The independent CSV audit lives in research/verify_negotiation.py. The displacement and coverage checks are in research/mechanisms.py.
