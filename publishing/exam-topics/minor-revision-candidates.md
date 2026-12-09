# Taxonomy 0.1.x minor-revision candidates (taxonomy-first; collected during L2/L3 labeling)

Do not relabel these until a reviewed minor revision adds/widens a leaf.

| Question | Tested point | Found by | Note |
|---|---|---|---|
| accounting/22/38 | Decision under uncertainty: expected profit, conditional opportunity loss, value of information (machine purchase is background) | blind labeler gpt-6.2-sol, 2026-12-09 | neither capital budgeting nor short-term relevant cost leaf holds it |
| appraisal_law/32/34, appraisal_law/36/34 | 신탁등기 (trust registration: application, recording, 촉탁) — rules specific to trust registration | blind labeler gpt-6.2-sol, 2026-12-09 | draft.5 review had listed 32/34 under `application` as a non-blocking boundary example; blind labeler says no leaf holds the tested rules → decide widen vs new leaf |
| appraisal_law/23/40 | 복수 수탁자의 합유 표시와 신탁등기 절차 | blind labeler gpt-6.2-sol, 2026-12-09 | same 신탁등기 cluster as 32/34, 36/34 (3 questions) |
| appraisal_law/23/07 | 폐지된 일반미관지구의 법정 구분 (historical district type) | blind labeler gpt-6.2-sol, 2026-12-09 | check historical-area OR rule / zoning leaf historical_terms |
| real_estate/34/23 | general functions of real-estate finance (not limited to housing finance) | blind labeler gpt-6.2-sol, 2026-12-09 | check housing-finance leaf added in draft.6 vs general finance leaf |
| real_estate/36/26 (low confidence) | 공간재구조화계획 | blind labeler gpt-6.2-sol, 2026-12-09 | new planning instrument (2024 국토계획법 개정); check leaf coverage |

✅ 2026-12-09 resolved in taxonomy 0.1.1 (releases/taxonomy-0.1.1.json); real_estate/36/26 stayed unchanged (agreed label). appraisal_law/29/32 re-decided → trust registration.
