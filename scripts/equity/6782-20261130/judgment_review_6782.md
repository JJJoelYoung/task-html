# Judgment Review — 6782 視陽 (Visco Vision Inc.)

Independent fresh-context review (`research` subagent, following `judgment-review.md` Checks 1–11) returned **9 findings** (no challenges to core scenario EPS, valuation multiples, or scenario probabilities). All 9 findings were verified and resolved before report generation:

1. **Check 1 — Yearly PER median rounding (`valuation_method_basis`, `scenarios.Base.basis`, `scenarios.Bear.basis`)**
   - **Finding**: Even-sized weekly PER subsets used upper-middle (`sorted[n//2]`) instead of true median (`(sorted[n//2 - 1] + sorted[n//2]) / 2`): 2023 `n=48` is `28.67x` (was `28.82x`), 2025 `n=48` is `17.13x` (`17.125x`, was `17.18x`), 2026 `n=44` is `14.06x` (was `14.15x`).
   - **Disposition**: **Fixed.** Updated all three fields in `analysis_6782.json` to `28.67x`, `17.13x`, and `14.06x`.

2. **Check 8 & Check 1 — Cash dividend citation & date (`external_facts[8]`, `catalysts[3].basis`)**
   - **Finding**: `2026-07-07` for the NT$8.4 cash dividend was in raw MOPS claims (`Drugnews`) but omitted from `research_6782.md`, and `catalysts[3].basis` cited only `Drugnews`.
   - **Disposition**: **Fixed.** Documented the `2026-07-07` NT$8.4 cash dividend entry in `research_6782.md` (`https://drugnews.com.tw/filings/6782.html`) and updated `catalysts[3].basis` to cite both `視陽光學官網重訊 2026-11-10` and `Drugnews 2026-07-07`.

3. **Check 8 — Malaysia sole manufacturing base & USTR 301 tariff (`risks[3]`)**
   - **Finding**: `research_6782.md` omitted the `唯一生產基地` quote from `經濟日報 2026-11-04` (`9857791`) and did not tie USTR 301 specifically to Malaysia.
   - **Disposition**: **Fixed.** Verified `視陽唯一生產基地位於馬來西亞` verbatim in fetched source `9857791` and fetched `經濟日報／中央社 2026-11-27` (`https://money.udn.com/money/story/5599/9906212`) confirming USTR 301 proposed up to 18% tariff on Malaysia (final decision 1Q27). Added both to `research_6782.md`, `external_facts[9]`, and `risks[3]`.

4. **Check 8 — Regional revenue ranking source & dilution date split (`external_facts[2]`, `dilution.basis`)**
   - **Finding**: `累計前三季日本營收占比與年增速居冠，3Q26 美國年增速居冠` came from `經濟日報 2026-11-20` (`9891018`), not `2026-11-04` (`9857791`); `dilution.basis` conflated `Drugnews` dates `2026-07-28` and `2026-11-04`.
   - **Disposition**: **Fixed.** Moved the regional revenue ranking into `external_facts[1]` (`9891018`, `2026-11-20`) and split `Drugnews` citations in `dilution.basis` by exact filing date (`2026-07-28` vs `2026-11-04`).

5. **Check 8 — Conflicting 2026 CapEx estimate (`external_facts[5]`, `earnings_quality.text`, `risks[1].basis`)**
   - **Finding**: `research_6782.md` recorded both `15 至 18 億元` and a higher estimate `另有媒體估 2026 年資本支出為 20 億至 28 億元`, while `analysis_6782.json` mentioned only `15 至 18 億元`.
   - **Disposition**: **Fixed.** Disclosed the `20 至 28 億元` estimate across `external_facts[5]`, `risks[1].basis`, and `earnings_quality.text`, explaining why `15 至 18 億元` serves as the baseline while noting short-term free-cash-flow sensitivity under the higher CapEx figure.

6. **Check 1 — Positive OCF streak count (`earnings_quality.text`)**
   - **Finding**: `data.financials.ocf_quarterly` has 12 consecutive positive quarters (`4Q23` through `3Q26`), not 11.
   - **Disposition**: **Fixed.** Updated `連 11 季為正` to `連 12 季為正` (`4Q23 至 3Q26`).

7. **Check 8 — Peer verification (`4771`, `1565`, `6747`) and `moat[1]` wording**
   - **Finding**: `4771` (`望隼`), `1565` (`精華` Europe/Japan status), and `6747` (`亨泰光`) lacked cited sources in `research_6782.md`; `moat[1].text` used `良率成熟` without analyst-judgment attribution and slightly shifted `原規劃第 2 季 5,500 萬片` / `規劃投入近 5 億元`.
   - **Disposition**: **Fixed.** Verified `4771` (`https://news.cnyes.com/news/id/6543990`, `2026-07-23`) and `1565` (`https://today.line.me/tw/v3/article/yz2QXpo`, `2025-11-21`) by reading both full articles and added them to `research_6782.md` and `external_facts[10..11]`; removed unresearched `亨泰光 6747` from `peers[2].reason` (keeping only verified `明基材 8215` exclusion); removed `良率成熟` and aligned `moat[1]` wording and `分析師判斷` attribution.

8. **Check 6 — Statutory filing deadline for 2Q27 (`catalysts[2].timing`)**
   - **Finding**: `2027-05-15` is only the Q1 deadline; Q2 is due `2027-08-14`.
   - **Disposition**: **Fixed.** Updated `catalysts[2].timing` to `2027 年第 1 至 2 季財報（1Q27 於 2027-05-15 前、2Q27 於 2027-08-14 前）`.

9. **Check 1 — Exact MoM threshold phrasing (`thesis_breakers[0].threshold`)**
   - **Finding**: `< 4.70 億元` vs `5.28 億元` (`527,846` thousand) is `-10.96%` (`約 11%`), not strictly `逾 11%`.
   - **Disposition**: **Fixed.** Updated `月減逾 11%` to `月減約 11%`.

findings: 9 (all 9 resolved; ready for report generation)
