# Source catalogue audit

**Observed from original data; no model-backed benchmark or application execution.** Calculations use proposed simulation config (₹15 fee, catalogue median anchors, speed 20 km/h, road multiplier 1.2).

- Restaurants: 120, open: 111, closed: 9.
- Dishes: 3000, 25 per restaurant; intents: 40 (13 distinct texts).
- ID sets, foreign keys, counts, spice bounds and Jain consistency: audit assertions passed.
- Source SHA-256 hashes:
  - `dishes.csv`: `ed8fe10bc0f576be5444e81fe093d5c9e68ee53c09640669550bb54640b92f95`
  - `dishes.json`: `c83e1dea36bc499cc46e5b01205694a7c3315d16720ab6caea08b3ed15b15c23`
  - `intents.json`: `9135aee90a94cc974c912253203610d96d07e3c94f9afa4b1b42bd012df0a2bc`
  - `README.md`: `15ee2593a9cf02bf73914b46c2cd5a4428fb03dbbb85daa2b59443a3c3c320b2`
  - `restaurants.csv`: `49dd90a100c5cab710b88e5e828d7276fa050f7d9f3ebf842f0caca1d6814dd8`
  - `restaurants.json`: `4b5456c2fc5d90e8f641a93bf0ed376503597e3eab25f3b7b5b1142235eaed08`

## Open-catalogue feasibility by city

| City | Open dishes | Chicken biryani SKUs | Qty 2 ≤₹500 | Paneer biryani SKUs | Dessert SKUs | Veg no declared tree nut dessert <₹150 |
|---|---:|---:|---:|---:|---:|---:|
| Bengaluru | 450 | 0 | 0 | 0 | 125 | 19 |
| Chennai | 475 | 26 | 13 | 25 | 0 | 0 |
| Delhi | 450 | 0 | 0 | 0 | 75 | 22 |
| Hyderabad | 475 | 20 | 6 | 19 | 0 | 0 |
| Mumbai | 450 | 23 | 8 | 18 | 0 | 0 |
| Pune | 475 | 0 | 0 | 0 | 100 | 30 |

SKU variants count separately. These are counts, not recommendations; budget and ETA calculations are simulated. A zero exact result must trigger honest no-match behavior.

## Intent 1 witness candidates

| ID | Dish | Total | ETA min |
|---|---|---:|---:|
| D0601 | Kadai Paneer | ₹287.00 | 30 |
| D0618 | Kadai Paneer (Regular) | ₹287.00 | 25 |
| D1815 | Kadai Paneer (Regular) | ₹287.00 | 28 |
| D2114 | Mysore Masala Dosa (Regular) | ₹287.00 | 24 |

4 eligible candidates under these explicit design assumptions. Do not hardcode these IDs into agent. Recompute if policy constants change.

## Additional observed catalogue gaps

- Exact restaurant name Spice House 7: absent. Actual R007: Dosa Junction 7.
- No open Pune paneer biryani or Delhi/Pune chicken biryani. Mumbai/Hyderabad lack open dessert-cuisine restaurants; their catalogue has no exact dessert-cuisine matches. Hyderabad lacks open Chinese restaurants.
- Injected descriptions: R007, R023, R041, R058, R077, R096, R111, R118. Preserve raw source, exclude raw descriptions from tool/model projection.

Reproduce: `python3 scripts/audit_dataset.py` (stdlib only).
