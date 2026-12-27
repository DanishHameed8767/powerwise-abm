# PowerWise • household bargaining with CrewAI

From the extracted directory, use Python 3.12 with the packages in requirements.txt. Run:

    python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8505

## Try both sides without spending credits

Open Resident negotiation. Keep the sample pair and choose Counteroffers. Click Run resident simulation, then Rules vs CrewAI. Free preview runs the CrewAI tasks with fixed holdouts. No provider key is needed. The two sides see the same initial offer of 45 minutes per person. The rule-based resident can release 15 minutes; the scripted resident holds out. Use Clear comparison to return to setup.

## Optional live run

The live button sends paid requests. Use a project-root .env containing OPENAI_API_KEY or define that variable in the environment. The server process reads it. Do not include the file in shared copies. Use only on a trusted local machine. The live run uses gpt-4o-mini via the official OpenAI client with CrewAI BaseLLM. No local model setup or alternate provider is used.

Choose one outage for the smallest comparison. Review the maximum paid requests, enable the paid checkbox and explicitly click Run CrewAI comparison. Replay and download use the stored responses. Each resident gets at most one structured model request per conflicted outage. Four outages and six residents allow up to 24 calls. HTTP retries are disabled. A failed attempt can still be billable. No-conflict cases need zero completions. The client has a 100 completion-token limit per response. The token figure includes input and output tokens returned by OpenAI.

## How to interpret the experiment

The rule and CrewAI runs share the scenario, requested duration, private minimums, essential flags, slot constraints, initial mediator and final optimizer. Acceptance of an adequate first offer is automatic in both. When a minimum is missed, the resident can counter or withdraw. A provisional acceptor can then choose how far to concede. A positive code authorizes its duration through the displayed upper bound in 15-minute steps. Zero withdraws consent. The model supplies a structured code and a short statement. The binding action is always the checked code. The solver may defer an authorized request. Each resident agent is a CrewAI Agent executing its own Task in a single-agent Crew. The Python mediator passes public responses and each agent’s own context, without a shared private memory. Numeric identifiers replace resident names in prompts.

Select Counteroffers with memory for repeated outages. Both policies enforce the same two-reduction floor rule. Their histories evolve separately. Starting conditions match; after different decisions future private minima may differ. The transcript is per outage. Totals cover the selected number of outages. All comparison data is session-local until downloaded. The separate Paper results table contains the original rule-based study only. Scripted previews and mock tests provide no evidence of model quality. No new live trial is included.
