# Can a category be that large?

> **A truth-seeking experiment for scientific review.** A failed check identifies assumptions and numbers that cannot all hold together. It makes no judgment about intent. The example here is synthetic.

Suppose a report describes a regression with one score and two categorical predictors. The categories have two and three levels. A released file includes the score and standardized fitted predictions, but omits the categorical predictors. Can the reported counts still be checked?

Within any **one level of the three-level predictor**, there are just two possible levels of the other predictor. Subtract the contribution of the score from each prediction. At most two distinct offsets can remain for members of the selected category. Different people in the same category can have completely different scores.

When slopes and predictions are rounded, each observation supplies a short interval for its offset. We can upper-bound the category size by asking how many intervals two points could hit. No individual needs to be assigned to a category.

## Run a small example

The [synthetic CSV](control_example.csv) has 24 rows, a standardized prediction and a score. The two predictors have 2 and 3 categories. Their true largest counts are 12 and 8. Try replacing the second count by 14.

```powershell
uv run --locked control_margins.py control_example.csv --slopes 0.451 --r2 0.990 --levels 2 3 --counts 12 14 --tolerance 0.0000005 --exact
```

|Categorical input|Proposed largest count|Possible offsets within one category|Upper bound|Conclusion|
|---|---:|---:|---:|---|
|Two levels|12|3|12|Unresolved|
|Three levels|14|2|8|Exceeds the limit by six|

Changing 14 back to 8 removes this contradiction. The test cannot establish the correct counts. It also cannot tell whether every reported frequency is simultaneously possible.

The example crosses the two factors in row order. Give their six combinations offsets −8, −5, 1, 4, 10 and 18. In each combination use scores −3, −1, 1 and 3. Set the fitted outcome to twice the score plus the offset, and the observed outcome to that fit plus 1, −1, −1 and 1 respectively. The added errors have zero mean within each group and zero dot product with the score. Standardize the fitted values with the sample standard deviation and round to six places. [Tests](test_control_margins.py) rebuild the CSV, slopes and R² this way.

## Conditions to check first

- Use ordinary unweighted linear regression with an intercept, the same complete rows and a saved **standardized fitted value** for every observation. A probability, a residual, an out-of-sample prediction or a different model needs another analysis.
- Include every noncategorical term, in the exact coding used in the regression. Interactions and arbitrary coding among categorical variables are allowed. A group-specific slope, omitted continuous variable or additional level can invalidate the bound.
- Use the standardized regression slopes and ordinary unadjusted R² from the same fit. Preserve the printed trailing zeroes. This method allows half a unit in the last displayed place.
- Supply standardized prediction error limits with `--tolerance`. For predictions rounded to six places use at least 0.0000005. If the score inputs are also rounded, obtain their full precision or justify additional error bounds before interpreting a failure.
- Use the actual numbers of levels, including any separately coded unknowns. Counts for a broader recruitment pool, weights, duplicate rows or a different analysis subset may change the question.

Keep participant files private. The script runs locally and emits aggregate counts. Give it a CSV headed `prediction` followed by one column per continuous term, in the same order as `--slopes`. Supply the largest count for each categorical variable in the order of `--levels`. A common center can optionally be supplied for each score with `--center`. Otherwise sample means are used.

## Why this is an upper bound

Write the ordinary fitted values as $\hat y$ and their standardized values as $z$. In an intercept model $s_{\hat y}=s_y\sqrt{R^2}$. A standardized slope $\beta_j$ corresponds to the coefficient $c_j=\beta_j/(s_{x_j}\sqrt{R^2})$ for predicting $z$ from the original score. For row $i$ subtract the continuous part

$$z_i-\sum_j c_j(x_{ij}-a_j)$$

where each $a_j$ is fixed across all rows. What remains depends only on the joint categorical level. With level counts $m_1,\ldots,m_d$, one level of factor $q$ permits at most $K=\prod_{j\ne q}m_j$ offsets. Missing combinations can only reduce that number.

The [implementation](control_margins.py) brackets each coefficient with rational arithmetic and outward square-root bounds, then encloses the possible offset of each row in a closed interval. It permits different rows to use different coefficients within those bounds. This relaxation can hide a real discrepancy. It cannot exclude a valid common solution under the assumptions.

Two checks are available.

1. The default packs intervals into chains of mutually disjoint intervals. If $h$ chains hold all but $r$ rows, at most $hK+r$ rows can be covered. Omitted rows count in full. Intervals touching at an endpoint are allowed to share an offset.
2. With `--exact`, a second calculation maximizes the number hit by $K$ points. Each point may be moved right to the first right endpoint of the intervals it hits. For each new point and possible preceding point, add only intervals covering the new point whose left endpoint follows the preceding point. Dynamic programming gives the exact optimum for these intervals. The implementation uses quadratic time in the number of distinct endpoints for each allowed point, so use it on modest files.

This reduces a regression consistency question to the established [partial interval hitting set problem](https://www.mdpi.com/2073-8994/16/2/206). Neither calculation establishes that a paper's inputs were fabricated. Check the model, subset, rounding, recoding, and any replacement or masked values before drawing conclusions.

## Verification

```powershell
uv run --locked python -m unittest test_control_margins -v
```

The tests compare the dynamic program with exhaustive search on all 252 multisets of five intervals with endpoints in {0, 1, 2}. They also generate 100 regressions with correlated predictors, unequal group frequencies, arbitrary group effects and rounded coefficients. Both methods must leave every true largest category count feasible.
