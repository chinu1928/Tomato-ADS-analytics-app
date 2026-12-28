# Metric Definitions and Analytical Decisions

These are the final choices used by the models, the 15 answers, the dashboards and the AI analyst (`semantic/metrics.yml`).

| Topic | Decision | Why |
| :--- | :--- | :--- |
| GMV (revenue) | Sum of `items_value_inr` for delivered orders, before discounts, without delivery fees | It is the restaurant's food sales; cancelled and failed orders earned nothing |
| Orders | Delivered only; all attempts are used only for cancellation and failure shares | One meaning of "order" everywhere |
| Duplicates and city names | One row per `order_id`; old city names mapped to current ones | Repeats inflate GMV and old names split a city in two |
| Ad spend | Click cost for clicks on or after campaign start; 368 earlier clicks (INR 3,561) excluded and flagged for refund | A campaign that has not started should not bill |
| CTR | Clicks / viewable impressions (served CTR shown beside it) | An ad that was never seen cannot be clicked |
| Attributed order | Delivered order by the same customer at the same restaurant within 24 hours after a click; last click wins | Food is bought quickly; 24 hours gives about the 3x that sales quotes |
| Sensitivity | ROAS is 0.13x at 1 hour, 3.11x at 24 hours, 3.76x at 7 days | The window changes the answer, so it is shown openly |
| ROAS | Attributed GMV / ad spend | How sales measures it; not proof of extra sales |
| Incremental ROAS | GMV caused by Boost / ad spend, from difference-in-differences (early vs late cities, weeks 1-16) | Removes changes that happened in both groups |
| Incremental orders | Same method on delivered order counts | Required alongside incremental ROAS |
| Active campaign | Date within start and end, with impressions above 0 | A scheduled campaign that served nothing was not running |
| Week | Monday to Sunday; week 1 starts 6 April 2026; week 21 is 24-30 August | The data is exactly 26 full weeks |
| Top 10% advertisers | Restaurants with ad spend above 0, ranked by spend | Restaurants that never advertised are not advertisers |

## Known limits
Only nine cities, restaurants chose for themselves whether to buy Boost, and the 24-hour window is a judgement.
