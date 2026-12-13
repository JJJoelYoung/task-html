# Judgment review: 3293 IGS (鈊象)

Reviewer: a fresh-context general-purpose subagent. It was given only `data_3293.json`, `research_3293.md`, `analysis_3293.json`, and `references/judgment-review.md`, and it ran all 11 checks. It returned 12 findings:

- 11 were accepted and fixed.
- 1 was accepted in part: finding 4 (peers).
- None was rejected.

It recomputed the scenario EPS, the targets (1,145 / 895 / 595), upside, rating, fair buy price, the R:R values (0.58 and 2.29), the swing zone, implied PBR and the PER medians by year. All of them matched the data.

| # | Check | Item | Finding | Disposition |
|---|---|---|---|---|
| 1 | 1 | `hero_line`, `verdicts.dim3` | They called the 3Q26 operating margin of 61.65% a record, but 2Q25 was 63.07%. | Fixed. The wording now says the margin rose three quarters in a row (58.29%, 59.79%, 61.65%). The portal card is corrected too. |
| 2 | 9, 1 | `earnings_quality.text` | The 3Q26 inventory (1.5億) and COGS (1.47億) figures were wrong; the data gives 2.02億 and 1.62億. The inventory build was not discussed, and the low-Q3 cash flow pattern runs four years, not three. | Fixed. The figures are corrected, and a sentence covers the inventory build: 1.47億 to 2.02億 (+37%) and DSI 97.0 to 108.7 days, while the arcade segment shrank. It names the write-down risk and its small size. The pattern now reads four years, adding 3Q23. |
| 3 | 6 | `risks[2]` | The indicator "YoY < +5% from 2027-07" would fire on the Base path itself (+3.5% to +4.8%). | Fixed. The threshold is now YoY < 0%, below the Base path, so a trigger points toward Bear. |
| 4 | 5 | `peers[1]` 3546, `peers[2]` 6180 | Neither competes with the B2B casino-content licensing business; only 3687 does. | Accepted in part. A search turned up no Taiwan-listed casino-content licensor of IGS's scale, and the contract needs three peers. Both reasons now say the overlap is only the Taiwan app segment (16% to 18% of revenue). The peer basis and the peer-median note say the median has limited value. |
| 5 | 2 | `scenarios.Base.eps` | Base assumes +0.5% a month growth that the flat run-rate does not yet show. | Fixed. The +0.5% is tagged as analyst judgment, resting only on "licensing keeps growing". The basis adds the flat-path case: revenue about 269.3億, EPS about 49.7, target about 874, +11.3%, and the rating is still neutral. |
| 6 | 8 | `risks[0]`, `catalysts[2]`, `scenarios.Bull` basis | The 14% US share was credited to the wrong source, and the research entry gave a Jan-Aug figure from a March article. | Fixed. The research file now splits the series: 10% (FY2025) and 13% (Jan-Feb 2026) under 工商時報 2026-03-06, and 14% (Jan-Aug 2026) under Fugle 2026-09-23. All three bases and the `external_facts` texts cite them that way. |
| 7 | 1 | `valuation_method_basis` | The Jan-Aug licensing share of 74% was in neither file. | Fixed in the research file. The verified workflow finding states 74% for Jan-Aug 2026, which the research file had left out, and it is now recorded there. The basis adds June's 76%. |
| 8 | 1, 8 | `catalysts[0].basis` | The 22.73億 threshold was credited to Fugle; it is arithmetic on the data. | Fixed. It is now cited as 67.47 - 22.28 - 22.46 from `data.revenue.last12` and `data.financials.quarters`. |
| 9 | 1 | `valuation_method_basis` | The 2022 PER anomaly (about 5x) lowers every percentile, not only P10 and P25. | Fixed. The basis now says that recomputing without those 14 weeks raises P25 by about 0.6x and P50 by about 0.4x, to about 18.0x. Base 17.6x stays inside P25 to P75. |
| 10 | 6 | `risks[4]` | The app and arcade decline risk was not tied to Bear. | Fixed. The basis states that the two segments are 24% to 26% of revenue and that Bear's revenue path (+1.1%) covers a faster decline. |
| 11 | 8 | `moat[1]` | The licences and South Africa were cited to 旺得富, and "取得南非執照" overstated it. | Fixed. They are cited to 工商時報 2026-03-06 and reworded as "公司 2026 年 3 月表示已取得". |
| 12 | 1 | `valuation_method_basis` | The four-quarter non-operating total rounds to 6.86億, not 6.85億. | Fixed. |

None of the fixes changes a scenario number, a target, the rating, or the action (觀望, below a fair buy price of 778).
