# Could exclusions explain two reported item loadings?

> **An experiment in truth-seeking and scientific literature review.** A failed check identifies a question for verification. It cannot establish fraud, intent or who prepared a file.

Suppose a study starts with 30 records, retains 28 and reports correlations of .90 and .87 between two survey questions and the same score. The archive includes all 30 records. One answer is blank. Would any choice of two exclusions and any fill between 1 and 5 make both correlations possible?

Run the [checker](correlation_bound.py) on the [synthetic example](correlation_example.csv).

~~~powershell
uv run --locked correlation_bound.py correlation_example.csv --keep 28 --loadings .90 .87 --blank 1 5
~~~

The printed values require an absolute correlation of at least **.550351** between the two questions. Even with the exclusions and a freely chosen fill, their absolute correlation is at most **.278626**. Both bounds are conservative. The reported loadings and these data are incompatible under this model.

Try keeping 17 rows. The answer becomes inconclusive. The method deliberately allows some combinations that may be impossible in real data. It only flags a conflict when an upper bound falls strictly below the necessary value.

## Applying the check

- Use two quantitative survey items. Pass their CSV headers with `--columns` if they differ from x and y. Report the number actually retained, with both items and the score measured on the same records. Run the check separately for every plausible count.
- Supply the original decimal precision. An entry of .90 and an entry of .9 imply different rounding allowances. Use the absolute magnitude of each loading or preserve the original signs. The certificate allows reversing a whole item.
- With `--blank LOW HIGH`, each blank can independently take any value in that closed interval, including non-integers. A literal zero is observed data. Convert an explicitly documented missing-value code to a blank in a separate copy when appropriate.
- The test applies to ordinary, unweighted Pearson correlations with a shared score, including many reflective PLS outer loadings. Model-based latent factor parameters, component weights, rank or polychoric estimates, different analysis sets, survey weighting, case-specific transformations and imputation outside the specified bounds need other checks.
- Confirm the item labels and the analysis version before interpreting a conflict. A column shifted during export could invalidate the comparison. The command reports only aggregate bounds. Keep original records private.

## Why the two bounds work

### The printed loadings require the items to correlate

Represent centered and normalized variables by unit vectors. For each loading take the smallest absolute value allowed by rounding, denoted by u and v. Reverse item orientations if needed. Resolve both item vectors along and perpendicular to the score. Cauchy–Schwarz on the perpendicular parts gives

~~~text
|r| ≥ max(0, u v − √[(1−u²)(1−v²)]).
~~~

This is the familiar three-variable correlation constraint. It works even if the score was calculated from many other questions. The checker encloses the square root from above with integer arithmetic.

### The archive limits what exclusions can accomplish

For a subset of k rows, let X and Y be the centered sums of squares and C the centered sum of products. We seek a bound valid for every allowed subset and every permitted fill. First subtract one fixed constant from each column, using the mean of the interval midpoints for convenience. This translation has no effect on centered quantities.

1. Enclose each column sum by adding the k smallest lower endpoints and the k largest upper endpoints. Enclose its sum of squares in the same way, allowing zero if an interval straddles zero. Subtract the largest squared column sum divided by k from the lower limit. The upper limit may safely ignore this subtraction. If either resulting variance lower bound is nonpositive, report an inconclusive result.
2. Enclose √(X/Y) between positive p and q. Set a = 1/(p+q) and b = pq/(p+q). Then √(XY) ≥ aX+bY. This follows by expanding (√(X/Y)−p)(√(X/Y)−q) ≤ 0. The code rounds p down and q up.
3. For a trial threshold t in (0,1] and a sign s of +1 or −1, set g(x,y) = sxy − t(ax²+by²). If the signed correlation could reach t, then sC−t(aX+bY) would be nonnegative.
4. That last expression equals the sum of g over the subset less g of the two column sums divided by k. Bound the first term using the k largest per-row maxima. For the correction, maximize −g at the four corners of the column-sum rectangle. This is valid because −g is convex in either input with the other fixed.
5. For an interval-valued row the maximum of g occurs on an edge. Its Hessian has determinant 4t²ab−1 ≤ 0. A strictly interior maximum cannot be isolated. In the singular case a flat direction reaches the boundary with the same value. Each edge is a concave quadratic, maximized at its vertex clipped to the edge or an endpoint. This step matters when a blank's optimum is between its two allowed endpoints.

If the resulting upper expression is strictly negative for both signs, every valid absolute correlation is below t. The decision uses the required threshold directly. A separate bisection gives the displayed upper bound. All certificate arithmetic uses rational values with outward square-root enclosures. This construction sacrifices tightness so it can avoid enumerating the subsets.

## Verification and prior work

Run `uv run --locked python -m unittest test_correlation_bound`. The tests include exhaustive small subsets, negative correlations, fills inside their intervals, arbitrary printed precision, degenerate columns and positive controls generated from a shared score.

There is extensive earlier work on [estimating correlations under interval uncertainty](https://scholarworks.utep.edu/cs_techrep/631/) and [sensitivity to omitting observations](https://arxiv.org/abs/2011.14999). This implementation combines a necessary condition from printed loadings with a conservative bound allowing both uncertain values and unknown exclusions. No claim of priority is made.
