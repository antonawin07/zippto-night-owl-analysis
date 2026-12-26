 Zippto Night Owl: Answer Table

| Q# | Question | Answer | Query/Logic |
| 1 | Delivered orders after cleaning | 316,981 | `SELECT COUNT(*) FROM final_orders` |
| 2 | Net GMV by city (Ranked) | 1. Bengaluru (₹32.1M)<br>2. Mumbai (₹29.2M)<br>3. Gurugram (₹17.0M)<br>4. Hyderabad (₹16.8M) | Sum of GMV minus Refunds since launch. |
| 3 | Share of night orders (%) | 20.36% | Night orders / Total orders since launch. |
| 4 | AOV Night vs Day | Night: ₹518.55<br>Day: ₹568.58 | Avg(GMV) grouped by hour band (0-3 vs rest). |
| 5 | On-time % Night vs Day | Night: 74.78%<br>Day: 67.39% | Avg(delivered_min <= promised_min). |
| 6 | Contribution Margin/Order | Night: ₹65.72<br>Day: ₹65.82 | Net Rev (22% margin + fee) - Rider - Pack - Fixed Store Cost. |
| 7 | Most negative margin city | Gurugram (₹58.19) | Due to low night volume spreading fixed costs. |
| 8 | Night repeat rate | 48.91% | % of night customers with ≥2 orders. |
| 9 | Refund rate Night vs Day | Night: 2.38%<br>Day: 1.87% | Abs(Refunded GMV) / Total GMV. |
| 10 | Duplicate rows removed | 3,685 | Count of duplicate `order_id`s before dedup. |
| 11 | Raw UTC timestamps | 102,224 | Count of rows where `source_system = 'legacy_pos'`. |
| 12 | Experiment Lift | 9.69% | Free Delivery: 0.88 orders/user vs Control: 0.80. |