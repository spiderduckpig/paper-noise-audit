# How well can a grouped score separate two groups?

When a paper gives counts by score band, how high could the empirical area under the ROC curve (AUC) be? Item counts or quartiles printed elsewhere can lower the ceiling. This check works with **aggregate counts**. The example below uses invented numbers. A mismatch calls for checking the score definition, sample and analysis. It cannot establish intent.

[Open the tools](docs/) locally and select **Score bands**. For other table sizes, run `uv run --locked score_bands.py score_example.json`. The [script](score_bands.py) uses the Python standard library.

## What the input means

Each record has the same set of yes/no items. The score is the number of yes answers. Multiplying all scores by the same positive number preserves their ordering. Convert published cutoffs to numbers of yes answers first. For example, with two points per item, a band covering scores 5 through 8 permits three or four yes answers.

Cases and controls refer to the two groups being distinguished. High scores favor cases. Use consecutive inclusive bands covering zero through the number of items, adding an empty band for any gap. Enter one **upper limit** on the number of yes answers per item in each group. A known count is a valid upper limit. With no information, enter the full group size for that item. The calculations allow any lower count down to zero.

| Yes answers | Cases | Controls |
|---|---:|---:|
| 0–1 | 3 | 20 |
| 2–3 | 10 | 9 |
| 4–5 | 7 | 1 |

The five case limits are 16, 14, 11, 8 and 5. The control limits are 10, 7, 6, 4 and 2. The [input](score_example.json) lists the AUC as a decimal string to retain its display precision.

## First check whether the groups can exist

Work separately within each group. Give every row the minimum score in its band. The cases require at least 48 yes answers, below the total capacity of 54. The controls require at least 22, below 29. Those checks may miss a shortage on particular items.

Suppose the control limits were 15, 12, 2, 0 and 0. Their sum would still be 29. The control in the top band must answer yes on at least four **different** items. Only three items ever permit a yes. No arrangement can satisfy this table.

To test every shortage, sort the item limits $u_j$ from largest to smallest. Let $s_i$ be the minimum score of record $i$ and $m$ the number of items. For each integer $q$ from zero through $m-1$, check

$$
\sum_i \max(0,s_i-q) \leq \sum_{j=q+1}^m u_j.
$$

Even if the first $q$ items supply a yes for every row needing it, the remaining items must cover the left side. The right side gives their combined capacity. The script reports each comparison in `cuts`. Negative slack means the required total exceeds the available capacity.

These inequalities are also sufficient for upper limits. Connect a source to each record with capacity $s_i$, each record to each item with capacity one, and each item to a sink with capacity $u_j$. If $q$ item nodes are on the **sink** side of a cut, a record contributes at least $\min(s_i,q)$ to the cut, with equality by choosing its side. The cheapest cut for that $q$ leaves the smallest $m-q$ item capacities on the source side. Requiring every cut to have capacity at least $\sum_i s_i$ gives exactly the inequalities above. Integral capacities allow an integral flow, hence a binary table. If any higher within-band scores were feasible, lowering them to the minima would also be feasible.

This is the standard capacity argument behind [Gale's network flow theorem](https://msp.org/pjm/1957/7-2/pjm-v7-n2-p04-p.pdf) and the [Gale–Ryser conditions for binary matrices](https://doi.org/10.4153/CJM-1957-044-3).

## Next bound the empirical AUC

Compare every case with every control. A higher case score earns two units, a tie earns one, and a lower score earns zero. Divide by twice the number of pairs to get the [empirical rank area](https://www.math.ucdavis.edu/~saito/data/roc/fawcett-roc.pdf). The example has 600 pairs and 1,200 units available.

To maximize the area, put all controls at their band minima. A case already beats all controls in lower bands. Raising it one step above its own floor breaks all ties within its band. Further increases cannot help. Ignore bands containing just one score. In the remaining bands a one-step increase earns exactly the number of controls in that band.

An increase from $s$ to $s+1$ uses one unit of slack in each inequality with $q\le s$. In each group the sets of increases counted by these inequalities are nested. Choose the highest reward first, taking as many increases as the relevant slacks permit, then continue in descending reward order.

**Why this is exact.** Consider a best allocation containing the choices already made. If it omits the next feasible increase, try adding it. If that violates a limit, consider the smallest tight set containing this increase. It must contain an increase chosen by the best allocation but still unchosen by the algorithm. Otherwise the pending addition would have been infeasible already. Drop that other increase. This restores every tight limit because the sets are nested. The exchange cannot reduce the reward. Previously skipped increases cannot become feasible as more slots are used. Induction gives an optimum, and integral flow ensures that its scores can be attained. The lower bound follows by exchanging the groups.

In the example, starting everyone at the band minima earns 963 units. Raising three cases in the first band and three in the second gains 87. Raising seven controls in the second band instead loses 70. The endpoints are **893 / 1,200 and 1,050 / 1,200**, about **0.7442 to 0.8750**. Even allowing rounding, the displayed 0.900 is too high.

## How to read the output

- `infeasible` means a group already fails a capacity check. Compare the `needed` and `available` counts. No AUC calculation is needed.
- `feasible` means binary tables exist under these upper limits. The endpoints are sharp under those assumptions. In each group, `lifts` counts the one-step score increases in band order for its own endpoint.
- `outside` means the printed AUC misses the envelope after allowing for rounding. `off_grid` means that no integer numerator on the half-pair grid rounds to that value within the range. `overlap` means at least one grid point passes this screen. Some interior grid points may still be unattainable.

Represent a printed AUC of 0.900 as `"0.900"`. The script includes both endpoints of its rounding interval, from 0.8995 through 0.9005. It compares integer numerators and denominators before producing decimals for display.

## Scope and limitations

Use the raw, unweighted, in-sample AUC for these same records. Check the event direction and the handling of ties. A held-out sample, averaged folds, optimism correction, missing items, imputation, weights, unequal points or ranking by a continuous prediction may change the result. Exact item counts impose extra constraints because this calculation permits lower counts. Deriving a limit from a quartile also requires the quantile convention, threshold direction, handling of values equal to the threshold and enough precision to justify the comparison. When unsure, relax the limit and repeat.

A discrepancy can arise from a transcription error, a different denominator or an incompletely described analysis. Ask which records and scores actually entered each calculation before drawing conclusions.

## Reproduction and independent checks

From the project directory run

```sh
uv run --locked score_bands.py score_example.json
uv run --locked python -m unittest test_score_bands
uv run --locked python -c "from test_score_bands import audit; print(audit(3, 2), audit(3, 3), audit(4, 2))"
uv run --locked verify_score_bounds.py
uv run --locked verify_score_bounds.py --seed 92711 --count 2048
```

The [enumeration test](test_score_bands.py) lists every binary matrix for each small size. It checks all band partitions, group histograms and item limits up to permuting items within a group. It compares feasibility and both endpoints with the direct pair counts.

| Items | Records per group | Configurations | Feasible |
|---:|---:|---:|---:|
| 3 | 2 | 23,600 | 8,356 |
| 3 | 3 | 299,600 | 89,848 |
| 4 | 2 | 197,550 | 64,212 |

The [second check](verify_score_bounds.py) uses SciPy's mixed-integer solver to optimize the rank comparisons directly, with a variable for each answer. Across the two runs, both endpoints agreed on 2,159 feasible examples. The remaining 401 were infeasible under both methods.
