# Research map

Primary question: Does the prompted CrewAI resident policy change useful service versus truthful rule-based counteroffers when requests, constraints, mediator and scheduler are fixed?

* Table I: policy definitions in powerwise/residents.py. The fully informed policy is a coverage reference.
* Table II: runs/confirm24/live.jsonl → comparison.csv → paired_stats.py. One matched difference per household. Pilot excluded. Run python verify_demo.py for offline checks; no new completions required.
* Tables III and IV: runs/negotiation/means.csv and contrasts.csv. The primary offline contrast is counter minus refill. Memory is tested separately against ordinary counteroffers. Run python -m research.verify_negotiation to audit events. Regenerate in a separate copy with python -m research.negotiation followed by python -m research.mechanisms.
* Research scripts that generate new inference are outside the demonstration. tests/test_presentation.py blocks creation of a paid client during replay.
* PowerWise supplies simulated sessions, not measured utility or physical switching. Full hours and useful sessions have distinct denominators only when the analyst explicitly subsets requests. A resident getting zero minutes is unserved. Scripted memory can change the effective threshold.
