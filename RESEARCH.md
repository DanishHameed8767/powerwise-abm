# PowerWise AI study protocol v0.1 — exploratory
Does adding resident history to negotiation improve worst-resident service across simulated outages? Does negotiation improve on an optimizer with the same information and authorized alternatives?

## Pilot
Run python pilot.py from the project directory to regenerate pilot.csv. M1 and M2 each start empty per sequence. Four residents, eight outages, one request each per event. Equal scarcity permutes submission order once per sequence. These permutations are symmetry checks, not independent evidence. Mixed demand varies power and deadlines, rotates essential status and allows two residents to halve duration. Assume all declared alternatives accepted. No physical deployment or human feedback. M1 and M2 differ in scheduling policy as well as memory.

## Before confirmation
Freeze code hash, environment lock, provider snapshot, prompts, scenario files and analysis plan before collecting held-out data. Separate development seeds 0–11. Independently verify schedules and ledger counts against small exhaustive examples. Check timeouts, exhausted reserves, simultaneous loads, infeasible requests, intermittent tasks, rejected offers, missing records and persistence. Require consent for every simulated tradeoff under an identical scripted rule. Record original eligibility before negotiation. Retain every failure, retry and billed call.

## Comparisons
Add a history-free M2 clone and a history-free M5 with identical auditor and prompts except ledger contents. Keep M4 as an additional baseline. Compare M5 with matched no-memory crew, M2 and M3 on common inputs. M2 already sees all declared alternatives; agents can restrict them. Test whether they improve realized outcomes under rejection, or cost more without benefit. No claim of new physical feasibility. Record changed decisions and compare each negotiated offer against the original schedule and unrestricted optimizer.

## Sampling and inference
Use paired independent household sequences with separate policy ledgers. Cross scarcity, household size, deadlines, recurring denials, essential demand, alternatives and inverter bottlenecks. Include abundant and impossible controls. Randomize submission and execution order, counterbalance resident roles. Estimate variance of paired differences on development cases before fixing sample size for 80% power and a 5 percentage point minimum meaningful gain. Repeat stochastic runs within each sequence. Do not treat individual outages as independent. 

Primary outcome: final minimum cumulative eligible satisfaction. Secondary: Jain, full service, longest denial run, duration delivered, essential completion, physical violations, negotiation resolution, fallback, latency and tokens. Report undefined rates separately, zero service explicitly. Report paired mean differences with household-cluster bootstrap 95% intervals and Holm adjustment for primary comparisons. Report failures as operational outcomes and separately show successful runs. Require zero observed physical violations and assess essential completion against a predeclared 2 percentage point loss margin. No superiority claim from pilot data.

## Paper
Write introduction and literature review, model and agent protocol, experimental methods, results with paired plots and uncertainty, failure cases, cost and limitations, conclusion and reproducibility appendix. Limit claims to synthetic scenarios and approved alternatives. Publish sanitized inputs, prompts, versions and outputs without credentials.
