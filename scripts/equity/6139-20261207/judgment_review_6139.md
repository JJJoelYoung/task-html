# Judgment review: 6139 亞翔

Reviewer: fresh-context subagent (general-purpose), given only `data_6139.json`, `research_6139.md`, `analysis_6139.json`, and `references/judgment-review.md`. It ran all 11 checks and recomputed every scenario EPS, target, upside, implied PBR, and the hold R:R; those matched. 10 findings, dispositions below.

| # | Check | Item | Finding | Disposition |
|---|---|---|---|---|
| 1 | 11, 8, 6 | `risks[3]`, parent ratio | Basis cited research for "業外來源未揭露", which research does not say; the 2026-11-19 榮工工程 share-disposal notice was silently dropped | Fixed: `risks[3].basis` now states that the non-operating mix was not found and adds the 榮工工程 notice as 單一來源, unverified, with its effect on the parent ratio and non-operating income; Bull basis notes the 76.97% ratio may change; research file lists the notice under unverified items |
| 2 | 8, 1 | `scenarios.Bull.assumptions` | 世界先進 and 聯電 projects not in research | Fixed: assumption rewritten around the Micron Singapore fab and existing backlog; Bull basis cites the Micron award and the chairman's NT$6,000 億 remark |
| 3 | 8 | `scenarios.Bull.basis` | 群益 2027 forecast cited without the research caveat that its 2026 forecast looks too high | Fixed: caveat added (needs about NT$480 億 in Nov to Dec), broker figure kept only as an upper-bound reference |
| 4 | 8 | items citing 經濟日報 2026-11-09 | Company clarified the same story; not mentioned | Fixed: `external_facts` and research note the clarification and that the five-times-par EPS line it likely targets is not used; the reported 1-3Q26 figures match FinMind |
| 5 | 6 | `risks[3]` vs Bear | Parent ratio < 75% already occurred in 4Q25 (74.2%) and 1Q26 (74.6%) while Bear kept 76.97% | Fixed: Bear uses 75.0%, EPS 48.03 to 46.80, target 432.5 to 421, hold R:R 2.28 to 2.09; indicator restated to < 72% or negative non-operating income |
| 6 | 6 | `catalysts[2]`, `risks[2]` timing | No date window | Fixed: next investor conference estimated by 2027-03-31 (after FY2026 results; last held 2026-07-24); risk also tied to customers' quarterly capex guidance |
| 7 | 6 | `catalysts[3]` timing | Window included the December release, which is not in the Jan to Mar sum | Fixed: 2027-02-10 to 2027-04-10 |
| 8 | 8 | `peers[*].reason` | Descriptive facts not in research | Partly rejected: 帆宣 Arizona/Japan/Germany is in 經濟日報 2026-11-09 and 漢唐/帆宣 positioning is in 口袋學堂 2026-04-17; both are now written into research and cited. 聖暉 上櫃 now cites FinMind TaiwanStockInfo (tpex). Reasons labelled 分析師判斷 |
| 9 | 8, 1 | `moat[2].basis`, `moat[1].title` | Backlog mix attributed to 法說會 instead of the article; "四年以上" overstates at Base pace | Fixed: source corrected; title now 約 3 至 4 年, text gives both 4.2x TTM and about 3.1 years at Base revenue |
| 10 | 9 | `earnings_quality.focus` | Capex not addressed; deviation from the 其他電子業 default not named | Fixed: focus names the switch from the default and why; text adds that capex is not computed and is not a main driver for an asset-light contractor |

Effect on the report: rating unchanged (買進, Base upside +51.3%); action unchanged (左側觀察); weighted target 838 to 835; Bear target 421; hold R:R 2.09.
