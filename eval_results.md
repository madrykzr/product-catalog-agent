# Eval results

Mode: **hybrid (all-MiniLM-L6-v2 plus keyword)**. Run on 01 Dec 2026 23:42.

One tuning change: semantic / keyword weight from 0.5 / 0.5 to 0.65 / 0.35. Nothing else differs between these two runs.

A safety rule was added after the first real run (docs/eval_first_run.md): always ask when two or more products match the typed code or name exactly. It applies to both runs below.

Also added after review: the tool lists a choice only if it scores at least half of the best one, and says so plainly when no typed word matches. These change what is shown, not which product comes first.

"Wanted item shown" means the expected product was selected or was in the list of choices shown to the user.

| Run | Top 1 | In top 5 | Wanted item shown | Auto selected | Wrong auto selects |
|---|---|---|---|---|---|
| CatalogService baseline | 10/20 | n/a | n/a | n/a | n/a |
| Before tuning | 17/20 | 18/20 | 18/20 | 9 | 0 |
| After tuning | 17/20 | 18/20 | 18/20 | 8 | 0 |

## Failing queries: Baseline

* `armoured cable 6mm` (wanted P-0022, got P-0013)
* `TORQMAX` (wanted P-0043, got P-0042)
* `wd40` (wanted P-0055, got nothing)
* `elcb` (wanted P-0026, got nothing)
* `hard hat with vents` (wanted P-0049, got P-0016)
* `rust loosener can` (wanted P-0055, got P-0061)
* `disposable hand protection` (wanted P-0050, got P-0029)
* `fluorescent worker jacket` (wanted P-0052, got nothing)
* `spike arrestor for switchboard` (wanted P-0029, got P-0002)
* `dynabolt` (wanted P-0007, got nothing)

## Failing queries: Before tuning

* `TORQMAX` (wanted P-0043, got P-0042)
* `rust loosener can` (wanted P-0055, got P-0005)
* `dynabolt` (wanted P-0007, got nothing)

## Failing queries: After tuning

* `TORQMAX` (wanted P-0043, got P-0042)
* `rust loosener can` (wanted P-0055, got P-0005)
* `dynabolt` (wanted P-0007, got nothing)

## Every query after tuning

| Query | Wanted | Got | Status | Top score | Gap to second |
|---|---|---|---|---|---|
| hex bolt m12 50 | P-0001 | P-0001 | needs_clarification | 0.928 | 0.025 |
| FST-HB-M12X50 | P-0001 | P-0001 | selected | 1.199 | 0.516 |
| 18 watt led panel | P-0032 | P-0032 | selected | 0.902 | 0.208 |
| heavy duty galvanised hex bolt m12 | P-0002 | P-0002 | needs_clarification | 0.760 | 0.023 |
| CBL-PVC-25 | P-0011 | P-0011 | selected | 1.006 | 0.415 |
| mcb 63 amp c curve | P-0024 | P-0024 | selected | 0.923 | 0.157 |
| armoured cable 6mm | P-0022 | P-0022 | selected | 1.311 | 0.501 |
| brass cable gland pg16 | P-0018 | P-0018 | needs_clarification | 0.899 | 0.073 |
| TORQMAX | P-0043 | P-0042 | needs_clarification | 1.189 | 0.338 |
| wd40 | P-0055 | P-0055 | needs_clarification | 0.691 | n/a |
| elcb | P-0026 | P-0026 | needs_clarification | 0.244 | n/a |
| hard hat with vents | P-0049 | P-0049 | needs_clarification | 0.350 | 0.14 |
| rust loosener can | P-0055 | P-0005 | needs_clarification | 0.197 | n/a |
| disposable hand protection | P-0050 | P-0050 | needs_clarification | 0.284 | 0.058 |
| fluorescent worker jacket | P-0052 | P-0052 | needs_clarification | 0.258 | n/a |
| spike arrestor for switchboard | P-0029 | P-0029 | needs_clarification | 0.267 | 0.047 |
| dynabolt | P-0007 | nothing | no_results | 0.000 | n/a |
| tape measure 5m | P-0041 | P-0041 | selected | 0.820 | 0.501 |
| 8 way distribution board | P-0028 | P-0028 | selected | 0.837 | n/a |
| steel toe boots size 7 | P-0053 | P-0053 | selected | 0.810 | n/a |

Longest search_products result: 1129 characters (limit 2000).
