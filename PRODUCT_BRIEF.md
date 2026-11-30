# Product Brief — Agentic Customer Feedback Triage

## Target users
**Primary:** Customer Support (CS) officers and team leads at a B2B SaaS company who triage inbound feedback from email, chat, web forms, and reviews.  
**Secondary:** CS operations / QA who need an auditable trail of *why* a case was classified and which policies were consulted.

## Pain points
- Free-text feedback mixes billing, bugs, churn, abuse, and praise; manual triage is slow and inconsistent across agents.
- Relevant context lives in several places (CRM, order history, SOPs, company policy). Officers waste time hunting, or act without checking policy and create refund / escalation mistakes.
- Ambiguous messages (e.g. dissatisfaction that could be churn *or* a bug) get forced into one bucket, so the wrong playbook is applied.
- Pure LLM “summarize and suggest” tools hallucinate customer facts and invent policy citations, which is unacceptable for actions that move money or escalate risk.
- Leaders need reviewable output (confidence, flags, sources), not a black-box reply the agent already sent to the customer.

## Solution and why
A **grounded triage assistant** that turns one feedback submission into a structured report for a human to approve—not an auto-executor.

### End-to-end flow

```mermaid
flowchart TB
  subgraph IN["① Intake"]
    U["Web UI / API<br/>sample · upload · manual"]
    K["Optional: custom<br/>guidelines / policies"]
  end

  subgraph P["Pipeline"]
    C["② Classify — 1 LLM call<br/>category · secondary · urgency<br/>sentiment · confidence · rationale"]
    A{"Ambiguous?<br/>conf &lt; 0.6 or secondary set"}
    G["③ Context agent — tool loop ≤8<br/>lookup_customer · orders<br/>get_cs_guideline · search_policy"]
    R["④ Reporter — 1 LLM call<br/>summary · refs · actions<br/>only from gathered context"]
    X["⑤ Grounding — code, no LLM<br/>drop bad citations · pin customer<br/>flags · cap confidence"]
  end

  subgraph OUT["⑥ Output"]
    REP["FeedbackReport<br/>pending_review"]
    UI["UI: Report · Trace · JSON"]
    H["CS officer review<br/>approve / override / reject"]
    D["dispatch_actions — stub"]
  end

  U --> C
  K -.-> G
  C --> A
  A -->|yes: fetch both SOPs| G
  A -->|no| G
  G --> R
  R --> X
  X --> REP
  REP --> UI
  REP --> H
  H -->|approved| D

  OV["Officer overrides<br/>classification → rerun"] -.->|skips ②| G
```

| Stage | LLM? | Role |
|---|---|---|
| Classify | Yes (1 call) | Typed triage label |
| Context agent | Yes (tools) | Only *agentic* step — retrieve the right facts |
| Reporter | Yes (1 call) | Draft report from retrieved context only |
| Grounding | **No** | Enforce citations, confidence, flags in code |
| Human review | — | Gate before any real side effect |

**Why this shape**
- Autonomy only where it helps: retrieval is case-dependent; classification and report writing are fixed schemas (cheaper, clearer, easier to evaluate).
- Grounding in **code**, not only prompts, so the model cannot claim high confidence on unknown customers or cite policies it never fetched.
- Ambiguity is first-class: secondary category + both SOPs + low confidence + “confirm intent” action.
- Officers can override classification and rerun, and upload custom guidelines/policies, without changing the pipeline.
- Side effects (refunds, tickets) stay suggested until human review—safe default for CS.

## Success criteria
| Criterion | How we know |
|---|---|
| Usable triage artifact | Officer gets category, urgency, summary, customer context, policy/SOP references with IDs, and concrete next actions with owners / approval flags |
| Grounded citations | Every reference/action `basis` ID appears in the run’s retrieved sources; hallucinations removed and flagged |
| Safe under failure | Missing LLM, tool outage, or unknown customer still yields a degraded but usable report (not a crash) |
| Ambiguity handled | Dual-fit cases surface secondary category, `AMBIGUOUS_CLASSIFICATION`, and a confirm-intent action; confidence capped |
| Reviewable | Full step trace + saved `report.json` / `report.md`; UI shows report, trace, and JSON |
| Runnable demo | README setup; works with `OPENAI_API_KEY`; sample scenarios cover happy path, critical bug, ambiguity, abuse, and tool failure |

## Assumptions and limitations
**Assumptions**
- Feedback is single-message intake (not a long multi-turn thread).
- CRM, SOPs, and policies are available as structured/searchable sources (demo uses local JSON; production would call real APIs).
- A CS officer remains in the loop before money moves or escalations fire.
- Categories are a closed set aligned to existing SOPs (`bug_report`, `billing_issue`, etc.).

**Limitations (deliberate for a 6–8h scope)**
- Mock data, not live CRM/ticketing; keyword policy search (no vector DB at this corpus size).
- Human review / dispatch is stubbed in code; the web UI focuses on intake, inspection, classification override, and knowledge upload.
- No customer clarifying questions, batch queue, or full eval harness yet—depth on the required flow and failure handling over breadth.
- Classifier/reporter quality depends on the chosen model; offline tests use a fake LLM to lock grounding and tool behavior without API spend.
