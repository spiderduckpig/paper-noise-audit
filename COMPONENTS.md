# Can the first component explain so little?

> **This is a truth-seeking experiment in reviewing scientific literature. We make no allegation of fraud or misconduct.** Every number in the example below is synthetic.

A study can report how much variation the first principal component explains even when its individual questionnaire answers are unavailable. A summary table sometimes lets a reader place a lower bound on that percentage. The key ingredients are the number of items, **raw Cronbach’s alpha** for each scale and **Pearson correlations between the scale scores**.

## Try an example

Four scales have 5, 4, 6 and 5 items. Their reliability estimates and correlations are in [component_example.json](component_example.json). A synthetic item correlation matrix that produces those summaries is constructed in [the tests](test_component_bound.py).

```sh
uv run --locked component_bound.py component_example.json
uv run --locked python -m unittest test_component_bound
```

| Assumed analysis | Lower bound as a share of 20 items |
|---|---:|
| First unrotated principal component of the item correlation matrix | 43.03164% |
| Leading root after replacing the diagonal with arbitrary nonnegative communalities | 38.03164% |
| Leading root with initial squared multiple correlations on the diagonal | 40.31433% |

The same reported value of 39% would conflict with the first and third analyses. The second check leaves the question open. Each result allows half a unit in the final printed place of every supplied coefficient and rounds the bound down for display. Use `--units 1` to allow a full unit, for instance if truncation is possible. Compare against the **upper** rounding endpoint of the published percentage.

## Check applicability first

- The scores must be sums or averages of **disjoint** sets of items. All statistics must refer to the same records, item coding and weights. Standardizing a finished sum before correlating it is fine.
- Use the ordinary raw alpha for those items. Standardized alpha works when the composite is the sum of standardized items. It can give the wrong result for a sum of unstandardized items with unequal variances.
- Use the original Pearson relationships among scores. Loadings, correlations between latent factors, rank correlations, partial correlations and reliability-adjusted estimates answer different questions.
- Enter each coefficient as a quoted decimal string, including trailing zeros. The rows of `lower` form the strictly lower triangle of the correlation table in scale order. The first row is empty.
- If some scales cannot be used, supply `total_items` for the full item count in the component analysis. Count omitted items too. A composite and its subscales cannot both be used when they share items.
- These bounds apply to **unrotated** quantities as a share of the original number of standardized items. Check the extraction, diagonal, rotation, denominator, missing responses and any item removals before using them. A later principal-axis iteration can change the diagonal. The squared-multiple-correlation bound applies only to initialization.
- The calculation does not estimate common-method bias or establish whether any bias affects a result. The limitations of the single-factor test are discussed in [Howard, Boudreaux and Oglesby](https://doi.org/10.1080/1359432X.2024.2393462). For background on alpha, see [University of Virginia Library](https://library.virginia.edu/data/articles/using-and-interpreting-cronbachs-alpha).

## Where the bound comes from

Let $R$ be the correlation matrix of the individual items. Within a scale of $k$ items with SDs $s_i$, define a unit vector $v$ proportional to $(s_1,\ldots,s_k)$ with zeros outside the scale. The definition of raw alpha gives

$$
g=v^\mathsf{T} R v
=\frac{\operatorname{Var}(\sum_i X_i)}{\sum_i\operatorname{Var}(X_i)}
=\frac{k}{k-(k-1)\alpha}.
$$

Each score direction has length one. Disjoint scales make these directions orthogonal. Put the directions in the columns of $V$. If $C$ is the scale correlation matrix, then

$$
V^\mathsf{T} R V = D C D, \qquad D=\operatorname{diag}(\sqrt{g_1},\ldots,\sqrt{g_m}).
$$

For any nonzero vector $a$, the Rayleigh quotient of $D C D$ at $a$ equals the quotient of $R$ at $Va$. This cannot exceed the largest eigenvalue of $R$. Dividing by the total item count gives the share of variation. The calculation still works with omitted scales because it needs only one admissible direction.

Replacing the unit diagonal of $R$ with nonnegative entries reduces its Rayleigh quotient by at most one. The second row of the example allows that full reduction.

### When the initial communalities are squared multiple correlations

Within a block let $Z_i$ be standardized items, $Y=\sum_i v_i Z_i$ and $Y_{-i}=Y-v_i Z_i$. Write $h_i$ for the fraction of variance in $Z_i$ explained by linear regression on the remaining items. The predictor $Y_{-i}$ uses a subset of those items, so

$$
|\operatorname{Cov}(Z_i,Y_{-i})|^2 \le h_i\operatorname{Var}(Y_{-i}).
$$

Also $\sum_i v_i\operatorname{Cov}(Z_i,Y_{-i})=g-1$ and $\sum_i\operatorname{Var}(Y_{-i})=(k-2)g+1$. Cauchy–Schwarz gives

$$
\sum_i v_i^2 h_i \ge \frac{(g-1)^2}{(k-2)g+1}.
$$

This lower bound on the projected diagonal is increasing for $g\ge1$. The implementation conservatively uses zero for the extra term if the lower endpoint is below one. For each block, replace the compressed diagonal $g$ by $g-1$ plus this extra term. The off-diagonals stay unchanged.

### Numerical verification

[The implementation](component_bound.py) uses a floating-point eigenvector only to suggest an integer direction. For that fixed direction it evaluates the lower bound again using fractions. Integer square roots give outward brackets on the scale factors. The sign of each cross-product determines which endpoint is conservative. The printed direction can be passed back as `direction` to `certify`. Any valid direction gives a defensible lower bound. Some give a tighter one.

The tests include 300 randomly generated positive-definite covariance matrices, unequal item variances, negative correlations, an exact constructed example and an instructive failure case. In the last case the first principal component explains **51%**. Rotating the first two loading columns by 45 degrees gives **34% each**. A paper describing the largest rotated share could legitimately report 34%. This is why the extraction details matter.
