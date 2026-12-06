# Judgment review: 3570 大塚

Reviewer: fresh-context general-purpose subagent, given only `data_3570.json`, `research_3570.md`, `analysis_3570.json`, and `references/judgment-review.md`. It ran all 11 checks and returned 8 findings. All 8 were accepted and fixed; none was rejected.

| # | Check | Item | Finding | Disposition |
|---|---|---|---|---|
| 1 | 2 | `scenarios.Base.assumptions`, `eps` | The Base slowdown cited a high base for all of 2027 Q1 to Q3, but 1Q26 (NT$682.4m) fell 8.2% YoY and is a low base; only January alone is high. The rating sits about 1.5 points below the 15% BUY line, so the revenue assumption decides it. | Fixed. Rewrote the assumption as a quarter-by-quarter path (4Q26 about 6.75億, 1Q27 7.20億 with January normalized and February to March +27%, 2Q27 7.95億, 3Q27 8.05億), which still sums to 30.0億, so EPS 17.21 and the 中立 rating stand. Added a sensitivity line to `basis`: about 30.4億 of revenue (EPS about 17.44) crosses the BUY line. |
| 2 | 5 | `peers[1]` 6112, `peers[2]` 6214 | Neither resells engineering software; they set the peer median PER at 19.1x against 10.76x for the only direct competitor. | Fixed. No other listed CAD/CAE reseller was found, so both stay as peers labelled 商業模式代理（非直接競爭者）; their `basis` says the median is not a valuation anchor; 8416 is named the only direct comparison. The report shows the same note. |
| 3 | 1, 6 | `catalysts[4].indicator` | NT$10.5 does not equal a 70% payout of CY EPS 16.41 (about 11.5). | Fixed. Threshold now NT$11.0, with the 70% × 16.41 arithmetic stated and the rounding down explained. |
| 4 | 1 | `moat[2].text` | 「股本 12 年未變」 is wrong; the last change was 2012-03-31, about 14 years ago. | Fixed: 「股本自 2012 年起未變」. |
| 5 | 1, 8 | `risks[3].basis` | Called 11-12 to 11-16 consecutive limit-up days; 11-16 closed at 196, below the prior close. | Fixed: 「11-12、11-13 連續漲停，11-16 盤中最高 224 元、收 196 元」. |
| 6 | 1 | `risks[1].basis`, `earnings_quality.text` | 「2026 年毛利率低於 2025 年 26.88% 至 31.73%」 is wrong for 1Q26 (28.92%). | Fixed in both: 9M26 gross margin 27.02% vs FY2025 28.59%; 2Q26 and 3Q26 are below the 2025 quarterly low of 26.88%. |
| 7 | 1, 9 | `earnings_quality.focus` | 「無重大資本支出」 has no support; no capex series was fetched. | Fixed: stated as not in the data file and labelled 分析師判斷. |
| 8 | 11 | `research_3570.md` | Only 4 of the 11 unvoted claims were accounted for. | Fixed. The other 7 are now listed in the set-aside section, each with a reason; none bears on earnings, receivables, impairments, litigation, or dilution beyond what the analysis already uses. |

Checks with no findings: scenario arithmetic and implied PBR (3), probabilities (4), thesis breakers (7), external facts other than item 5 (8), dilution (10).

Scenario numbers, targets, and rating are unchanged by the fixes.
