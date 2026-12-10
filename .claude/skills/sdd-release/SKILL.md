---
name: sdd-release
description: Evaluate release readiness for a completed spec-driven change. Use when preparing a production rollout, shipping a feature flag, merging to release branch, or preparing a rollback plan. Require actual verification, independent review, monitoring and authorized human acceptance of residual risk; never deploy automatically.
---

# /sdd-release — evidence-based go/no-go

## Goal
Create a release decision packet that an authorized human can use to deploy safely. Running this skill **does not itself deploy** or grant permission to deploy.

## Preconditions
Read approved requirements/change, D4 evidence tied to current revision, independent review, drift report, migration/feature flag decisions, production topology and incident playbooks. If information is absent, state `NOT VERIFIED` rather than inferring success.

## Procedure
1. **Target identity:** define code hash/revision, spec version, affected modules, target environment, rollout audience, release owner and change window (if actually known).
2. **Gate review:** enumerate D1 product approval, D2 design/security/data approvals, D3 implementation scope, D4 tests/contract/functional evidence, drift status and code review. Note expiration of evidence if code changed.
3. **Operational readiness:** observability, alert thresholds (approved or unknown), expected resources/costs, data retention, audit logs, feature flag/config, owners on call and support communications.
4. **Migration / rollback:** evaluate expand-contract compatibility, safe rollback of code **and data**, irreversible steps, queue/job replay, third-party effects and how to halt rollout.
5. **Deployment strategy:** select controlled rollout/canary/feature flag/full release based on risk and available infrastructure. Don't invent a flag that's not implemented.
6. **Define validation probes:** smoke tests and business outcome checks *after* rollout, with rollback criteria and watch owner. This is a proposal unless performed.
7. **Record residual risks and waivers** with named approving authority; critical unresolved permission/data safety issues should lead to `NO-GO`.
8. Make verdict `READY_FOR_HUMAN_GO_NO_GO`, `NO_GO`, or `INCOMPLETE`. Only after an authorized human approves can a deployment action be contemplated using permitted tools and existing process.
9. If actually deployed by a permitted tool after explicit instruction, report the exact result; otherwise end at the decision packet and state `NOT DEPLOYED`.

## Artifact
`.sdd/changes/<id>/release.md` as in `references/playbook.md`. Do not claim runtime health or completion of monitoring before it happens. Never turn hypothetical success into actual evidence.

## Critical blocks
Unreviewed auth/policy change; inconclusive migration rollback with material data-loss risk; failing critical acceptance tests; unknown blast radius; missing authorized operator; uncontrolled external side effects. Escalate rather than rationalizing away.

Read `references/common.md` for gate boundaries.
