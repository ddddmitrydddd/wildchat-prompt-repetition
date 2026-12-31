# Repeated prompt families and recorded follow-up in WildChat

*Exploratory secondary analysis · 30 December 2026*

## Abstract

How much does repeated wording affect what conversation logs appear to tell us about users? We sampled 28,000 records from WildChat-1M in two stages. In the second sample, 5.9% of long openings in large repeated-prefix families had a recorded follow-up, compared with 36.3% of other long openings. The difference pointed in the same direction in 12 of 14 groups. Excluding large families reversed the association between politeness words and follow-up, from −27.3 to +4.4 percentage points. These results show how strongly a lexical comparison can depend on which conversations enter the analysis.

## Why repeated openings matter

WildChat contains conversations from people who opted to share their interactions in exchange for access to ChatGPT (Zhao et al., 2024). A single workflow can generate many records that begin with the same instruction and differ only in the text supplied afterward. Counting each record equally gives that workflow substantial influence over estimates of language use.

Hicke and Tomlinson (2026, Table 5) identified 500-character openings shared by at least 100 conversations across WildChat-4.8M. Here we examine a different release and ask how local repetition changes estimates of follow-up and its association with specific words. We make no claim that a shared opening identifies the same person or an automated process.

## Sampling and eligibility

The pinned public release contained 837,987 records in 14 Parquet files. We drew one row group per file with probability proportional to group size, then repeated the draw after excluding the discovery group in each file. Each selected group contained 1,000 rows. The two samples share no row positions, although people and prompts may recur.

| Records at each stage | Discovery | Replication |
| --- | ---: | ---: |
| Sampled | 14,000 | 14,000 |
| Structurally valid | 13,741 | 13,766 |
| Eligible opening exchange | 7,503 | 7,485 |
| Eligible with recorded follow-up | 2,286 | 2,177 |
| Also had an English second user turn | 2,065 | 1,983 |

Valid records had alternating, nonempty user and assistant messages in complete pairs and a matching exchange count. Eligibility required an English label on both opening messages and no record-level redaction flag. Follow-up means at least two complete exchanges in the log. The second user message could be in any language unless the analysis compared wording across turns.

## How often did conversations continue?

In one discovery group selected for its high marker frequency, none of 322 openings in large families continued. This post hoc observation motivated the first of three directional checks documented before inspecting replication results. The plan was internal, without public preregistration.

## Defining a repeated opening

We lowercased the first user message and collapsed whitespace. Within each replication group, five or more eligible messages sharing the first 250 normalized characters formed a large family. Other long openings had prefixes occurring one to four times. Short openings remained unclassified. The comparison used all eligible records in each category.

| Opening category | Follow-ups | Records | Rate |
| --- | ---: | ---: | ---: |
| Large family | 141 | 2,390 | 5.9% |
| Other long opening | 753 | 2,074 | 36.3% |
| Short opening | 1,283 | 3,021 | 42.5% |

## Figure 1. Continuation gap by sampled group

Percentage points, large families minus other long openings. Each bar shows one group in file order.

| File index | 00 | 01 | 02 | 03 | 04 | 05 | 06 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Gap (points) | +19.8 | +29.8 | -24.6 | -33.1 | -40.3 | -33.0 | -42.5 |

| File index | 07 | 08 | 09 | 10 | 11 | 12 | 13 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Gap (points) | -44.6 | -35.2 | -42.7 | -34.5 | -27.1 | -33.7 | -27.0 |

The pooled gap was −30.4 points. The median group gap was −33.4 points. The first two groups in file order showed the opposite pattern, with gaps of +19.8 and +29.8 points. All groups met the minimum of 10 records per category. The one-sided exact sign test gave p = .00647 for 12 of 14 groups, or .01941 after Holm correction across the three planned checks.

## How much does the matching rule matter?

At the five-record threshold, gaps were −34.0 points for 100 characters, −30.4 for 250 and −7.6 for 500. Raising the prefix length to 500 reduced the classified sample from 4,464 to 3,586 and changed family membership. Exact matching of the entire normalized message included short prompts and gave a gap of −19.5 points (44/412 versus 2,133/7,073). All 12 combinations of four rules and three thresholds (2, 5 and 10) gave negative pooled gaps.

The sign test assumes independent signs and, under the null, at most a 50% chance of the predicted direction per qualifying group after ties are removed. Shared workflows may violate independence. The test measures directional consistency across groups.

## Why the politeness comparison reverses

We counted openings containing “please,” “thank you” or “thanks,” including words embedded in supplied text. Of the 2,169 marked openings, 1,744 (80.4%) belonged to large families. Only 646 of 5,316 unmarked openings (12.2%) did. This imbalance gave low-continuation families much more weight in the marked group.

| Sample | With marker | Without marker | Gap (points) |
| --- | ---: | ---: | ---: |
| All eligible | 210/2,169 (9.7%) | 1,967/5,316 (37.0%) | −27.3 |
| Large families only | 23/1,744 (1.3%) | 118/646 (18.3%) | −16.9 |
| Outside large families | 187/425 (44.0%) | 1,849/4,670 (39.6%) | +4.4 |

The last row includes short prompts. A post hoc check omitted each group in turn. The full-sample gap ranged from −29.5 to −26.3 points and the gap outside large families from +1.1 to +7.6. The reversal survived all 14 omissions. The negative gap within large families also shows why a single estimate cannot describe both subsets. These comparisons do not establish an effect of polite phrasing.

## Two further planned checks

After excluding large families, openings containing source-related words such as “cite,” “proof” or “reference” had more follow-ups overall (115/245 versus 1,921/4,850). Only 6 of 11 groups with at least 10 records per category showed that direction (one-sided p = .50, Holm-adjusted p = 1.00). The pooled association lacked consistent group-level support.

Among 1,850 remaining English pairs, 44 had a source marker in both user turns. Random pairing within each group predicted 5.65 overlaps, calculated by summing the product of the two marker counts divided by the pair count per group. Only four groups met both thresholds of 20 pairs and 0.5 expected overlaps. All four showed excess overlap. The plan required six usable groups to test, so we used p = 1 as a placeholder only for multiplicity correction.

## Interpretation and limits

Analysts can report results with and without repeated openings to show how common workflows shape estimates. Exclusion changes the task mix and can remove legitimate repeated work. The pooled rates describe sampled records. They give frequent workflows greater weight and cannot establish a typical user’s behavior. Task, response quality and logging practices may influence continuation. No human coding validated the markers as measures of intent, and an absent follow-up gives no direct evidence of satisfaction.

## References and data

Zhao, W., Ren, X., Hessel, J., Cardie, C., Choi, Y., & Deng, Y. (2024). WildChat: 1M ChatGPT interaction logs in the wild. ICLR. [https://arxiv.org/abs/2405.01470](https://arxiv.org/abs/2405.01470)

Hicke, R. M. M., & Tomlinson, K. (2026). Adopt ≠ Adapt: Longitudinal analyses of LLM conversations in the wild. arXiv preprint, version 1. [https://arxiv.org/abs/2605.29018v1](https://arxiv.org/abs/2605.29018v1)

AI2. [allenai/WildChat-1M](https://huggingface.co/datasets/allenai/WildChat-1M), Hugging Face. Revision f12f35c1a0a6084770f68fa40a6167d36b1984e1. Sampling seeds 2026122903 and 2026122905. The supplement contains code and aggregate counts.
