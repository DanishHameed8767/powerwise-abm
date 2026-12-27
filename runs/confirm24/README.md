# PowerWise • 24 independent household pairs

Start with runs/confirm24/comparison.csv. Within each row the four allocations are in identical shuffled submission order. A positive duration satisfies the private minimum. The two arms use the same household. A difference is CrewAI minus rule-based coverage, in percentage points. The pilot and previous case study are excluded.

To check the inference without any provider call, run python runs/confirm24/paired_stats.py from the extracted folder. The standard library is sufficient. For physical and consent checks run python runs/confirm24/verify.py with CrewAI installed for version reporting. These files do not request completions. The raw live.jsonl contains one pair per line with the opening vector, minimums, agent decisions, explanations, schedules and provider usage. Durations and starts in schedule data are quarter-hour slots. The CSV displays minutes. The provider IDs are included for auditing and are not API keys.

The code snapshots show the decision prompt, controller, scenario generator and scheduler. The original execution script is archived as run.py.txt for inspection and was not rerun. The API client was limited to one completion per decision, with retries off. Fresh generation costs money and is unnecessary to analyze the recorded evidence. The 24 records produced 88 completions. Household 2003 and 2015 automatically accepted every opening slot. Enrollment followed seed order without removing ties. The historical pilot is in pilot/. It is for planning only.

The runs/negotiation directory contains the earlier offline repeated-outage study, a separate dataset. Regenerate it only in a separate directory if you want to preserve the original. The analysis does not pool live and offline households.
