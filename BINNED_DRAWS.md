# Can one set of draws reproduce a histogram?

A chart often shows how many observations fall in each bin, without revealing the data or the scale used to generate them. For a proposed sequence of numbers, this check finds **every possible positive scale** that works with some shift. It can also try the reflected sequence, change the rounding rule, account for clipping, or require the same transformation to fit several panels.

A fit gives a possible numerical construction. It cannot identify a seed uniquely, recover the original order, establish the source of observations or establish anyone's intent. Simulation, illustration and privacy protection can be legitimate. Check the stated purpose of the data before interpreting a result.

## An invented example

Open the [site](docs/) locally and choose **Tools → Compare histograms**, or run

~~~console
uv run --locked binned_draws.py binned_example.json
~~~

The [input](binned_example.json) has twenty candidate values. The target counts are 5, 4, 3, 3, 2 and 3, with internal cuts at 1, 2, 3, 4 and 5. A value equal to a cut goes to the right. Try $y=3+2z$, round down, then clip to the interval 0 through 5. The result is exactly the six target counts.

Many other equations work here. The allowable scales form the open interval $(25/14,200/91)$. The [program](binned_draws.py) selects the midpoint $725/364$ and gives one valid shift $269/91$. Endpoints can be open, closed, or infinite. The shift interval in the output is conditional on the chosen scale.

Reflecting the draws by changing $z$ to $-z$ gives a minimum gap of one. This refers to **running totals**. Up through bin two the target has nine observations. Across all the internal cuts, minimize the largest absolute difference between a fitted running total and its target. A gap of zero is equivalent to matching every bar. A gap of one does not promise that moving just one observation will fix the chart. Several disjoint changes can be required.

## Input choices

| Field | Meaning |
|---|---|
| `cuts` | Strictly increasing internal boundaries. Count both tails, with no outer cuts unless you supply additional bins. |
| `counts` | Nonnegative integer bin counts from left to right. Use one more count than cuts, including zero counts. |
| `draws` | A list of candidate values, one per observation. You can use a generator instead. |
| `reflect` | If true, also try a decreasing transformation and report the smaller error first. The default is increasing only. Reordering a sequence has no effect on a histogram. |
| `rounding` | Use `continuous` (default), `floor`, `ceil`, `nearest` (half up), `even` (nearest, ties to even) or `truncate` (toward grid index zero). |
| `step` and `origin` | Optional positive spacing $h$ and origin $g$ of the rounding grid. Defaults are 1 and 0. Omit for continuous values. |
| `clip` | Optional lower and upper bounds **after** rounding. Use null for a missing bound. |

The command line reads decimal tokens exactly. A quoted fraction like "1/3" works too. In the Python API, use a string for a printed decimal. A Python float, including an output from NumPy converted to float, is interpreted as its exact binary value. The transformation is then evaluated in rational arithmetic. A particular plotting or simulation program may round intermediate products or calculate edges slightly differently. Check boundaries in the original software as well.

### Generating a candidate

Replace the draws field with a generator like this one.

~~~json
"generator": {"engine":"legacy", "seed":73, "law":"normal", "skip_uniforms":20, "skip":6}
~~~

Use NumPy's legacy RandomState or choose "default" for default_rng. The program discards the requested number of uniforms, then skips outputs of the specified law, then takes as many draws as the counts require. Supported laws are standard normal, uniform on $[0,1)$, unit-mean exponential and unit-scale gamma. Use "normal", "uniform", "exponential" or "gamma" and optionally give a positive "shape" for gamma. The seed is required. The engine and law default to legacy and normal. Both skips default to zero. The skip lengths refer to values returned by these methods. No assumption is made about the number of underlying generator steps per returned value.

Use "panels" with a list of objects containing cuts, counts and draws or generator to require a common shift, scale, sign and rounding convention. Each generator starts independently from the seed in that panel. For a custom stream with intervening operations, generate all candidate arrays first and supply their values.

## Why the answer is exact

Work with one chosen direction and sort the signed draws as $z_1,\ldots,z_n$. Transform by $m+s z$ with $s>0$. For continuous values an internal cut $t$ counts every transformed value strictly below $t$. Clipping makes that count zero if $t$ is at or below the lower clip, or $n$ if it is above the upper clip.

