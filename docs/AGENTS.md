# Klinexa AI agents

All agents live in `backend/app/agents/` and are registered in one registry. Each agent declares:

- `name`, `title`, `description`, `category`
- `roles`: who may run it (an empty list means every signed-in user; admins can run any agent)
- `inputs`: the form fields. The web app renders the form automatically from this list.
- `run(ctx, payload)`: returns an `AgentResult` with `output`, `summary`, `proposed_actions` and `used_llm`

## Run lifecycle

1. `POST /api/agents/{name}/run` with `{"input": {...}}`
2. The runtime checks the user's role, runs the agent and stores an `AgentRun` record: input, output, engine,
   duration and status.
3. If the agent proposed actions, the run is `pending_review`. Otherwise it is `completed`.
4. `POST /api/agents/runs/{id}/approve` (optionally with `{"selected": [0, 2]}`) executes the chosen actions in
   one transaction. `.../reject` discards them. Only the user who ran the agent, a manager or an admin can review.
   Changes to clinical documentation also require a clinician.
5. Every step is written to the audit log.

Action types: `update_encounter`, `add_diagnosis`, `create_invoice`, `create_communication`, `create_task`,
`create_appointment`.

## Engines

| Setting | Behaviour |
|---|---|
| `KLINEXA_LLM_PROVIDER=offline` (default) | The deterministic rule engine. Nothing leaves the server. |
| `anthropic` + `ANTHROPIC_API_KEY` | Claude adds SOAP structuring, extra coding suggestions, narratives and Copilot routing |
| `openai` + `OPENAI_API_KEY` | The same, using OpenAI |

If an LLM call fails, the agent falls back to the rule engine. These checks always run deterministically:
allergy and interaction checks, triage red flags and vital-sign thresholds, and critical lab values.
The LLM can add to these results but cannot remove them.

## Knowledge base

`backend/app/agents/knowledge.py` holds the starter knowledge: about 55 WHO ICD-10 codes with English and Serbian
keywords, 30 drug-interaction rules, allergy cross-reactivity, an abbreviated Beers list, triage rules, symptom
differentials, lab interpretation rules and patient message templates.
**Before clinical use, replace or extend it with licensed sources** (for example the national drug registry or a
commercial interaction database) through the same functions.

## Adding an agent

```python
from .base import Agent, AgentResult, register

@register
class DischargeSummaryAgent(Agent):
    name = "discharge_summary"
    title = "Discharge Summary"
    description = "Drafts a discharge letter from the encounter."
    roles = ("doctor",)
    inputs = [{"name": "encounter_id", "label": "Encounter", "type": "encounter", "required": True}]

    def run(self, ctx, payload):
        ...
        return AgentResult(output={...}, summary="Draft ready", proposed_actions=[...])
```

Import the module in `agents/__init__.py`. The agent then appears in the API and the web app automatically.
