# Reconstructing survey responses from random seeds

> [!IMPORTANT]
> **This is a truth-seeking experiment in reviewing the scientific literature.**
> We selected these papers as examples for further review. **We do not claim that any of them is evidence of fraud of any kind or of research misconduct.**
>
> The checks show which numbers we can reproduce. They cannot establish how or why a file was prepared, who prepared it, or anyone’s intent. Legitimate explanations include privacy protection, disclosed simulation, and differences between data releases.

[Read the 15-page research brief](Evidence.pdf) · [See the methods and limitations](METHODS.md) · [Run the checks](#quick-verification)

## Explore Paper Recheck

The [interactive study index](docs/) includes three examples, alternative explanations, accessible data tables and links to the underlying calculations. To use it locally, download this repository, extract the files and open [docs/index.html](docs/index.html) in a browser. Choose **Tools** to check sample sizes, compare principal component bounds or test whether two summaries can come from the same records. The site works offline. Following the links to publications, archives and GitHub requires a connection.

We’re testing whether short computer programs using random seeds can reproduce values in public research files, and whether those values agree with published tables and figures. We developed the programs after examining the files. They give possible ways to generate the numbers. They do not identify the original code or establish whether a survey took place.

## Examples under review

| Paper and data | What the code reproduces | Comparison with the paper |
|---|---|---|
| [Consumer advertising](https://pmc.ncbi.nlm.nih.gov/articles/PMC13382170/) · [data](https://data.mendeley.com/datasets/m3n2zwc7tz/1) | Seeds 16, 7 and 42 recover all 24,772 varying cells of the cleaned file with no row inputs or category counts. The date seed 20260319 selects all 54 quality exclusions and generates all 1,701 ratings and 243 blanks in those rows. | All 40 profile counts, 9 standardized alphas and 36 Table 4 ratios match. Including a seed-99 eligibility layout gives all 36 measurement fields throughout the raw file. |
| [Impulsive buying](https://pmc.ncbi.nlm.nih.gov/articles/PMC13393708/) · [v1](https://data.mendeley.com/datasets/9kb3djy4r5/1) · [v2](https://data.mendeley.com/datasets/9kb3djy4r5/2) | Given category counts, all 20,026 cells of v1 and 22,382 of v2 match. A seed-321 shuffle of 631 indices explains all 589 retained positions. Across revisions 9,980 shared answers changed. | V2 reproduces all 8 standardized alphas and 28 Table 4 ratios. V1 matches 0 of 7 and 0 of 21 comparable entries. |
| [Rural teachers](https://www.mecs-press.org/ijmecs/ijmecs-v18-n2/IJMECS-V18-N2-11.pdf) · [data](https://data.mendeley.com/datasets/8mpsnnndnd/1) | Seed 11 gives all 2,880 baseline answers and 360 administrative entries. Continuing the stream with four repeat counts reproduces all 459 session positions and 4,590 values. The paper restricts access to nonaggregated logs. A privacy reconstruction is plausible. Post-test changes remain unresolved. | The baseline gives all Figure 7 correlations and fits every Figure 8 point to one pixel. Weekly totals reproduce Figure 9. The slope, module percentages, Table 3 and pages 181 and 185 contain discrepancies. |

The two consumer papers share a coauthor, so we treat them as related examples. The sample was selected during exploration and cannot tell us how common these patterns are.

## What we plan to review

- **Advertising.** How did the survey export become the public workbooks, including the rows marked for exclusion?
- **Impulsive buying.** Which changes between releases explain the differences in the answers?
- **Rural teachers.** Were the session rows reconstructed for privacy, and which aggregate totals do they represent?

We welcome corrections and alternative explanations grounded in public documentation or reproducible calculations. Please keep discussion focused on the methods and protect participant privacy.

## Quick verification

Use [uv](https://docs.astral.sh/uv/) in this directory. The lockfile and Python pin are included. The following command downloads seven public sources if absent, checks the exact hashes, compares workbooks to the numerical recipes, checks the advertising raw file, and recalculates the consumer-paper table entries. It makes no external submission.

```powershell
uv run --locked verify.py
```

After download, use `uv run --locked verify.py --offline`. The commands below run the fixed recipes without needing any source workbook. They print aggregate counts and digests only. The digests are SHA-256 of uncompressed 8-bit integer answers in row-major order with no headers. Raw measurement blanks are encoded as zero.

```powershell
uv run --locked replay_advertising.py
uv run --locked replay_screening.py
uv run --locked replay_buying_original.py
uv run --locked replay_buying.py
uv run --locked replay_teacher.py
uv run --locked replay_usage.py
uv run --locked python -m unittest -v
```

The separate session digest uses 32-bit little-endian integers for week, experimental position and the ten log fields with durations and latencies in hundredths. Reproducing a stored digest checks the code. Comparing with the workbooks independently verifies the source match. The constants were inferred from the datasets after discovery. They are compatible recipes, and the inverse problem has multiple solutions.

## Full replication

[The manifest](sources.json) pins 22 files by public URL, size and SHA-256. Original documents and respondent-level data are excluded from the package. The local `cache` is ignored by Git. Keep it private. The download script verifies sources before reading them and refuses to overwrite a mismatched source. A later repository revision or regenerated XML may need manual verification. The individual cases can run independently.

```powershell
uv run --locked sources.py
uv run --locked audit_surveys.py
uv run --locked audit_routing.py
uv run --locked audit_teacher.py
uv run --locked audit_usage.py
uv run --locked derive.py
uv run --locked fit_original.py
uv run --locked checks.py
uv run --locked validate_search.py
uv run --locked validate_order.py
uv run --locked secondary.py
```

For a subset, `uv run --locked sources.py ads buy` gets the two consumer records. Use `teach` for the teacher study and `students firms ckd` for secondary leads. The following optional commands analyze the archived code corpora, check priority lists and render the report. The code archives require a larger download. Their fixed revisions and hashes are in [archives.py](archives.py). The public finding lists can change. The original list counts and hashes are in [list_check.json](results/list_check.json).

```powershell
uv run --locked measure_seeds.py
uv run --locked scope.py
uv run --locked report.py
```

`report.py` draws the reviewed narrative as a static PDF with embedded fonts using Segoe UI, Georgia and Consolas on Windows. Read the CSVs for exact numbers when rerunning a changed analysis. The report does not automatically update its narrative.

## Screen another public file

First verify permitted access and the intended meaning of the specific field. Legitimate uses include teaching examples, simulated comparison arms, imputation flags, privacy replacements, plotting jitter, random allocation, bootstraps and train/test assignments. An undeclared or ambiguous hit needs review. Avoid using identifiers or any nonconsenting records as substantive data.

```powershell
uv run --locked scan.py cache/survey/files/8mpsnnndnd_1_0.xlsx --wide --seeds 11 42 123 --nearby
uv run --locked blocks.py cache/survey/files/9kb3djy4r5_2_0.xlsx
uv run --locked structure.py cache/survey/files/m3n2zwc7tz_1_1.xlsx --fields 5:29
uv run --locked long_offsets.py cache/survey/files/m3n2zwc7tz_1_1.xlsx --seeds 42 --families legacy-U
uv run --locked row_order.py cache/survey/files/9kb3djy4r5_1_0.xlsx --fields 7:34 --gaps 0
```

- `scan.py` checks single columns, signs, reversal, offsets, ranks, categorical encodings and optional transformed series. The small-seed variants are explicit and finite.
- `blocks.py` checks common generators for response blocks after subtracting row means. Its scores are leads only.
- `long_offsets.py` scans all contiguous starting positions in a bounded stream. It recovers the advertising profile fields starting at uniform draw 32,796.
- `row_order.py` compares covariances of differences between questions even when rows have been shuffled. It requires correct scale groupings. For the example above its top match is the NumPy legacy generator with seed 100 after seven 589-draw blocks.
- `structure.py` checks linear mixtures and finds shifted noise peaks for individual questions, including unknown skips. Specify a complete rectangular block. Header and sheet indexing are zero-based, and the right endpoint of a slice is excluded. On the example, the top seed is 16 with width 6. The first starts are 5,067, 5,631 and 6,195.
- `derive.py` re-estimates several shared coefficients from the selected source files. `checks.py` runs simpler refits, shifted streams, seed alternatives, whole-row shuffles and changes to the fitted rules.

No finite tool covers arbitrary shuffling, user-defined generators, unknown seeds or processing. A score alone cannot establish fabrication. The high-value step is to find an independently checkable consequence for an actual published result.

## Checking two versions of a dataset

[Can the same rows explain two tables?](PAIRING.md) This separate method tests whether any mixture of two aligned score files can explain overlapping means and sample standard deviations. The four-row example is entirely synthetic. Run it with `uv run --locked paired_scores.py`.

## Checking a reported first component

Open [the study index](docs/index.html) locally and choose **Methods → Explore component bounds and rotation**. Change the rounding allowance or rotate the axes to see why two summaries of the same answers can look different.

[Can the first component explain so little?](COMPONENTS.md) A scale correlation table, raw reliability coefficients and item counts can bound the leading unrotated component even when the questionnaire responses are unavailable. The [synthetic example](component_example.json) demonstrates how rounding, extraction and rotation affect interpretation. Run it with `uv run --locked component_bound.py component_example.json`.

## Checking a reported sample size

[Which sample sizes fit the item summaries?](ITEMS.md) A synthetic questionnaire illustrates how rounding, missing responses and the definition of kurtosis affect the answer. Check four item summaries without access to individual responses with `uv run --locked item_moments.py item_example.csv --n 200 --search 4 500`.

## Checking unknown exclusions

[Could exclusions explain two loadings?](EXCLUSIONS.md) Test every choice of retained rows and allow blanks to take any value in a specified range. This applies when both loadings are correlations with the same score. Try the [synthetic data](correlation_example.csv) with `uv run --locked correlation_bound.py correlation_example.csv --keep 28 --loadings .90 .87 --blank 1 5`.

## Checking reported category counts

[How large could one category be?](CONTROLS.md) A file can omit categorical predictors and still include saved regression predictions. Use their rounding intervals to test the reported counts, even with arbitrary interactions among categories. The [synthetic example](control_example.csv) shows how a proposed count of 14 can exceed a limit of eight.

[Can a sequence of draws reproduce a histogram?](BINNED_DRAWS.md) Check every shift and scale for a candidate sequence, with optional reflection, rounding and clipping. The invented example in `uv run --locked binned_draws.py binned_example.json` has many exact fits. A second example works at only one scale.

[Can a grouped score reach the reported AUC?](SCORE_BANDS.md) Check score bands and upper limits on the number of yes answers. The five-question example shows how a single group can make the stated discrimination impossible.

[Can four t statistics tell us the mediated percentage?](MEDIATION.md) Check a simple linear mediation table using signed t ratios and residual degrees of freedom. The worked examples include two different sample sizes that yield the same four displayed statistics.

## Evidence tables

| Question | File |
|---|---|
| How do the advertising exclusions work? | [Quality rules](results/ads_exclusions.csv) · [Date and shuffle controls](results/advertising.json) · [Profile thresholds](results/ads_profiles.csv) · [Survey paths](results/ads_routing.csv) |
| What survives a row shuffle? | [Candidate rankings](results/order_search.csv) · [Held-out questions](results/order_transfer.csv) · [Pool sizes](results/order_sizes.csv) · [Failure cases and fresh simulations](results/order.json) |
| Which printed numbers match? | [Every checked entry](results/article_tables.csv) · [Version differences](results/buy_versions.csv) · [Mixing sensitivity](results/buy_effects.csv) |
| Do simple alternatives explain the match? | [Refits](results/refits.csv) · [Other seeds](results/decoy_seeds.csv) · [Planted data](results/planted.csv) · [Estimated coefficients](results/derivation.json) |
| Where does the teacher article conflict? | [Correlations](results/teacher_correlations.csv) · [Scoring](results/teacher_reliability.csv) · [Paired tests](results/teacher_wilcoxon.csv) · [Printed means and SDs](results/teacher_table2.csv) · [Plots](results/teacher_figure_checks.csv) · [Diagnostics](results/teacher_diagnostics.csv) |
| How do the baseline and logs connect? | [Continuous generator](replay_usage.py) · [Week by week](results/teacher_weeks.csv) · [Control seeds and chart checks](results/teacher_usage.json) · [Qualitative bar counts](results/teacher_themes.csv) |
| Which seeds show up in coding answers? | [API-specific counts](results/seed_rates.csv) · [Answer identifiers](results/seeds.csv) |
| Which leads are outside the three cases? | [Student, manufacturing and split checks](results/secondary.json) · [All 33 matching splits](results/ckd_matching_splits.csv) |