For a grid, let $k=\lceil (t-g)/h\rceil$. The reported value is left of the cut precisely when its rounded grid index is less than $k$. Pull this criterion back to the unrounded value.

| Rule | Threshold $T$ | Count values satisfying |
|---|---|---|
| Continuous | $t$ | $y<T$ |
| Floor | $g+hk$ | $y<T$ |
| Ceiling | $g+h(k-1)$ | $y\le T$ |
| Nearest, half up | $g+h(k-1/2)$ | $y<T$ |
| Nearest, ties to even | $g+h(k-1/2)$ | $y\le T$ for odd $k$, $y<T$ for even $k$ |
| Truncate | Floor for $k>0$, ceiling otherwise | Corresponding rule above |

With a free location, floor and half-up differ only by a shift of half a step. Trying both does not give two independent confirmations.

For a desired running total $c$ and tolerance $e$ let $L=\max(0,c-e)$ and $U=\min(n,c+e)$. When the criterion is strict, at least $L$ observations must fall strictly below $T$ and the next observation after the first $U$ must reach or exceed it. Thus

$$
T-s z_{U+1}\le m < T-s z_L.
$$

Omit the left bound for $U=n$ and the right bound for $L=0$. For the inclusive threshold the left inequality becomes strict and the right becomes inclusive. These statements use order statistics with multiplicities, so tied draws cannot be split at will.

Combine all panels. Each lower bound $T_i-s a_i$ on $m$ must be no greater than every upper bound $T_j-s b_j$. A pair allows equality only when both ends include it. In symbols,

$$
T_i-T_j \le s(a_i-b_j).
$$

Use a strict inequality whenever either bound excludes equality. Each pair yields a lower or upper scale limit, or a constant comparison when the difference in draws is zero. Intersect those limits with $s>0$. Whenever that interval is nonempty, choosing a scale inside it gives overlapping bounds on the shift. Pick a shift and run the transformation forward on all the actual draws. This proves sufficiency and checks the implementation. If the scale interval is empty, a single impossible comparison or two incompatible endpoints suffice to explain the failure.

Larger tolerances relax all the conditions, so an integer binary search finds the smallest feasible $e$. In the JSON, each "from" pair identifies the lower-bound and upper-bound cuts by one-based panel and cut numbers. An empty source for the lower scale limit denotes $s>0$. A nonzero error has a conflict at one less count of tolerance. The running time per feasibility check after sorting is quadratic in the total number of cuts and independent of the number of possible shifts or scales.

## Where the rounding convention matters

For draws 0, 1, 2 and cuts 1, 2, 3, seek counts 1, 0, 2, 0. The only increasing fit under ties to even is $m=1/2$, $s=1$. The unrounded values .5, 1.5, 2.5 yield 0, 2, 2. Under half-up rounding the upper and lower scale limits meet at one but exclude it. The smallest gap becomes one. Screen readers can find tabulated values in the site's **Exact values and bin counts** disclosure.

## Verification and use in research

[The independent enumeration](verify_binned.py) finds every location where forward rounding of an observation changes its bin. At each scale where two such lines cross and in each intervening region it checks the boundary locations and the open intervals between them. That finite set covers all attainable running totals. Across 228 synthetic settings, including joint fits of two panels, the two procedures agree on all 39,600 direction-specific minimum errors. There are 5,512 exact fits. The counts describe constructed tests, not an estimate of specificity.

~~~console
uv run --locked python -m unittest test_binned_draws
uv run --locked verify_binned.py
~~~

[Blacklight's work on seeded data](https://blacklight.science/posts/papers-report-rng-data/) motivates checking a generator against research records. This particular problem starts with a histogram and a candidate list. Its ingredients include [elimination of linear inequalities](https://mathworld.wolfram.com/FourierMotzkinElimination.html) and the idea of [minimizing a cumulative-distribution distance over shifts and scales](https://doi.org/10.1214/25-EJS2349). The gap here uses counts at specified cuts. It is not a calibrated significance test.

Coarse bins, flexible transformations and many searches can produce matches. Record the tested seeds, offsets, signs, sample sizes, measurement rules and edge choices. Check whether the result predicts a new panel, a correlation or a count that did not enter the fit. A useful control repeats the full selection procedure on unrelated data. If sample extrema determined the bin edges, check those extrema separately as well. A miss rules out only the transformations and candidate values actually tested.
