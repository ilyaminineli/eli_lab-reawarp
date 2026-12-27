# Reawarp strategy and development prompts

This folder contains reusable prompts for continuing the Intelligent Creative Laboratory strategy with Deep Research, Deep Analysis and implementation agents.

## Prompt order

1. [00 — Master strategic deep analysis](00_MASTER_STRATEGIC_DEEP_ANALYSIS.md)  
   Re-open the entire question and update the vision against the current repository and current research.

2. [01 — Repository reality audit](01_REPOSITORY_REALITY_AUDIT.md)  
   Verify code, tests, branches and milestones before proposing implementation.

3. [02 — Architecture and subsystem design](02_INTELLIGENCE_ARCHITECTURE_REVIEW.md)  
   Turn a selected capability into typed contracts and integration boundaries.

4. [03 — Milestone planning and acceptance design](03_MILESTONE_PLANNING.md)  
   Decompose the chosen feature into a dependency-aware milestone with tests and evidence.

5. [04 — Implementation agent handoff](04_IMPLEMENTATION_AGENT_HANDOFF.md)  
   Delegate bounded code work without losing invariants, context or reviewability.

## Operating rules

- Treat [docs/STRATEGIC_REASSESSMENT_2026_12_07.md](../STRATEGIC_REASSESSMENT_2026_12_07.md), docs/strategy/INTELLIGENT_CREATIVE_LAB_VISION.md, docs/strategy/INTELLIGENCE_ARCHITECTURE.md and docs/strategy/ROADMAP_M35_M42.md as the current strategic package.
- Before new implementation, verify tracked test files and latest Actions logs. A pytest no-files/zero-collected result is an M35 blocker; never count compile success as test success.
- M27 Generator intent integration is already present via CompositionIntentEditor and MainWindow. Verify its live path and focus follow-on work on local multi-scale mutation scheduling rather than duplicating the UI/engine integration.
- Treat the four IDM guides as governing creative principles, not as an implementation specification.
- Treat current source code, tests and project fixtures as truth about what exists.
- Distinguish implemented, partial, planned, gated and human-acceptance-open status.
- Use the latest target branch and report the exact commit SHA and branch.
- Preserve the canonical Score, deterministic render path, immutable source assets and explicit human approval.
- Do not silently alter the product direction. Proposals that materially change scope must be presented as alternatives with trade-offs.
- All research claims must include primary-source links and checked dates. Verify publication date separately from event/release date.
- Never claim musical quality can be objectively ranked. Metrics inform listening.
- No agent should directly commit to main. Work on an explicitly named feature branch or the branch assigned by the user.
- Do not claim implementation complete until code, tests, docs and human acceptance evidence all agree.

## How to use

Start with prompt 00 for a broad reassessment. After choosing a concrete capability, run 01 and 02 against the actual branch. Use 03 to establish an implementation plan, then give 04 to each implementation agent. Run 01 again before merging.

Prompts are intentionally strict: the goal is cumulative, evidence-based development, not another speculative feature list.
