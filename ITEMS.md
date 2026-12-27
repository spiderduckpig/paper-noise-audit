# Which sample sizes fit the item summaries?

> **This is a truth-seeking experiment in reviewing scientific literature. We make no allegation of fraud or misconduct.** All data in this example are synthetic.

Imagine 200 people enroll and 183 answer a questionnaire. The report shows 200 in the heading over a table calculated from the completed forms. Would the numbers themselves suggest a count to check?

| Item | Mean | SD | Skewness | Excess kurtosis |
|---|---:|---:|---:|---:|
| A | 2.98 | 1.124 | −0.144 | −0.708 |
| B | 3.63 | 0.860 | −0.562 | 0.402 |
| C | 2.62 | 1.328 | 0.450 | −0.976 |
| D | 3.24 | 1.103 | −0.042 | −0.209 |

The answer here is **183**. In a search from 4 through 500, that is the only count compatible with all four rows under the assumptions below. At 200 none fits. This is a reason to read the description of missing data and to check the analysis count used in each table.

## Reproduce it

```sh
uv run --locked item_moments.py item_example.csv --n 200 --search 4 500
uv run --locked python -m unittest test_item_moments
```

Use the same columns as [item_example.csv](item_example.csv). Preserve trailing zeros, since 0.860 conveys a narrower interval than 0.86. The [controls](test_item_moments.py) give the synthetic frequencies, recompute the statistics with SciPy, enumerate small samples directly, and test alternate reporting conventions. The [checker](item_moments.py) uses the Python standard library.

### Assumptions worth checking first

- Each row describes one unweighted item on consecutive integer levels. The default is 1 through 5. Use `--levels 0 6` for scores from 0 through 6. Two to seven levels are supported. Add `--observed-ends` only if the table states both endpoints were observed for every item.
- The search asks whether all items **could** have the same count. Missing responses, separate samples and subgroup results can produce different valid counts. Analyze those separately.
- The default SD uses divisor *n* − 1. The default shape statistics are adjusted Fisher–Pearson skewness and bias-adjusted excess kurtosis. Check `--population-sd`, `--shape moment`, `--shape rescaled` or `--raw-kurtosis` against the actual software. The rescaled option divides central moments by powers of the sample SD, and the raw option adds three to excess kurtosis.
- Each printed number receives half a unit of its last place on either side, including ties. Try `--units 1` for an extra allowance. Inspect the PDF first for misread labels, formatting, signs and truncated decimals.

## From moments to counts

Let *T, U, V, W* be the sums of the first through fourth powers of the scores. These are integers. For any integer *x*, the product of *j* consecutive integers ending in *x* is divisible by *j* factorial. Summing over observations gives three useful restrictions.

```text
U ≡ T                mod 2
V ≡ T                mod 6
W ≡ 6V − 11U + 6T    mod 24
```

At each candidate *n*, convert the mean interval to a set of possible *T*. For each *T*, the SD gives an interval for *U*. With both fixed, skewness constrains *V*. The fourth moment then constrains *W*. Congruences remove many possibilities. All comparisons use integers and rational numbers, including the bounds that contain a square root.

With *D = nU − T²*, the unadjusted third and fourth standardized central moments are

```text
g = (n²V − 3nTU + 2T³) / D^(3/2)
K = (n³W − 4n²TV + 6nT²U − 3T⁴) / D²
```

The default convention reports *g* multiplied by √(*n*(*n* − 1))/(*n* − 2), and (*n* − 1)[(*n* + 1) *K* − 3(*n* − 1)] / [(*n* − 2)(*n* − 3)]. Constant items need separate treatment because their standardized moments are undefined.

### The final check

Center five integer levels at −2, −1, 0, 1, 2 and compute the same four sums in those coordinates. Then (*W* − *U*) / 12 is the number at ±2 and (*V* − *T*) / 6 is the difference between counts at +2 and −2. Subtract their contributions from *U* and *T* to get the total and difference at ±1. The central count follows by subtraction from *n*. Every frequency must be an integer at least zero. For fewer levels the unused counts must vanish. For extra levels the program tries each feasible count there before solving the five-level problem.

Even a unique count in a search window does not identify who answered, how responses pair across items or what happened during data collection. Several counts can fit rounded data. With six or more levels even exact moments can fit different frequency distributions. Weighted survey estimates, continuous measurements, scale averages, item imputation, transformed values and mixtures of software conventions can defeat this check.

## Related work

The [review of statistical checks](https://pmc.ncbi.nlm.nih.gov/articles/PMC12121900/) and [SPRITE implementation](https://lukaswallrich.github.io/rsprite2/index.html) describe related work on discrete summaries and reconstruction, including GRIM and GRIMMER. [Bounds on skewness and higher moments](https://doi.org/10.1371/journal.pone.0297862) are useful when only the scale limits are known. Here we intersect possible sample sizes across multiple items and use all four rounded moments. We make no claim of priority for these mathematical ideas.
