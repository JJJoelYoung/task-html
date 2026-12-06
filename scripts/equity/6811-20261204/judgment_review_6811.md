# Judgment review: 6811 宏碁資訊

Reviewer: fresh-context general-purpose subagent, given only `data_6811.json`, `research_6811.md`, `analysis_6811.json`, and `references/judgment-review.md`. It ran all 11 checks and returned 8 findings. All 8 were accepted and fixed; none was rejected.

| # | Check | Item | Finding | Disposition |
|---|---|---|---|---|
| 1 | 11 | `risks` (cash flow) | The 2026-08-04 lending notice (資金貸與) was listed as not checked and never addressed. | Fixed. Searched and fetched: nStock confirms the notice but shows only its title; a search summary names subsidiary 宏碁智雲 as borrower, unverified. Added to the cash-flow risk as 未查核 and to `external_facts`; research file updated. Bear unchanged: amount unknown, and a loan to a consolidated subsidiary is eliminated. |
| 2 | 1, 8 | Base and Bull assumptions, `earnings_quality.text`, `catalysts[0].basis` | "Q4 is the acceptance peak" rests on one source and FinMind contradicts it: 4Q25 revenue ranked third of four, and Q4 EPS and operating margin were the year's lows in 2024 and 2025. | Fixed. Reframed as a December spike (2025-12 +113.4% MoM), kept the 單一來源 label, and noted that quarterly data does not support a Q4 peak. Base 4Q26 revenue of NT$3.4bn unchanged, since it sits below 3Q26. |
| 3 | 6, 2 | `catalysts[1].indicator` | A 7.0% Q4 operating margin threshold ignores Q4 seasonality (6.26%, 6.35%). | Fixed. Threshold now gross margin >= 11.0% and operating margin >= 6.35% (matching 4Q25); the basis cites the seasonality. |
| 4 | 1 | `earnings_quality.text`, `risks[3].basis` | The receivables cause of the -NT$1.19bn 3Q26 operating cash flow is not supported by the data; "amount enlarged" ignores 3Q24 at -NT$1.17bn. | Fixed. Cause labelled 分析師判斷 (no receivables line in the data); comparison restated against 3Q24 and the negative 3Q24 TTM. |
| 5 | 8 | `moat[0]` | Group branding was presented as the company's explanation; the customer-mix claim lacked its 自由時報 source. | Fixed. Company attribution now matches winvest; branding labelled 分析師判斷; 自由時報 2026-05-05 URL added. |
| 6 | 8 | `earnings_quality.text` | Mix shift was presented as the most likely cause of the margin drop, though research refutes a mix-shift claim 0-3. | Fixed. Listed as one of several unconfirmed possibilities and labelled 分析師判斷. |
| 7 | 7 | `thesis_breakers[2]` | The 3.50 EPS threshold contradicted its own note and would have tripped on 4Q25. | Fixed. Now 4Q26 EPS < NT$3.11 (the 4Q25 seasonal low), i.e. a YoY decline in the weak quarter. |
| 8 | 8, 11 | `risks[0].basis`, `external_facts` (優分析) | "Below expectations" is single-source but was unlabelled. | Fixed. 單一來源 added in both places. |

Checks with no findings: 1 (recomputed EPS, growth, multiples, implied PBR), 2 (Base is 31.1% below `ntm_eps`), 3 (multiples within bands; Bull implied PBR 8.26x below 1.5 x P90), 4 (25/50/25), 5 (peers), 6 (other catalysts and risks), 7 (monthly-revenue breaker), 9 (DSI and cash conversion), 10 (no dilution).

Scenario numbers, targets, and rating are unchanged by the fixes.
