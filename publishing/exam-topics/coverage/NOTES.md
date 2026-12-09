# Coverage integration notes (orchestrator, 2026-12-09)

Items the draft.6 integrator must re-check from full source text before trusting a shard:
- civil_law/27.json was replaced by another worker after first write; original 27/09 conflict preserved in civil_law.summary.json (`conflicts_from_replaced_shards`).
- civil_law/36.json may have been rewritten by a late helper; re-validate.
- real_estate/30.json written concurrently by two workers (one overwrote); re-validate and check for lost gaps.
- appraisal_practice/19–23 (deepseek) used "highest-point part" heuristic; re-check against DESIGN 2nd-exam rules.
- appraisal_practice/26, 28, 29, 30: author could not read full source (tool output limits) — provisional, re-read fully.
- appraisal_practice/27 Q1: mixed 25-point question; methods recorded as secondaries without point split — confirm rule.
- appraisal_theory/36/02: purpose-app vs multiple-appraisals scope note citing 36/2 — resolve.
- real_estate source exists only for rounds 27–37 at b82ed982.
- appraisal_practice/32: author read only first 35 lines of each source — provisional; 32/01 (18-pt mixed, 12-pt income) needs explicit-points re-check.
- appraisal_practice/34–37: assignments partly reused existing samples — re-read fully.
- conflicts: practice 33/03 (복수 감정평가 장단점 — no practice secondary leaf), practice 36/04 (분묘기지권 성립요건 — no practice secondary leaf).
- 2026-12-09 re-verification of civil_law/27, civil_law/36, real_estate/30 (terra, full source): 8/120 assignments changed (~7%). Coverage shards are good for GAP finding, not as final labels — production labeling after freeze still needs its own independent review.
