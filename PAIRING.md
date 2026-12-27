# Could the same rows produce two tables?

> **A truth-seeking experiment in reviewing scientific literature.** All numbers on this page are invented. A failed check establishes a conflict among stated assumptions. It does not identify the cause or establish fraud, misconduct or intent.

Two copies of a dataset have the same rows in the same groups. Their scores differ. One table may have used the earlier copy and a second table the later one. What if the analyst reconciled the two files one row at a time? [The checker](paired_scores.py) asks whether **any one choice of version per row** can account for all the printed summaries at their stated precision.

## Try a four-row example

| Row | Region | Shift | Score A | Score B |
| ---: | --- | --- | ---: | ---: |
| 0 | North | Morning | 8 | 6 |
| 1 | North | Afternoon | 5 | 7 |
| 2 | South | Morning | 6 | 5 |
| 3 | South | Afternoon | 4 | 5 |

Both files have mean 5.75. Both have a North mean of 6.50 and a South mean of 5.00. A table also gives the Morning mean as 7.00 and the Afternoon mean as 4.50. Another table gives the overall sample standard deviation as 0.957.

1. The morning scores must total 14. Only 8 and 6 work. The afternoon scores must total 9. Only 5 and 4 work. The subgroup means force A on all four rows.
2. With a total of 23, the printed SD requires a sum of squared scores of 135. The four admissible mixtures with that total give squared sums of 141, 139, 137 and 135. Only B on every row gives 135.
3. Each table can therefore be reproduced on its own. None of the 16 ways to pick one version per row works for both.

Run the example and the tests from the repository root.

```sh
uv run --locked paired_scores.py
uv run --locked python -m unittest test_paired_scores
```

To try your own aligned scores locally, pass each displayed number as a string. Trailing zeros specify precision.

```python
from paired_scores import Summary, check_choices

rows = ((0, 8, 6), (1, 5, 7), (2, 6, 5), (3, 4, 5))
morning = Summary("Morning", rows[::2], "7.00")
overall = Summary("Overall", rows, "5.75", "0.957")
result = check_choices([morning, overall], exact_limit=4)
assert result.status == "impossible"
```

Each triple gives a row number, its A score and its B score. Different outcomes can use different scores. Use consistent row numbers whenever a row appears in several summaries. The command-line example prints aggregate counts. Keep row-level information local.

## What the calculation proves

For a fixed group of size $n$, write $S$ for the score sum and $Q$ for the sum of squared scores. The unweighted sample variance satisfies

$$n(n-1)s^2=nQ-S^2.$$

A displayed mean $m$ at $d$ decimal places permits totals in the interval $n(m\pm 0.5\times10^{-d})$. The same rounding rule, restricted to nonnegative SDs and then squared and multiplied by $n(n-1)$, bounds the right side of the identity. All limits use rational arithmetic. Both endpoints are included to allow either direction at a tie.

The tool adds the smallest and largest allowed contribution from each row to bound $S$ and $Q$ separately. It intersects the total with the printed mean's interval before bounding $S^2$. If an interval spans zero, its smallest possible square is zero. Separate bounds can admit too many possibilities. They cannot exclude a correct mixture.

For each row still open, the checker temporarily fixes that row to A, then to B. It discards a choice only if some group's bounds become impossible. All groups share the removals on the next pass. When nothing else changes it can enumerate the remaining alternatives, up to the requested limit of 16 open rows. Rows whose scores never differ are immaterial.

| Result | Interpretation |
| --- | --- |
| `impossible` | Every mixture violates at least one input constraint. |
| `feasible` | At least one complete mixture meets all intervals, allowing ties at either boundary. |
| `unresolved` | More alternatives remain than the enumeration limit allows. Surviving choices may still conflict. |

The [tests](test_paired_scores.py) compare the checker to independent enumeration on 320 small randomized problems and exercise ties, negative scores, repeated row positions and overlapping outcomes.

## When to set the result aside

First verify that the versions refer to the same records, that scoring and group membership are fixed, and that every reported number is meant to describe the same analytic file. Check for weights, imputation, revised exclusions, changing denominators, adjusted means, different SD conventions, truncation or rounding in intermediate steps. The checker assumes integer scores, nearest rounding at the end, and one version per entire row. Cell-by-cell changes, a third file or a legitimate version change between analyses can defeat those assumptions.

This builds on established checks of [rounded means and standard deviations](https://inspect-sr.com/chapters/check_4_8.html). The extra constraint here is that a choice for a row carries across every table containing it. A feasible mixture need never have been used. An impossible mixture gives a specific question to resolve with a version history.
