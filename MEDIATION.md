# Can four t statistics tell us the mediated percentage?

> **A truth-seeking experiment in scientific review.** A mismatch identifies a question to investigate. It establishes no finding of fraud or intent. All examples on this page are invented.

A paper might report an indirect effect as a percentage of a total effect. In a common three-regression model, four signed t statistics allow a second way to check that percentage, even if the raw coefficients are missing or the units have changed.

Use this test for **one linear mediator**, ordinary least squares, conventional residual-based standard errors, the same rows and the same controls throughout. The outcome regression includes the predictor and the mediator without an interaction. Each model has an intercept. The two outcome regressions must use the same outcome. Standardizing or changing the units of a variable consistently is fine.

## A worked example

Read the signed t ratios in the following order. X is the predictor, M the mediator and Y the outcome. Include the same adjustment variables in every row.

| Symbol | Equation | Coefficient being tested | Example t |
| --- | --- | --- | ---: |
| A | M on X | X | 2.400 |
| B | Y on X and M | M | 3.000 |
| C | Y on X | X, the total slope | 2.697 |
| D | Y on X and M | X, the direct slope | 2.000 |

Here the full outcome equation has **91 residual degrees of freedom**. With no other controls this means 94 observations. This is the residual df of the equation containing M, one below the residual df in the total equation.

| Question | Result at the displayed precision |
| --- | --- |
| Can the four t statistics agree? | Their rounding intervals pass a necessary test at 91 df. |
| Which residual df pass between 1 and 10,000? | Only 91. |
| What mediated share follows from A, B and C? | An enclosing interval of 26.681% to 26.711%. |
| Would a reported 26.7% pass? | Yes. |
| Would a reported 35.0% pass? | No. Check the rows, methods, labels and denominator. |

Open the offline website and select **Mediation** from the tools, or run the standalone checker.

```powershell
uv run --locked mediation_check.py --search 1 10000
uv run --locked mediation_check.py --t 2.400 3.000 2.697 2.000 --df 91 --percent 35.0
uv run --locked python -m unittest test_mediation_check
```

The browser example uses three decimal places for every t. The [Python version](mediation_check.py) accepts different printed precisions. Keep trailing zeros. Adding a zero that was never printed would incorrectly shrink the rounding allowance. Use a leading zero for a negative decimal on the command line.

## Where the check comes from

Write $a$, $b$, $c$ and $d$ for the slopes tested by $A$, $B$, $C$ and $D$, respectively. Let $\nu$ be the full residual df. In the three equations, $c=d+ab$. The same decomposition can be written in terms of the signed t statistics.

$$
C\sqrt{\nu+B^2}=D\sqrt{\nu+1+A^2}+AB.
$$

The mediated share is defined when $c$ is nonzero.

$$
100\,\frac{ab}{c}=100\,\frac{AB}{C\sqrt{\nu+B^2}}.
$$

To see why, first remove the intercept and the shared controls from X. Denote its remaining sum of squares by $S_X$. Let $S_M$ be the residual sum of squares in the mediator equation, $S_Y$ in the full outcome equation and $S_T$ in the total equation. Adding M to that last equation reduces the residual sum of squares by $B^2 S_Y/\nu$. Therefore $S_T=S_Y(\nu+B^2)/\nu$.

The slope standard errors satisfy

$$
s_a^2=\frac{S_M}{(\nu+1)S_X},\qquad
s_b^2=\frac{S_Y}{\nu S_M},\qquad
s_c^2=\frac{S_T}{(\nu+1)S_X}.
$$

Hence $s_a s_b/s_c=1/\sqrt{\nu+B^2}$. Adding the mediator also changes the residual variation of X by a factor of $(\nu+1)/(\nu+1+A^2)$, since the partial squared correlation of X and M is $A^2/(\nu+1+A^2)$. This gives $s_d/s_c=\sqrt{(\nu+1+A^2)/(\nu+B^2)}$. Substitution into the slope decomposition yields both equations.

These are consequences of established partitioned-regression algebra. For the related omitted-variable identities see [Cinelli and Hazlett, equations 12 and 13](https://carloscinelli.com/files/Cinelli%20and%20Hazlett%20-%20Making%20Sense%20of%20Sensitivity.pdf#page=11). A mediation-specific antecedent is [Jiang and colleagues, Lemma 2](https://www3.stat.sinica.edu.tw/statistica/oldpdf/A31n414.pdf#page=8). Their geometric expressions for the four tests give the same relationships after restoring the signs. The purpose here is to audit rounded summaries and find every compatible integer df in a specified range.

## Rounding and identification

Each printed number supplies a closed interval extending half a unit in the last place. The two sides of the first equation are enclosed separately, by signed interval multiplication and outward bounds on square roots. If the two sides are disjoint, no joint solution exists under the assumptions. Overlap is a necessary condition. The endpoints used to obtain it might require different values of the same statistic.

For the percentage calculation, $B/\sqrt{\nu+B^2}$ is increasing in B. The checker evaluates the linked expression at each endpoint and uses both endpoints of A and C. It leaves the share undetermined if the interval for C includes zero. Shares may be negative or above 100% when paths oppose each other.

The search tests a finite user-specified interval of positive integer df. It can exclude an entire range if the two sides never overlap over that range. It can also keep a whole range if the highest lower bound on each side never exceeds the lowest upper bound on the other. Each endpoint is monotone in df, so these extrema occur at the limits of the range. The remaining ranges are subdivided. Separate answers are preserved.

**Two sample sizes can pass.** Try these four invented statistics.

```powershell
uv run --locked mediation_check.py --t 3.000000 9.000000 6.157074 5.333772 --df 96 --search 1 2000
```

Both 96 and 396 residual df pass. With no extra controls these correspond to 99 and 399 rows. The [tests](test_mediation_check.py) explicitly construct both datasets. The two mediated percentages differ, so check the actual observation count and model specification before quoting either.

## When to set the check aside

- The same formulas generally fail with robust, clustered or bootstrap SEs for the path t ratios, weights, latent variables, logistic links, multiple mediators, interactions, or differing controls or rows. A bootstrap interval for the indirect effect alone can coexist with ordinary OLS t tests.
- An indirect effect divided by the total is only one possible definition. An absolute share, ratio of two indirect effects, or average over multiple fits is a different quantity.
- A correct arithmetic identity does not validate the underlying data, causal assumptions or interpretation. A numerical discrepancy can arise from a mislabeled table, a changed analysis, a dropped covariate, a different precision rule or a transcription error.
