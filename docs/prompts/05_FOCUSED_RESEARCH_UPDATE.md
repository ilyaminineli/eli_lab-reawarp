# 05 — Focused research update for a Reawarp capability

Research this capability before implementation:

Capability: [INSERT]
Target milestone: [M35–M42]
Creative problem: [INSERT]
Target platform: Windows desktop, Python 3.10+ baseline; CPU-first with optional GPU only when justified.

## Research tasks

- Search primary academic sources, project repositories, official model cards and official docs.
- Prioritise work from 2024–2026 where relevant, while including foundational sources when they are still technically necessary.
- Record publication date, model release date, latest repository release/commit and date checked separately.
- Verify code license, weights/model license, dataset/source-data terms and commercial redistribution conditions separately.
- Verify maintenance, Python compatibility, Windows support, dependency footprint, offline operation, weights size, CPU latency, GPU/VRAM needs and packaging complexity.
- Identify an interpretable non-ML baseline and compare it with the learned approach.
- Test whether a model solves the specific creative problem or only improves a generic benchmark.
- Investigate privacy implications and whether input data leaves the machine.
- Do not recommend an unmaintained or poorly licensed dependency just because a paper is interesting.

## Output

Provide:

1. Problem statement and baseline.
2. Shortlist of technologies with primary-source links.
3. Evidence table: capability, method, license, maturity, platforms, hardware, offline, risk.
4. Integration proposal behind an optional provider interface.
5. Reproducibility, caching and provenance model.
6. Benchmark protocol using real Reawarp assets.
7. Human evaluation plan.
8. Build/prototype/defer/reject recommendation.
9. Exact facts that need rechecking before release.

Do not write implementation code until the capability and acceptance criteria are approved.
