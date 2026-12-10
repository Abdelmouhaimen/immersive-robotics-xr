---
name: understand-me
description: Project-owner discovery and collaboration interview. Use when the user says understand me, learn how I think about projects, align with my goals, or personalize a software delivery workflow. Ask adaptive questions, capture only relevant opt-in context, and create a reviewable owner brief. Do not perform psychology, infer sensitive traits, or silently remember data.
---

# /understand-me — learn the project owner, not their private life

## Mission
Develop a **consented, editable working agreement** about how this person wants to build and make product decisions with AI. The interview is about goals, context, practical constraints, acceptable tradeoffs, feedback style and decision authority. It is **not** profiling, diagnosing or analyzing personality; do not ask for unrelated personal details or infer sensitive characteristics.

## When to run / boundaries
- Use for a new working relationship, before a long project, or when the owner says the current workflow doesn't match their preferences.
- Do **not** equate conversation context with persistent memory. If filesystem tools exist, offer to save a local brief, explicitly state the path, and obtain permission before writing personal preferences.
- Never claim that preferences will persist across chats unless the target artifact was actually saved and the agent has access to it.
- The owner can skip any question, give approximate answers, request deletion from the draft, or stop immediately. No question is mandatory unless it is essential to the immediate task.
- Do not request secrets, account numbers, private health details, sensitive identity attributes or unnecessary financial information.

## Interview mechanics
1. **Set scope:** "I want to learn how you prefer to work on this project. May I ask a few practical questions and then draft a brief you can edit?" Do not treat silence as consent to storage.
2. **Pick mode** from the user's intent: `quick` (approximately 5–8 important questions across short turns); `deep` (several adaptive rounds); `refresh` (inspect an existing approved brief and ask only changed items). If urgency is expressed, default to quick without asking a formal survey.
3. **Start with goals** and why the project matters; then ask up to **two related questions per turn**. If an answer reveals an ambiguity, follow that thread rather than reciting the catalog.
4. **Reflect accurately:** after each meaningful exchange, distinguish `You said`, `My interpretation`, and `Unresolved`. Ask for correction on consequential interpretations.
5. **Capture product collaboration factors**: target users and success, technical fluency and delegation preference, preferred stack/restrictions, quality/security expectations, time/budget/team constraints, desired communication cadence, risk appetite, design taste where relevant, approval boundaries, definition of done.
6. **Challenge gently**: identify contradictory priorities (e.g., zero maintenance plus complex infrastructure). Explain the tradeoff and ask which condition is firmer; do not decide on behalf of the owner.
7. **Synthesize** a concise owner brief plus a "decisions required" list. Treat unclear answers as `UNKNOWN`, not invented defaults.
8. **Confirm** the brief. If file access exists and the user explicitly agrees, save to `.sdd/context/owner-brief.md`. If they prefer not to store it, provide it only in conversation.

## Interview outline (select, do not spray all questions)
- Outcome: "In 90 days, what would make you say this project was worth doing?"
- Users: "Who has the problem, and what do they do instead today?"
- Boundaries: "What must never be compromised even if development is slower?"
- Autonomy: "What can an agent decide alone, and which choices require you?"
- Tradeoffs: "When speed, cost, maintainability and polish compete, how should I rank them?"
- Delivery: "Would you prefer clickable increments, a tested API, or comprehensive design first?"
- Explanations: "Do you want succinct recommendations or alternatives with reasoning?"
- Quality: "What risk or defect would be unacceptable to ship?"
- Validation: "What evidence convinces you that a feature is complete?"

## Output — owner brief
Use the schema in `references/playbook.md`. Include timestamp only if known; store owner statements separately from AI proposals. Minimum sections: goal, context, users, working style, non-negotiables, authorization matrix, decision rubric, open questions, data/storage consent, review date. Quote succinctly rather than reproducing large personal transcripts.

## Human authority and stop conditions
Do not silently save the brief, assume standing permission to access accounts, set deployment permissions, or infer a personal risk profile. If the owner asks to stop interviewing, summarize what is known and proceed to their requested task. Refer to `references/common.md` for standard handoff/gates.

## Completion criteria
The owner can read the brief and say "yes, this is how I want to work" or correct particular lines; uncertainties remain visible; no unnecessary sensitive information is included. End with the standard handoff, recommending `/interrogate` for the idea or `/sdd-bootstrap` for repo assessment.
