"""Compile the exploratory research brief. All charts summarize aggregate outputs."""

import csv
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics as fonts
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from sources import CATALOG, RESULTS, ROOT

W, H = 612, 792
M = 46
RIGHT = W - M
COL = RIGHT - M
INK = "#132E3E"
TEAL = "#006E68"
RUST = "#A43F25"
MUTE = "#455F6B"
PALE = "#EAF5F1"
SOFT = "#F1F4F6"
LINE = "#CCDADB"
WHITE = "#FFFFFF"
SAND = "#FCF1E9"
FONTFILES = {
    "Text": "segoeui",
    "Bold": "segoeuib",
    "Serif": "georgia",
    "SerifB": "georgiab",
    "Code": "consola",
}
LF = {
    "Text": "DejaVuSans",
    "Bold": "DejaVuSans-Bold",
    "Serif": "DejaVuSerif",
    "SerifB": "DejaVuSerif-Bold",
    "Code": "DejaVuSansMono",
}
for k, v in FONTFILES.items():
    file = next(
        (
            q
            for q in [
                Path("C:/Windows/Fonts") / (v + ".ttf"),
                Path("/usr/share/fonts/truetype/dejavu") / (LF[k] + ".ttf"),
            ]
            if q.is_file()
        ),
        None,
    )
    if file is None:
        raise FileNotFoundError(
            "Install standard Segoe UI / Georgia or DejaVu fonts to render the PDF."
        )
    fonts.registerFont(TTFont(k, str(file)))


def rows(name):
    with (RESULTS / (name + ".csv")).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


class Brief:
    def __init__(self):
        self.c = canvas.Canvas(
            str(ROOT / "Evidence.pdf"), pagesize=(W, H), pageCompression=1, invariant=1
        )
        self.c.setTitle("Reconstructing survey responses from random seeds")
        self.c.setSubject(
            "Scientific literature review experiment | Examples for further review | No claim of fraud"
        )
        self.c.setAuthor("")
        self.num = 0
        self.y = 0

    def box(self, x, t, w, h, fill):
        self.c.setFillColor(HexColor(fill))
        self.c.rect(x, H - t - h, w, h, fill=1, stroke=0)

    def line(self, t, x=M, x1=RIGHT, color=LINE, s=0.65):
        self.c.setStrokeColor(HexColor(color))
        self.c.setLineWidth(s)
        self.c.line(x, H - t, x1, H - t)

    def label(self, x, t, st, size=11, font="Text", color=INK, align="left", url=None):
        st = str(st)
        self.c.setFillColor(HexColor(color))
        self.c.setFont(font, size)
        w = fonts.stringWidth(st, font, size)
        x = x if align == "left" else x - w if align == "right" else x - w / 2
        if x + w > RIGHT + 0.6 or x < M - 0.6:
            print("width", self.num, x, round(x + w, 1), st[:55])
        self.c.drawString(x, H - t - size, st)
        if url:
            self.line(t + size + 2, x, x + w, color, 0.4)
            self.c.linkURL(
                url, (x, H - t - size - 4, x + w, H - t + 2), relative=0, thickness=0
            )
        return x + w

    def wrap(self, st, font, size, width):
        out = []
        row = ""
        for word in st.split():
            u = (row + " " + word).strip()
            if fonts.stringWidth(u, font, size) > width:
                if row:
                    out.append(row)
                row = word
            else:
                row = u
        if row:
            out.append(row)
        return out

    def para(
        self,
        st,
        sz=11.25,
        color=INK,
        space=10,
        font="Text",
        width=COL,
        x=M,
        leading=None,
    ):
        leading = leading or sz * 1.40
        for s in self.wrap(st, font, sz, width):
            self.label(x, self.y, s, sz, font, color)
            self.y += leading
        self.y += space

    def section(self, title, skip=2):
        self.y += skip
        self.label(M, self.y, title, 13.6, "Bold", INK)
        self.y += 22

    def title(self, caption, title, sub, bookmark):
        self.num += 1
        self.c.bookmarkPage(bookmark)
        self.c.addOutlineEntry(title.replace("\n", " "), bookmark)
        self.label(
            M,
            26,
            "EXPLORATORY REVIEW     /     NO CLAIM OF FRAUD OR MISCONDUCT",
            8.5,
            "Bold",
            TEAL,
        )
        self.label(
            RIGHT,
            26,
            "23 DEC 2026     •     " + f"{self.num:02d} / 15",
            8.5,
            "Bold",
            MUTE,
            "right",
        )
        self.line(44)
        self.label(M, 59, caption, 10, "Bold", RUST)
        self.y = 78
        for line in title.split("\n"):
            self.label(M, self.y, line, 25.8, "SerifB", INK)
            self.y += 31.5
        self.y += 8
        self.para(sub, 12.3, MUTE, space=14)

    def foot(self, src, tag):
        print("page", self.num, "body end", round(self.y))
        if self.y > 720:
            print("overflow", self.num, round(self.y - 720))
        self.line(729)
        x = M
        for label, link in src:
            url = CATALOG[link]["source"] if link in CATALOG else link
            x = self.label(x, 737, label, 9.2, "Bold", TEAL, url=url) + 17
        self.label(M, 756, tag, 8.5, "Code", MUTE)
        self.c.showPage()

    def note(self, title, body, warm=False):
        lines = self.wrap(body, "Text", 10.7, COL - 32)
        h = 36 + len(lines) * 14.8
        self.box(M, self.y, COL, h, SAND if warm else PALE)
        self.box(M, self.y, 3, h, RUST if warm else TEAL)
        self.label(M + 15, self.y + 9, title, 10.9, "Bold", RUST if warm else TEAL)
        for i, s in enumerate(lines):
            self.label(M + 15, self.y + 26 + i * 14.8, s, 10.7, "Text", INK)
        self.y += h + 13

    def table(self, header, data, pos, accent=None, sz=10.4, rh=24):
        t = self.y
        self.box(M, t, COL, rh, INK)
        for i, (word, x) in enumerate(zip(header, pos)):
            self.label(
                M + x,
                t + (rh - 9.2) / 2 - 1,
                word,
                9.2,
                "Bold",
                WHITE,
                "left" if i == 0 else "right",
            )
        t += rh
        for j, row in enumerate(data):
            if j % 2 == 0:
                self.box(M, t, COL, rh, SOFT)
            for i, (word, x) in enumerate(zip(row, pos)):
                col = TEAL if i == accent else INK
                self.label(
                    M + x,
                    t + (rh - sz) / 2 - 1,
                    word,
                    sz,
                    "Bold" if i == accent else "Text",
                    col,
                    "left" if i == 0 else "right",
                )
            t += rh
        self.line(t)
        self.y = t + 11

    def bars(self, values, desc):
        self.label(M, self.y, desc, 9.3, "Bold", MUTE)
        self.y += 19
        for label, ratio, color in values:
            self.label(M, self.y, label, 10.1, "Text", INK)
            self.box(M + 183, self.y + 3, 271, 8, SOFT)
            self.box(M + 183, self.y + 3, 271 * ratio, 8, color)
            self.label(
                RIGHT - 2,
                self.y - 1,
                f"{100 * ratio:.1f}%",
                10.4,
                "Bold",
                color,
                "right",
            )
            self.y += 19
        self.y += 8

    def start(self):
        self.title(
            "RESEARCH BRIEF     /     THREE EXAMPLES FOR FURTHER REVIEW",
            "Reconstructing survey responses\nfrom random seeds",
            "This is a truth-seeking experiment in reviewing the scientific literature. We selected these papers as examples and plan to review them further.",
            "home",
        )
        self.note(
            "We make no claim of fraud or research misconduct",
            "We do not claim that any of these papers is evidence of fraud of any kind. These checks show which numbers we can reproduce. They cannot establish why a file was prepared, who prepared it or anyone’s intent.",
        )
        cases = [
            (
                "01",
                "Advertising in Vietnam",
                "24,772 / 24,772",
                "Every varying cell in the cleaned file matches. The recipe needs no per-person inputs or category counts. It reproduces all 85 published entries checked.",
                "ads_paper",
                "ads_clean",
            ),
            (
                "02",
                "Impulsive buying in Vietnam",
                "Both versions exact",
                "Given category counts, short recipes reproduce 20,026 cells in the first file and 22,382 in the revision. One shuffle predicts the order of all 589 retained positions.",
                "buy_paper",
                "buy_new",
            ),
            (
                "03",
                "Rural teacher training in Colombia",
                "459 / 459 sessions",
                "Seed 11 gives all 2,880 baseline answers. Continuing the stream with four weekly repeat counts gives all 4,590 session fields. Post-test changes remain unresolved.",
                "teach_paper",
                "teach",
            ),
        ]
        for k, name, total, blurb, art, data in cases:
            self.line(self.y + 1)
            self.y += 10
            self.label(M, self.y + 1, k, 11, "Bold", TEAL)
            self.label(M + 29, self.y, name, 13.3, "Bold", INK)
            self.label(RIGHT, self.y + 1, total, 12, "Bold", TEAL, "right")
            self.y += 21
            self.para(blurb, 10.8, space=5, x=M + 29, width=COL - 29)
            self.label(
                M + 29, self.y, "Article", 9.5, "Bold", TEAL, url=CATALOG[art]["source"]
            )
            self.label(
                M + 78,
                self.y,
                "Repository",
                9.5,
                "Bold",
                TEAL,
                url=CATALOG[data]["source"],
            )
            self.y += 23
        self.note(
            "What remains open",
            "We developed the programs after examining the public files. A privacy-preserving reconstruction, a demonstration file or a workflow error could explain a match. The calculations cannot tell us whether the original study took place or whether anyone used AI.",
            True,
        )
        self.para(
            "The two consumer papers share a coauthor. We treat them as related examples. All searches were exploratory, and the examples cannot tell us how common these patterns are.",
            10.4,
            MUTE,
        )
        self.foot(
            [
                (
                    "Blacklight",
                    "https://blacklight.science/posts/papers-report-rng-data/",
                ),
                (
                    "Metascience Observatory",
                    "https://metascienceobservatory.org/scaling-forensic-metascience/findings",
                ),
            ],
            "Guide   /   02–10 cases     11 secondary leads     12 coding seeds     13–14 methods     15 review",
        )

    def advertising(self):
        self.title(
            "01     /     DATA IN BRIEF     •     10.1016/j.dib.2026.113060",
            "Two seeds reproduce 36 questions",
            "The paper describes a Google Forms survey of consumers in Vietnam. It reports 1,003 submissions, of which 563 passed consent, eligibility and quality checks.",
            "ads",
        )
        self.section("How the reconstruction works")
        self.para(
            "Seed 16 supplies six normal draws per row. A six-variable correlation matrix mixes those draws. Four questions per construct add question-specific noise. All 24 weights and all 15 correlations use two decimal places. Cutting scores at the 15th, 35th, 65th and 85th percentiles gives 13,512 exact matches."
        )
        self.para(
            "Every one of these questions has 85, 112, 169, 112 and 85 answers in categories 1 through 5. A fixed distribution could explain those counts. The row-by-row allocation is the stronger test."
        )
        self.para(
            "Seed 7 supplies three shared draws and 12 streams of question noise. Combining them with the six generated scale means and applying four common thresholds gives the remaining 6,756 answers exactly."
        )
        self.bars(
            [
                ("First 24 questions", 1, TEAL),
                ("Remove one-draw gaps", 0.4439757, MUTE),
                ("Best of 255 other seeds", 0.2277235, MUTE),
                ("Last 12 questions", 1, TEAL),
                ("Best of 255 other seeds", 0.2750148, MUTE),
            ],
            "Fraction of cells reproduced with the fitted rules held fixed",
        )
        self.section("The public files and the article agree")
        self.para(
            "All 563 distinct retained rows occur in order in the raw file after omitting the consent column. The standalone script gives every answer in both workbooks for those rows. Page 4 checks the 54 other rows that passed screening."
        )
        self.para(
            "The generated answers reproduce all 9 standardized Cronbach alpha coefficients in Table 3 and all 36 heterotrait–monotrait ratios in Table 4 to the printed three decimals. A third seed also recovers Table 2, as shown on the next page."
        )
        self.note(
            "Why an accidental deposit alone is a weak explanation",
            "That explanation has to account for the raw and cleaned files as well as the article’s numerical results. A synthetic release designed to preserve published statistics would require documentation. No such disclosure was located in the paper or repository materials.",
        )
        self.foot(
            [
                ("Article and tables", "ads_paper"),
                ("Raw and cleaned files, version 1", "ads_clean"),
                ("DOI", "https://doi.org/10.1016/j.dib.2026.113060"),
            ],
            "replay_advertising.py   /   results/ads_noise.csv   /   results/article_tables.csv",
        )

    def profiles(self):
        self.title(
            "01     /     THE SAME SURVEY     •     RAW DATA AND QUESTIONNAIRE",
            "Seed 42 recovers every profile field",
            "The first search missed these columns. The match starts after 32,796 uniform draws, equivalent at this seed to 25,898 standard normals. That is 46 normal draws per retained row.",
            "profiles",
        )
        self.section("Eight consecutive blocks of 563 draws")
        self.para(
            "Use NumPy RandomState(42), skip the stated draws, then use one uniform number per entry. Cut each block at the percentages below. This recovers every cell in the original order and reproduces all 40 Table 2 frequencies without supplying them as inputs."
        )
        self.table(
            ["Field", "First draw¹", "Cumulative cutoffs (%)", "Exact"],
            [
                ["Gender", "32,796", "46, 96, 98", "563 / 563"],
                ["Age group", "33,359", "24, 57, 77, 91", "563 / 563"],
                ["Education", "33,922", "18, 45, 85", "563 / 563"],
                ["Occupation", "34,485", "18, 52, 70, 81, 87", "563 / 563"],
                ["Main platform", "35,048", "32, 59, 77, 92", "563 / 563"],
                ["Endorser type", "35,611", "23, 56, 78, 93", "563 / 563"],
                ["Product category", "36,174", "20, 42, 62, 76, 92", "563 / 563"],
                ["Time on social media", "36,737", "7, 25, 59, 83", "563 / 563"],
            ],
            [9, 225, 400, 509],
            3,
            sz=10.1,
            rh=20,
        )
        self.para(
            "¹ Uniform draw index starting at zero. After fitting to the first 300 rows, 30 of 32 cutoffs are unique at whole percentages. Choosing the lower compatible value for the other two gives 2,104 of 2,104 on the rest. This is retrospective. The best of 255 other seeds with the same uniform skip gives 28.1%.",
            10.2,
            MUTE,
        )
        self.section("A separate discrepancy in the raw file")
        self.para(
            "The English questionnaire ends the survey after any failed screen. All 329 such rows have blank measurement questions but complete values for the eight fields in Part III. Even the 78 rows failing the ad-recall screen have a product category for the recalled ad."
        )
        self.para(
            "The 57 rows declining consent have blank later fields as expected. Both a workbook reader and an independent reading of the worksheet XML confirm the pattern."
        )
        self.note(
            "What could resolve this",
            "A different live form, a later merge or privacy replacements could explain the routing mismatch. A dated form and a record of export and recoding would distinguish these possibilities. This check alone does not establish the origin of the excluded rows.",
            True,
        )
        self.foot(
            [
                ("Article and Table 2", "ads_paper"),
                ("Data and questionnaire", "ads_raw"),
                ("English form", CATALOG["ads_items"]["url"]),
                ("Codebook", CATALOG["ads_codes"]["url"]),
            ],
            "audit_routing.py   /   results/ads_profiles.csv   /   results/ads_routing.csv",
        )

    def exclusions(self):
        self.title(
            "01     /     THE SAME SURVEY     •     REPRODUCING THE EXCLUSIONS",
            "A date seed predicts the exclusions",
            "The article reports collection from August through December 2025. Both workbooks record 19 March 2026 as their creation date. The digits of that date recover the reported quality exclusions.",
            "exclusions",
        )
        self.section("A check that fits on one line")
        self.para(
            "Keep the 617 qualified submissions in raw order. Find the 54 absent from the cleaned file by comparing all shared fields. Their zero-based positions are exactly the following Python sample."
        )
        self.box(M, self.y, COL, 31, SOFT)
        self.label(
            M + 13,
            self.y + 7,
            "sorted(random.Random(20260319).sample(range(617), 54))",
            11.4,
            "Code",
            TEAL,
        )
        self.y += 42
        self.para(
            "Testing every date in 2024–2026 gives at most 12 matches for any of the 1,095 other dates. Both neighboring dates give four. File properties can be edited. The date alone cannot establish when any response was collected."
        )
        self.section("The same seed also generates the apparent problems")
        self.para(
            "Continuing that Python stream shuffles four types of rows. NumPy RandomState with the same seed supplies integer draws for two types. The combined rules match all 1,944 positions."
        )
        self.table(
            ["Rule in the compatible reconstruction", "Rows", "Ratings", "Blanks"],
            [
                ["Repeat one category across all questions", "15", "540", "0"],
                ["Repeat a short pattern and redraw three positions", "13", "468", "0"],
                ["Draw all ratings and set six positions to 1 or 5", "13", "468", "0"],
                ["Draw all ratings and blank 14 to 22 positions", "13", "225", "243"],
            ],
            [9, 359, 438, 509],
            2,
            rh=21,
            sz=10.1,
        )
        self.para(
            "Separately, Python shuffle seed 99 recovers the qualified status of all 1,003 rows. Combining the rules gives all 21,969 ratings and 14,139 blank measurement cells in the raw file. Most blanks follow screening. The profile columns of excluded rows are outside this result.",
            10.7,
        )
        self.note(
            "Why this matters",
            "The repository specifically directs readers to the raw file to check exclusions. An undisclosed synthetic release could explain the patterns. The file by itself cannot document actual respondent behavior or establish who made it.",
            True,
        )
        self.foot(
            [
                ("Study methods", "ads_paper"),
                ("Repository instructions", "ads_raw"),
                ("Raw workbook", CATALOG["ads_raw"]["url"]),
            ],
            "replay_screening.py   /   audit_routing.py   /   results/ads_exclusions.csv",
        )

    def buying(self):
        self.title(
            "02     /     DATA IN BRIEF     •     10.1016/j.dib.2026.113080",
            "The revision changes every row",
            "The paper reports 589 retained respondents from 631 submissions. Its specifications point to version 1. Its data-availability links point to version 2.",
            "buy",
        )
        self.section("A comparison by column name")
        self.table(
            ["Check", "12 May 2026  /  V1", "8 July 2026  /  V2"],
            [
                ["Number of measurement questions", "27", "31"],
                ["Table 2 frequencies reproduced", "30 / 30", "30 / 30"],
                ["Table 3 standardized alpha", "0 / 7 comparable", "8 / 8"],
                [
                    "Table 4 discriminant-validity ratios",
                    "0 / 21 comparable",
                    "28 / 28",
                ],
            ],
            [9, 354, 509],
            2,
            rh=22,
        )
        self.para(
            "All 4,123 background cells keep their values and order. Four hedonic-motivation questions appear in version 2. Of 15,903 shared answers, 9,980 change. No complete 27-answer vector survives even if rows are reordered. Yet the largest shift in a shared item mean is only .00849."
        )
        self.para(
            "The original codebook already lists the four missing questions. Restoring columns alone would leave the other answers unchanged. The 541 distinct profiles cannot establish personal identity."
        )
        self.section("What the seeded model adds")
        self.para(
            "Using seed 123, five correlated factors, three further streams and question noise, ranking the scores within each question reconstructs 28 columns given their answer counts. Three buying questions fit exactly with interactions between fear of missing out and two other factors. The additive fit fails on all three."
        )
        self.para(
            "Three more questions fit by mixing with the other answers on their scale. Two also use seeds 11 and 22. These are precisely the three shared questions whose standard deviations changed by at least .02."
        )
        self.table(
            [
                "Scale and question",
                "Changed cells¹",
                "Alpha without mixing",
                "With mixing",
            ],
            [
                ["Social influence  /  SI2", "226", ".801", ".857"],
                ["Perceived social value  /  PSV3", "116", ".803", ".838"],
                ["Impulsive buying  /  IB4", "143", ".781", ".844"],
            ],
            [8, 276, 418, 510],
            3,
            sz=10,
            rh=21,
        )
        self.para(
            "¹ Counterfactual comparison within the revised file, preserving all observed answer counts. This shows how the fitted rule affects reliability. It cannot establish a motive or the original processing history.",
            10.2,
            MUTE,
        )
        self.foot(
            [
                ("Article and tables", "buy_paper"),
                ("Version 1", "buy_old"),
                ("Version 2", "buy_new"),
                (
                    "Repository comparison",
                    "https://data.mendeley.com/datasets/compare/9kb3djy4r5",
                ),
            ],
            "replay_buying.py   /   results/buy_versions.csv   /   results/buy_effects.csv",
        )

    def shuffle(self):
        self.title(
            "02     /     THE SAME SURVEY     •     HOW THE TWO VERSIONS CONNECT",
            "One shuffle explains the row order",
            "The first release has 589 rows and 27 questionnaire items. A search that ignores row order identified seed 100. A separate shuffle connects the measurements to the profile columns.",
            "shuffle",
        )
        self.section("An independently checkable prediction")
        self.para(
            "The first 20 items alone recover 572 of 589 positions using an assignment model. All 27 recover every position. Testing a seed-321 shuffle of 589 entries matched only 34, including a conspicuous run near the end. The paper’s reported 631 submissions suggested a second test."
        )
        self.box(M, self.y, COL, 44, SOFT)
        self.label(
            M + 13,
            self.y + 7,
            "p = np.random.RandomState(321).permutation(631)",
            11.2,
            "Code",
            TEAL,
        )
        self.label(M + 13, self.y + 22, "order = p[p < 589]", 11.2, "Code", TEAL)
        self.y += 54
        pools = {int(row["pool"]): int(row["positions"]) for row in rows("order_sizes")}
        assert pools[631] == 589 and pools[589] == 34
        labels = {
            589: "589 retained positions",
            630: "630",
            631: "631 reported submissions",
            632: "632",
        }
        self.table(
            ["Candidate pool size", "Correct positions", "Out of 589"],
            [
                [
                    title,
                    str(pools[s]),
                    "100%" if pools[s] == 589 else f"{pools[s] / 589:.1%}",
                ]
                for s, title in labels.items()
            ],
            [9, 367, 509],
            1,
            rh=22,
        )
        self.para(
            "Among pool sizes 589–1,588 only 631 worked exactly. At 631, the best of 999 alternative shuffle seeds matched five positions. The compatible rule sets aside the last 42 original indices. It says nothing about the content or even the existence of those 42 submissions.",
            10.7,
        )
        self.section("The same 4,123 profile cells survive the revision")
        self.para(
            "Start with the article’s seven sets of category counts. Make sorted lists of category codes. Use one RandomState(42) stream to permute each list in succession. Apply the order above. This gives all seven fields, entry for entry, in both versions."
        )
        self.para(
            "For version 1, seed 100 supplies four correlated factors, three additional streams and 27 streams of item noise. Ranking the fitted scores into the recorded counts and applying the same shuffle gives all 15,903 answers. Version 2 uses the separate recipe on page 5 in its existing order."
        )
        self.note(
            "What is fixed by the counts",
            "Counts determine the totals for each category. They leave open which rows receive which values. Neither recipe takes a stored row permutation or individual answers as input.",
        )
        self.foot(
            [
                ("Version 1", "buy_old"),
                ("Version 2", "buy_new"),
                ("Published tables", "buy_paper"),
            ],
            "replay_buying_original.py   /   fit_original.py   /   results/order_transfer.csv",
        )

    def teachers(self):
        self.title(
            "03     /     IJMECS     •     10.5815/ijmecs.2026.02.11",
            "A baseline from seed 11",
            "The article describes 120 teachers split into two cohorts. The repository identifies the material as de-identified data from a rural school implementation.",
            "teachers",
        )
        self.section("What the seed accounts for")
        self.para(
            "Two sets of 120 uniform draws reproduce the education and location categories. The next 120 integer draws reproduce the institution codes. Pseudonymization is a plausible explanation for some administrative fields."
        )
        self.para(
            "The same generator also supplies three factors per teacher, the weights and the individual question noise. Six shared constants and four common cutoffs generate all 2,880 baseline answers. The best of 255 alternative seeds matches 23.5%. The post-test changes have not been reconstructed."
        )
        self.section("A scoring issue that matters to readers")
        self.para(
            "The workbook reverses five items using 6 minus the raw score. All six baseline subscales have high internal consistency before reversal. After scoring, four fall below the paper’s stated .70 criterion. Three are negative."
        )
        self.table(
            ["Baseline subscale", "Reversed", "Raw alpha", "Scored alpha"],
            [
                ["S1   Digital literacy", "2", ".911", "−3.356"],
                ["S2   Technological self-efficacy", "1", ".915", ".030"],
                ["S3   Attitude toward AI", "1", ".902", "−.162"],
                ["S4   Use of intelligent tools", "0", ".916", ".916"],
                ["S5   Collaborative learning", "0", ".911", ".911"],
                ["S6   Ethics and privacy", "1", ".910", "−.157"],
            ],
            [9, 309, 405, 509],
            3,
            sz=10.3,
            rh=22,
        )
        self.para(
            "These are ordinary covariance-based Cronbach alpha coefficients. A negative value means the items tend to work against each other as a sum. The item wording and original scoring key are needed to decide which direction is substantively correct.",
            10.5,
            MUTE,
        )
        self.note(
            "A check requiring only the PDF",
            "Page 182 pairs Figure 7 with Table 3, both describing subscale correlations. They disagree on 11 of 15 pairs. For S3 and S4 the figure gives .29 and the table .16. The scored baseline reproduces all 15 figure values and only 4 table values.",
            True,
        )
        self.foot(
            [
                (
                    "Article PDF, pp. 181–185",
                    "https://www.mecs-press.org/ijmecs/ijmecs-v18-n2/IJMECS-V18-N2-11.pdf",
                ),
                ("Workbook", "teach"),
                (
                    "Publisher",
                    "https://www.mecs-press.org/ijmecs/ijmecs-v18-n2/v18n2-11.html",
                ),
            ],
            "replay_teacher.py   /   results/teacher_reliability.csv   /   results/teacher_correlations.csv",
        )

    def teacher_tests(self):
        self.title(
            "03     /     INDEPENDENT CHECKS",
            "Conflicting control-group results",
            "Page 181 describes a statistically significant shift in the control group. Page 185 says the change is nonsignificant. The deposited scores support the conclusion on page 185.",
            "tests",
        )
        self.table(
            ["Control group  /  paired Wilcoxon", "W", "Two-sided p"],
            [
                ["Page 181, results and Table 2 note", "821", ".006"],
                ["Page 185, conclusion", "531.5", ".216"],
                ["Subtract saved pre and post scores", "531.5", ".216"],
                ["Use the saved two-decimal change", "527.5", ".201"],
                ["Recompute integer totals from the items", "526", ".194"],
            ],
            [8, 371, 510],
            2,
            rh=22,
        )
        self.para(
            "Tied differences depend on numerical precision. None of the three workbook calculations gives a significant shift. With the saved pre and post scores, the two rank sums are 794.5 and 531.5, so switching rank-sum conventions alone does not produce 821."
        )
        self.para(
            "The main between-group contrast survives the check. Stored changes reproduce U = 2,753.5 and p below .001. The four sample standard deviations in Table 2 differ from the workbook. The experimental baseline SD is 13.77 in the file and 11.38 in print."
        )
        self.para(
            "Page 182 reports KMO .926 and Bartlett’s statistic 2,601.21. Baseline Pearson correlations give .933 and 2,667.01. Neither baseline nor post-test rank correlations reproduce the reported pair. The original analysis settings require verification.",
            10.6,
        )
        self.section("Can the published plots identify the plotted rows?")
        self.para(
            "Random horizontal jitter is a legitimate plotting aid. Resetting seed 7 reproduces horizontal offsets in Figures 4–6. Paired with workbook scores, all 360 predicted locations lie within 2.24 pixels of a matching-color pixel. Of those, 337 land on the color directly."
        )
        self.bars(
            [
                ("Workbook order", 1, TEAL),
                ("Best of 10,000 shuffles", 165 / 360, MUTE),
                ("Average shuffle", 129.0789 / 360, MUTE),
            ],
            "Locations with same-group color within 2.24 pixels",
        )
        self.para(
            "Each shuffle preserves the score pairs within each cohort and reassigns them to jitter positions. This is a pixel-support check. Occlusion, overplotting and calibration preclude a one-to-one marker claim. The jitter search was retrospective.",
            10.5,
            MUTE,
        )
        self.foot(
            [
                (
                    "Publisher PDF",
                    "https://www.mecs-press.org/ijmecs/ijmecs-v18-n2/IJMECS-V18-N2-11.pdf",
                ),
                ("Raw scores and scoring rules", "teach"),
            ],
            "audit_teacher.py   /   results/teacher_wilcoxon.csv   /   results/teacher_figure_checks.csv",
        )

    def teacher_usage(self):
        self.title(
            "03     /     THE SAME STUDY     •     SYSTEM USAGE",
            "One stream spans two data sources",
            "The paper uses platform activity to check teacher self-reports. The generator that reproduces every baseline response also reproduces the deposited session logs.",
            "sessions",
        )
        self.section("A continuous simulation")
        self.para(
            "Start with NumPy RandomState(11). Draw the administrative fields and the two survey groups. After each group consume another 96 uniforms and 1,440 normals. Continue without resetting the generator. The following 16 weeks then unfold in the order in the file."
        )
        self.table(
            ["Log entries", "Rule in the reconstruction", "Exact matches"],
            [
                ["Participant position", "Weekly sample and repeats", "459 / 459"],
                ["Session duration", "Lognormal, minimum five minutes", "459 / 459"],
                [
                    "Total, offline and online",
                    "Poisson, binomial and difference",
                    "1,377 / 1,377",
                ],
                ["Deferred and lost", "Two further binomial draws", "918 / 918"],
                [
                    "Upload latency",
                    "Lognormal if deferred, zero otherwise",
                    "459 / 459",
                ],
                ["Three module flags", "Independent uniform draws", "1,377 / 1,377"],
            ],
            [9, 373, 509],
            2,
            sz=10.2,
            rh=22,
        )
        self.para(
            "A normal draw gives the active count each week. Take a random subset of the 60 experimental positions. Supply four observed repeat counts, 4, 3, 9 and 2 in weeks 6, 9, 10 and 14. A multinomial draw allocates those repeats among the active users. No individual session value is an input."
        )
        self.section("What a shuffle alone would miss")
        self.para(
            "Relabeling participants could explain their positions. It would leave the measured durations, event counts and upload times unexplained. All 4,590 numerical and flag entries agree. Some entries are derived, including online events calculated by subtraction."
        )
        self.para(
            "For the first ten session slots each week, all ten fields match together in 160 of 160 slots. The best of 255 other seeds matches zero complete slots. Skipping one uniform draw before week one still matches nine. These are retrospective comparisons.",
            10.5,
            MUTE,
        )
        self.note(
            "Privacy remains a material alternative",
            "Section 3.6 says unaggregated logs were restricted to the team. The deposit describes aggregated logs. A synthetic expansion for release could preserve actual totals. The public session rows cannot independently corroborate behavior without a record of that transformation.",
            True,
        )
        self.foot(
            [("Paper, sections 3.3.3 and 3.6", "teach_paper"), ("Workbook", "teach")],
            "replay_usage.py   /   audit_usage.py   /   results/teacher_usage.json",
        )

    def weekly_checks(self):
        self.title(
            "03     /     THE SAME STUDY     •     FIGURES 8–10",
            "What the published charts show",
            "All 16 points in Figure 9 agree with session counts in the workbook. The published description on page 183 gives a different mean, spread and trend.",
            "weeks",
        )
        data = rows("teacher_weeks")
        assert len(data) == 16 and all(
            int(r["figure9"]) == int(r["sessions"]) for r in data
        )
        self.label(M, self.y, "Weekly sessions     /     459 total", 10.2, "Bold")
        self.box(M + 263, self.y + 3, 9, 9, TEAL)
        self.label(M + 278, self.y, "Active users", 9.8)
        self.box(M + 381, self.y + 3, 9, 9, RUST)
        self.label(M + 396, self.y, "Repeat sessions", 9.8)
        self.y += 25
        axis = self.y + 112
        for j, r in enumerate(data):
            x = M + COL * (j + 0.5) / 16
            total = int(r["sessions"])
            active = int(r["generated_active"])
            unit = 2.56
            self.box(x - 9, axis - unit * active, 18, unit * active, TEAL)
            if active < total:
                self.box(x - 9, axis - unit * total, 18, unit * (total - active), RUST)
            self.label(
                x, axis - unit * total - 15, str(total), 9.7, "Bold", INK, "center"
            )
            self.label(x, axis + 3, str(j + 1), 9.0, "Text", MUTE, "center")
        self.line(axis)
        self.y = axis + 17
        self.label(W / 2, self.y, "Week", 9.0, "Text", MUTE, "center")
        self.y += 23
        self.table(
            ["Weekly sessions", "Article text", "From Figure 9 and logs"],
            [
                ["Mean and sample SD", "28.9   /   3.1", "28.69   /   3.28"],
                ["Slope and two-sided p", "+.34   /   .41", "+.151   /   .413"],
                ["Kendall’s tau and p", ".09   /   .65", ".191   /   .316"],
            ],
            [9, 308, 509],
            2,
            sz=10.6,
            rh=23,
        )
        self.para(
            "The recomputed slope supports the paper’s conclusion of no clear linear trend. With ordinary least squares on weeks 1–16, a slope of .34 and sample SD of 3.1 would give p ≈ .038. Rounding within the stated precision cannot produce .41. Different weighting or a different test would need documentation."
        )
        self.section("Two percentages need a denominator")
        self.para(
            "The article reports 48.7% adaptive feedback and 35.4% analytics. No integer count out of 459 rounds to either percentage. There are 334 and 312 flagged sessions respectively, with multiple modules in 252 sessions. The toolkit figure of 15.9% does match 73 of 459."
        )
        self.section("Two other figures agree with the workbook")
        self.para(
            "All 24 Figure 8 eigenvalues are within one pixel of the baseline calculation. All 12 Figure 10 bar segments round to the subcode counts in the qualitative sheet. Matching the chart establishes correspondence only. The origins of the qualitative entries remain unresolved."
        )
        self.foot(
            [
                ("Publisher PDF, pp. 182–184", "teach_paper"),
                ("Usage and coding sheets", "teach"),
            ],
            "audit_usage.py   /   results/teacher_weeks.csv   /   results/teacher_themes.csv",
        )

    def secondary(self):
        self.title(
            "BOUNDARY CASES     /     TWO DEPOSIT LEADS AND ONE METHODS ERROR",
            "What stays outside the main cases",
            "A repository claim, a published analysis and the intent behind a file are separate questions. These checks illustrate where that distinction changes the result.",
            "secondary",
        )
        self.section("Manufacturing firms   /   Repository only")
        self.para(
            "A deposit describes surveys of 308 firms. A six-variable mixture with seed 2026 stood out. Contiguous noise blocks fit zero questions exactly. Allowing short gaps between the six scales gives 29 exact ordinal fits out of 29, covering 8,932 cells. The smallest question-level correlation with the inferred residual stream is .818."
        )
        self.para(
            "Fitting the thresholds and weights on 150 rows gives 4,395 correct answers out of 4,582 in the other 158 rows. This is a retrospective check. A corresponding published paper was not verified.",
            10.6,
            MUTE,
        )
        self.section("Student grades   /   Repository only")
        self.para(
            "One record describes a survey of 540 undergraduates. A weighted sum of the first three blocks from seed 42 orders the GPAs with just one discordant pair out of 35,903 unequal pairs on the second half after fitting on the first. With all rows used, the ordering is exact."
        )
        self.para(
            "This result requires the observed list of GPA values to recover the grades themselves. A later deposit repeats all 12,420 cells in the first 23 columns. It adds no independent participants to the check. The claimed companion article remains unverified.",
            10.6,
            MUTE,
        )
        self.section("Kidney classification   /   Test-set leakage")
        self.para(
            "The current dataset card declares synthetic data. The paper describes about 332 test observations, yet every confusion matrix totals 610. Oversampling the smaller class before a nonstratified 80/20 split reproduces its 297 negative and 313 positive cases with seed 42 and 32 other seeds among 0–999."
        )
        self.table(
            [
                "Demonstration at seed 42",
                "Test rows",
                "Seen negatives",
                "Lookup correct",
            ],
            [
                ["Oversample before split", "610", "297 / 297", "610 / 610"],
                ["Split first, stratified", "332", "0 / 27", "305 / 332"],
            ],
            [8, 275, 395, 510],
            2,
            sz=10,
            rh=22,
        )
        self.para(
            "The rule predicts negative for exact feature matches in training and positive otherwise. In the second row it simply predicts the majority class. The split demonstration uses the public file. It cannot identify the actual seed or replicate the trained classifiers.",
            10.5,
            MUTE,
        )
        self.foot(
            [
                ("Firms", "firms"),
                ("Student data", "students"),
                ("Later deposit", "students_later"),
                ("Kidney paper", "ckd_paper"),
                ("Dataset card", "ckd"),
            ],
            "secondary.py   /   results/secondary.json   /   results/ckd_matching_splits.csv",
        )

    def seeds(self):
        self.title(
            "CODING BEHAVIOR     /     398,167 ARCHIVED ANSWERS",
            "Which seed does AI code use?",
            "The answer depends on the API. Seed 42 often appears in machine-learning calls. For direct random-number generation, seed 0 leads in two of the three archives.",
            "seeds",
        )
        self.para(
            "These model-assisted archives cannot represent every coding assistant. NumPy’s default_rng() draws fresh entropy when no seed is supplied."
        )
        self.section("First literal seed per eligible answer and API family")
        self.table(
            ["Corpus", "API family", "Answers", "0", "42", "1"],
            [
                ["OpenCodeInstruct", "direct RNG", "59", "24", "27", "5"],
                ["CodeExercise", "direct RNG", "58", "45", "5", "5"],
                ["Package instruct", "direct RNG", "965", "503", "347", "53"],
                ["OpenCodeInstruct", "random_state", "170", "18", "150", "1"],
                ["CodeExercise", "random_state", "115", "14", "100", "1"],
                ["Package instruct", "random_state", "1,681", "463", "973", "97"],
            ],
            [8, 233, 310, 374, 444, 509],
            4,
            rh=23,
        )
        self.para(
            "The answer counts include other seeds. The same answer can contribute to both API families. The direct family includes random.seed and selected NumPy seed, RandomState and default_rng calls. The other family is an integer random_state keyword.",
            10.4,
            MUTE,
        )
        self.section("A useful distinction for screening")
        self.para(
            "Seed 42 appears in both consumer studies’ profile fields. It would miss both measurement grids. The search also needed different generators, long skips and a shuffle. No seed identifies who wrote the code."
        )
        self.para(
            "The archives include 200,000 OpenCodeInstruct answers from two shards, 27,224 CodeExercise answers and 170,943 package-instruction answers. Prompts mentioning seeds, random state, reproducibility or determinism were excluded. The parser counted integer literals from Python syntax without executing any answer."
        )
        self.note(
            "Interpretation",
            "Most answers have no eligible call. Aliases, dynamically assigned seeds and unparsable blocks may be missed. Templating and subject mix can move the percentages. Excluding prompts that contain 42 changes only one of the six counts for 42.",
        )
        self.foot(
            [
                (
                    "OpenCodeInstruct",
                    "https://huggingface.co/datasets/nvidia/OpenCodeInstruct",
                ),
                (
                    "CodeExercise",
                    "https://huggingface.co/datasets/codefuse-ai/CodeExercise-Python-27k",
                ),
                (
                    "Package instruct",
                    "https://huggingface.co/datasets/OpenCoder-LLM/opc-sft-stage2",
                ),
                (
                    "NumPy",
                    "https://numpy.org/doc/stable/reference/random/generator.html",
                ),
                ("Kaggle study", "https://arxiv.org/abs/2607.13077"),
            ],
            "measure_seeds.py   /   results/seed_rates.csv   /   results/seeds.csv",
        )

    def scope(self):
        self.title(
            "METHOD     /     DETECTION AND FALSIFICATION",
            "How a weak signal became a replay",
            "The exploratory screen covered 713 public file candidates. One workbook could not be parsed. Selection favored survey data and accessible spreadsheets, so no prevalence estimate follows.",
            "detect",
        )
        self.section("1    Look for combinations of draws")
        self.para(
            "A question can depend on a mixture of factors. For each seed, reshape the candidate stream into several draws per row. Project each question on those draws. Average the fraction of variance explained across questions. This tolerates negative loadings and different mixtures."
        )
        self.para(
            "In the advertising case, six draws per row from seed 16 explain 67.6% of the variance in questions 1–8 and 65.5% in 9–24. After removing the shared part, the 24 strongest question-specific matches begin at 5,067 + 564 × j, counting j from zero. Each column contains only 563 answers. That single skipped draw is consequential."
        )
        self.section("2    Require a concrete reconstruction")
        self.para(
            "Fit ordered thresholds on linear combinations of the draws. Compare candidate covariance matrices, grouped weights and residual order. Then generate complete integer answers with fixed recipes. Compare their bytes to the files and independently recalculate the article statistics."
        )
        self.table(
            [
                "Refit on the first 300 rows",
                "Correct elsewhere",
                "Most frequent answer",
            ],
            [
                ["Advertising, first 24", "6,198 / 6,312", "1,885 / 6,312"],
                ["Advertising, last 12¹", "3,086 / 3,156", "829 / 3,156"],
                ["Impulsive buying, linear only", "8,368 / 8,959", "4,853 / 8,959"],
            ],
            [8, 337, 509],
            1,
            rh=22,
        )
        self.para(
            "¹ Inputs to the second stage are the predicted answers from the first stage. The layout search used full files. These split checks are retrospective and cannot serve as prospective validation.",
            10.3,
            MUTE,
        )
        self.section("3    Try to break the match")
        self.para(
            "Twelve wrong seeds and a shuffle fit no question exactly on the 300 fitting rows. Fifteen planted tests recovered all 180 offsets under sign changes, reversed rows, clipping, ranking and nonlinear transformations. Whole-row shuffles defeated this direct search. The next page tests another approach."
        )
        self.note(
            "What the controls tell us",
            "Even a one-draw shift breaks the exact match. The controls measure sensitivity to alignment. They do not give a false-positive rate for the literature search.",
        )
        self.foot(
            [
                (
                    "Prior survey reconstruction",
                    "https://metascienceobservatory.org/scaling-forensic-metascience/findings/papers/10.3389--fpsyg.2026.1796279",
                ),
                (
                    "Prior detector",
                    "https://github.com/The-Metascience-Observatory/metascience-observatory-rng-detector",
                ),
                (
                    "R generator",
                    "https://stat.ethz.ch/R-manual/R-devel/library/base/html/Random.html",
                ),
            ],
            "structure.py   /   derive.py   /   checks.py   /   validate_search.py",
        )

    def contrasts(self):
        self.title(
            "METHOD     /     SEARCHING AFTER A ROW SHUFFLE",
            "What survives a shuffle?",
            "A common permutation of the rows preserves correlations between questions. That fact lets us search for the seed before trying to put any rows back in order.",
            "contrasts",
        )
        self.section("Compare differences between questions")
        self.para(
            "Standardize the questions. Take orthogonal differences within each scale using Helmert contrasts. This reduces the contribution from a shared factor. The small correlations across different scales preserve a pattern from question-specific noise."
        )
        self.para(
            "For each candidate, transform the proposed normal draws in the same way. Compare their cross-scale covariances with the observed pattern using a correlation. Both releases ranked the matching seed and block offset first among 12,800 candidates."
        )
        self.table(
            ["Search", "Fitted seed", "Score", "Best rival"],
            [
                ["Version 1, first 20 questions", "100", ".598", ".398"],
                ["Version 1, all 27", "100", ".564", ".345"],
                ["Version 2, all 31", "123", ".397", ".266"],
                ["Version 2, randomly reordered", "123", ".397", ".266"],
            ],
            [9, 312, 403, 509],
            2,
            rh=22,
        )
        self.section("Test the order on other questions")
        self.para(
            "Use category frequencies to estimate score intervals. Assign generated rows to observed rows by minimizing incompatibility across scales. With the first 20 items of version 1 used in assignment, the remaining two scales correlate .702 and .737 with the matched noise after subtracting row means within scales. The search itself was retrospective."
        )
        self.section("A failure that changed the search")
        self.para(
            "On shuffled simulations the first method identified 47 of 48 consecutive streams. It missed all 48 with a one-draw gap between questions. Allowing gaps of zero, one or two recovered 94 of 96 fresh tests. Scrambled advertising data also picked the correct seed and gap out of 38,400 candidates."
        )
        self.note(
            "Scores are leads",
            "Removing the true seed still gave a score as high as .565 in the initial simulations. A high rank alone cannot support a finding. The stronger evidence is exact generation, a separate ordering rule and independently checked article results.",
            True,
        )
        self.foot(
            [
                ("First release", "buy_old"),
                ("Revised release", "buy_new"),
                ("Advertising", "ads_clean"),
            ],
            "row_order.py   /   validate_order.py   /   results/order_search.csv   /   results/order_expanded.csv",
        )

    def review(self):
        self.title(
            "REVIEW PLAN     /     OPEN QUESTIONS",
            "What would clarify these results?",
            "These examples remain under review. Records of data collection, analysis and preparation of the public files would help distinguish the explanations below.",
            "review",
        )
        self.section("First separate the following possibilities")
        self.para(
            "An anonymized release may involve synthetic replacements to protect participants. A public reconstruction could also be calibrated to published tables. Either would predict a documented transformation, a separate source dataset or an explicit distinction between observed and public values."
        )
        self.para(
            "An accidental demonstration upload predicts that the real analysis will generally give different numbers. It is less persuasive when the same generated answers populate retained raw rows and reproduce many published statistics. Version changes and inconsistent tables could still arise from a production error."
        )
        self.section("Evidence to seek through an authorized review")
        self.para(
            "1. A dated form and independent, privacy-preserving verification of the source export. For the advertising study, check whether the 54 exclusion patterns were present before preparation of the workbooks. No participant identities are needed."
        )
        self.para(
            "2. The code and version history that connect the original collection, quality exclusions, anonymization and analysis. For the buying study, reconcile the four added questions and changed answers."
        )
        self.para(
            "3. The original analysis outputs, scoring keys and any manuscript corrections. Ask which files generated Tables 3–4 in the consumer studies and which results are authoritative on pages 181, 182 and 185 of the teacher paper."
        )
        self.note(
            "Prior work and priority",
            "The Blacklight export contained 500 rows and the Metascience Observatory export 419. Searches by identifiers and title fragments found no match to the three primary cases. Prior work already covers seeded survey reconstruction. Unindexed reports, recent comments or private investigations may exist.",
        )
        self.section("Reproduce locally")
        self.para(
            "Run the six replay scripts without data files to regenerate fingerprints. To compare against the deposited workbooks, run uv run --locked verify.py from the verification package. It contains aggregate checks and code. Raw survey files are excluded.",
            10.8,
        )
        self.foot(
            [
                (
                    "Blacklight list",
                    "https://blacklight.science/posts/papers-report-rng-data/data/seeded_in_paper.csv",
                ),
                (
                    "Observatory list",
                    "https://metascienceobservatory.org/scaling-forensic-metascience/findings/projects/europepmc-rng/csv",
                ),
                (
                    "Related commentary",
                    "https://moreisdifferent.blog/p/detecting-random-number-generator",
                ),
            ],
            "README.md   /   METHODS.md   /   sources.json   /   results/list_check.json",
        )

    def render(self):
        self.start()
        self.advertising()
        self.profiles()
        self.exclusions()
        self.buying()
        self.shuffle()
        self.teachers()
        self.teacher_tests()
        self.teacher_usage()
        self.weekly_checks()
        self.secondary()
        self.seeds()
        self.scope()
        self.contrasts()
        self.review()
        self.c.save()


if __name__ == "__main__":
    Brief().render()
