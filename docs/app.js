(() => {
  "use strict";
  const {name, repository, studies} = deskData;
  const main = document.querySelector("#main");
  const status = document.querySelector("#announce");
  const fields = [...new Set(studies.map(study => study.field))];
  const external = `<svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true"><path d="M3 13 13 3M4 3h9v9"/></svg>`;
  const arrow = `<svg viewBox="0 0 22 18" width="22" height="18" aria-hidden="true"><path d="M2 9h17m-7-7 7 7-7 7"/></svg>`;
  const linkIcon = `<svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true"><path d="m8 12 4-4m-1.6 6.6-2 2a3.5 3.5 0 0 1-5-5l3-3a3.5 3.5 0 0 1 4.3-.55m-1.1-2.65 2-2a3.5 3.5 0 0 1 5 5l-3 3a3.5 3.5 0 0 1-4.3.55"/></svg>`;
  let lastStudy;
  let lastIndex = "#studies";
  const copyTimeout = new WeakMap();
  const source = path => repository + "/blob/main/" + path;
  const fileLink = (label, path) => `<a href="${source(path)}">${label} ${external}</a>`;
  const studyURL = study => "#study/" + study.id;
  const studyCount = count => count + (count === 1 ? " study" : " studies");

  document.querySelectorAll("[data-brand]").forEach(element => element.textContent = name);
  document.querySelector("#skip").addEventListener("click", event => {
    event.preventDefault();
    main.focus();
    main.scrollIntoView();
  });

  function card(study) {
    return `<article class="card ${study.figure.kind}">
      <div class="card-meta">${study.field} <span>·</span> ${study.year}</div>
      <h3><a href="${studyURL(study)}">${study.title}</a></h3>
      <figure class="preview">
        <figcaption>${study.figure.title}</figcaption>
        ${charts.plot(study.figure)}
      </figure>
      <p>${study.summary}</p>
      <div class="card-action" aria-hidden="true">Explore study ${arrow}</div>
    </article>`;
  }

  function index(params) {
    main.innerHTML = `<section class="hero" aria-labelledby="intro">
      <h1 id="intro">Can we reproduce <em>the numbers?</em></h1>
      <div class="lead">
        <p>We test whether short programs can recreate values in public research files. Then we compare those values with what the papers report.</p>
        <a class="action" href="#methods">How the checks work ${arrow}</a>
      </div>
    </section>
    <section aria-labelledby="index-title">
      <div class="toolbar">
        <h2 id="index-title">Study index <span id="count"></span></h2>
        <search>
          <label class="search-box">
            <span class="sr">Search studies by topic, title or DOI</span>
            <svg viewBox="0 0 20 20" width="20" height="20" aria-hidden="true">
              <circle cx="8.5" cy="8.5" r="6.2"/><path d="m13 13 5 5"/>
            </svg>
            <input type="search" placeholder="Search by topic, title or DOI" autocomplete="off" name="q" maxlength="180">
          </label>
          <label class="filter">
            <span class="sr">Filter by field</span>
            <select name="field">
              <option value="">All fields</option>
              ${fields.map(field => `<option>${field}</option>`).join("")}
            </select>
          </label>
        </search>
      </div>
      <div id="study-list" class="cards"></div>
      <div id="empty" hidden>
        <h3>No matching studies</h3>
        <p>Try another search term or include all fields.</p>
        <button type="button" class="button" id="reset">Clear search and filters</button>
      </div>
    </section>
    <aside class="reading">
      <h2>Reading the results</h2>
      <p>We developed these programs after examining the public files. An exact match shows one way to produce the numbers. It cannot tell us who prepared a file, why, or how the original research was conducted.</p>
      <p>We selected these examples during exploration. The two consumer papers share a coauthor. This collection cannot tell us how common these patterns are.</p>
    </aside>`;

    const input = main.querySelector("input");
    const select = main.querySelector("select");
    const count = document.querySelector("#count");
    const cards = document.querySelector("#study-list");
    const empty = document.querySelector("#empty");
    input.value = (params.get("q") || "").slice(0, input.maxLength);
    select.value = fields.includes(params.get("field")) ? params.get("field") : "";
    const records = studies.map(study => ({
      study,
      text: [study.title, study.field, study.year, study.journal, study.paper, study.doi,
        study.keywords, study.article, study.deposits.flat().join(" "), study.summary,
        study.observed, study.replay, study.comparison].join(" ").toLowerCase()
    }));

    function filter(sync = true) {
      const terms = input.value.trim().toLowerCase().replace(/^https?:\/\/doi\.org\//, "").split(/\s+/);
      const results = records.filter(({study, text}) =>
        (!select.value || study.field === select.value) && terms.every(term => text.includes(term)));
      count.textContent = results.length === studies.length ? results.length : results.length + " / " + studies.length;
      cards.innerHTML = results.map(record => card(record.study)).join("");
      empty.hidden = results.length > 0;
      const query = new URLSearchParams();
      if (input.value.trim()) query.set("q", input.value);
      if (select.value) query.set("field", select.value);
      lastIndex = "#studies" + (query.size ? "?" + query : "");
      if (sync) {
        status.textContent = studyCount(results.length) + " found";
        history.replaceState(null, "", lastIndex);
      }
    }

    input.addEventListener("input", () => filter());
    select.addEventListener("change", () => filter());
    document.querySelector("#reset").addEventListener("click", () => {
      input.value = "";
      select.value = "";
      filter();
      input.focus();
    });
    filter(false);
  }

  function backRow(href = lastIndex, label = "Study index") {
    return `<div class="back-row">
      <a href="${href}" class="back">${arrow} ${label}</a>
      <button type="button" data-copy="url">${linkIcon} <span>Copy link</span></button>
    </div>`;
  }

  function commandText(scripts) {
    return scripts.map(script => "uv run --locked " + script).join("\n");
  }

  function commands(scripts) {
    return `<div class="commands">
      <pre><code>${commandText(scripts)}</code></pre>
      <button type="button" data-copy="code"><span>Copy</span><span class="sr"> commands</span></button>
    </div>`;
  }

  function detail(study, params) {
    const figure = study.figure;
    main.innerHTML = `<article class="detail ${figure.kind}">
      ${backRow()}
      <div class="headline">
        <div class="card-meta">${study.field} <span>·</span> ${study.year}</div>
        <h1>${study.title}</h1>
        <p>${study.question}</p>
      </div>
      <div class="columns">
        <div class="evidence">
          ${charts.explorer(figure)}
          <div class="figure-source">${fileLink("View figure data (CSV)", figure.file)}</div>
          <section class="paper">
            <h2>Original study</h2>
            <a href="${study.article}" class="paper-title">${study.paper} ${external}</a>
            <p>${study.journal} · ${study.year}</p>
            <a class="doi" href="https://doi.org/${study.doi}">${study.doi}</a>
            <div class="links">
              ${study.deposits.map(([label, id]) =>
                `<a href="https://data.mendeley.com/datasets/${id}">${label} ${external}</a>`).join("")}
            </div>
          </section>
        </div>
        <div class="review prose">
          <h2>What the files show</h2>
          <p>${study.observed}</p>
          <h2>What we could reproduce</h2>
          <p>${study.replay}</p>
          <h2>Comparison with the paper</h2>
          <p>${study.comparison}</p>
          <h2>${study.test}</h2>
          <p>${study.control}</p>
          <div class="alternative">
            <h2>Alternative explanations</h2>
            <p>${study.alternative}</p>
            <h2>What would help resolve this?</h2>
            <p>${study.next}</p>
          </div>
          <p class="note">We fitted these programs after inspecting the files. A match cannot establish the original workflow or anyone’s intent. <a href="#methods">Read the limitations</a>.</p>
        </div>
      </div>
      <div class="columns reproduction">
        <section>
          <h2>Evidence files</h2>
          <div class="links">
            ${study.evidence.map(pair => fileLink(...pair)).join("")}
            ${study.programs.map(file => fileLink(file, file)).join("")}
          </div>
        </section>
        <section class="prose">
          <h2>Reproduce this check</h2>
          <p>In a local copy of the <a href="${repository}">repository</a>, use uv to run these programs without downloading the workbooks. They print aggregate counts and fingerprints of the generated values.</p>
          ${commands(study.programs)}
          <p>To compare against the public source files, follow the <a href="${repository}#quick-verification">verification steps</a>. The complete analysis includes separate checks of the paper.</p>
          <div class="more">
            ${fileLink("Detailed methods", "METHODS.md#" + study.methods)}
            <a href="${repository}#full-replication">Full reproduction ${external}</a>
          </div>
        </section>
      </div>
      <div class="next">
        <a href="#corrections">Suggest a correction</a>
        <a href="${lastIndex}" class="action">Browse studies ${arrow}</a>
      </div>
    </article>`;
    charts.bind(figure, params.get("view"), selection => {
      const query = new URLSearchParams({view: selection});
      history.replaceState(null, "", studyURL(study) + "?" + query);
    });
  }

  function tools() {
    const entries = [
      ["moments", "Sample size", "Which counts fit the table?",
        "Enter a mean and standard deviation for each question. Add skewness and kurtosis to narrow the search.", "Check item summaries"],
      ["components", "Principal components", "How much variation is enough?",
        "Compare a reported percentage with three lower bounds and see what happens when two components rotate.", "Explore component bounds"],
      ["pairing", "Data versions", "Can two tables use the same rows?",
        "Choose scores from two versions of a file. Test every possible combination against six reported statistics.", "Compare four rows"],
      ["controls", "Regression", "How large can one category be?",
        "Use 24 fitted predictions to check a proposed category count. See how rounding changes the limit.", "Check category counts"],
      ["mediation", "Mediation", "Does the mediated share fit?",
        "Use four signed t statistics to check the reported paths and the percentage attributed to a mediator.", "Check a mediated share"],
      ["score", "Score bands", "Can this score reach the reported AUC?",
        "Edit counts for five yes or no questions. See how the score bands constrain the area under the ROC curve.", "Check score bands"],
      ["histogram", "Random draws", "Could these draws yield this histogram?",
        "See which shifts, scales and rounding rules can reproduce a chart. Try a reversed sequence or a near miss.", "Compare histograms"]
    ];
    main.innerHTML = `${backRow()}
      <div class="headline">
        <h1>Interactive tools</h1>
        <p>Try a statistical check with invented numbers. Each tool runs in your browser and works offline.</p>
      </div>
      <section class="tool-list" aria-label="Statistical tools">
        ${entries.map(([id, label, title, text, action], i) => `<article>
          <div class="card-meta">0${i+1} · ${label}</div>
          <div><h2>${title}</h2><p>${text}</p></div>
          <a class="action" href="#${id}">${action} ${arrow}</a>
        </article>`).join("")}
      </section>
      <div class="next"><a href="#methods">How the checks work</a><a href="#corrections">Suggest a correction</a></div>`;
  }

  function itemExample() {
    main.innerHTML = `
      <div class="back-row"><a class="back" href="#tools">${arrow} All tools</a></div>
      <div class="headline">
        <div class="card-meta">Tools · Synthetic examples</div>
        <h1>Which sample sizes fit?</h1>
          <p>When answers are whole numbers, even rounded statistics can narrow down how many people answered each question.</p>
      </div>
      <div id="item-demo"></div>
      <div class="columns guide">
        <section class="prose">
          <h2>What counts as a fit?</h2>
          <p>Each item must have a possible set of whole-number frequencies across its score levels. Those frequencies must add up to the sample size and reproduce every supplied statistic within its rounding interval. A common count can work with different frequencies for each question.</p>
          <p>Use individual, unweighted questions on one scale of consecutive integers. The calculation assumes a positive standard deviation. Weights, averages of multiple questions, imputed values and transformations may break these assumptions.</p>
            <p>Keep the number of decimal places you see in the table. With the default rounding rule, 0.860 covers 0.8595 through 0.8605. Typing 0.86 widens the interval to 0.855 through 0.865.</p>
          <h2>What can change the answer?</h2>
          <p>Check for skipped questions, different groups, reversed signs, lost trailing zeros and the software’s definitions of skewness and kurtosis. A table may show the number enrolled even when fewer people answered an item.</p>
          <p>Even a single match applies only to the range and assumptions checked. It cannot identify people, link their answers across questions, prove the actual sample size or establish intent.</p>
        </section>
        <aside class="reference">
          <h2>Reproduce the four-item example</h2>
          <p>In a local copy of the <a href="${repository}">repository</a>, run the original example and tests.</p>
          ${commands(["item_moments.py item_example.csv --n 200 --search 4 500", "python -m unittest test_item_moments"])}
          <p>The command-line checker requires all four statistics. This page can also leave skewness or kurtosis unspecified.</p>
            <p>The browser checks up to 2,000 counts at a time, from 4 to 1,000,000. Slow searches stop with an incomplete result.</p>
          <div class="links">
            ${fileLink("Calculation and assumptions", "ITEMS.md")}
            ${fileLink("Example table (CSV)", "item_example.csv")}
            ${fileLink("Python checker", "item_moments.py")}
            ${fileLink("Control examples", "test_item_moments.py")}
          </div>
        </aside>
      </div>`;
    itemTool.mount(main.querySelector("#item-demo"));
  }

  function controlExample(params) {
    const state = controlTool.settings(params);
    const steps = () => [controlTool.command(state), "python -m unittest test_control_margins"];
    main.innerHTML = `
      ${backRow("#tools", "All tools")}
      <div class="headline ct-headline">
        <div class="card-meta">Tools · Synthetic example</div>
        <h1>How large can one category be?</h1>
        <p>Can we check counts without the category labels? Try using just the scores and fitted predictions from 24 invented rows.</p>
      </div>
      <section id="control-demo" aria-label="Category count experiment"></section>
      <div class="columns guide">
        <section class="prose">
          <h2>Why is there a limit?</h2>
          <p>Subtract the score’s contribution from each fitted prediction. The amount left over is the <strong>offset</strong> for that combination of categories. Rounding gives each row a small interval of possible offsets.</p>
          <p>Hold one category of B fixed. A has only two levels, so those rows can share at most two offsets. A vertical line through an interval marks a possible offset for that row. Even if two intervals only touch at one endpoint, a line there can cover both.</p>
          <p>We try every way to place the lines at interval ends and count each row once. This finds the largest number the lines can cover. It allows rounding errors to vary separately for every row, so the real limit could be lower.</p>
          <h2>When does this check apply?</h2>
          <p>Use ordinary unweighted linear regression with an intercept, one set of complete rows, standardized fitted values and the unadjusted R². All continuous terms must be included at full precision, with the same slopes in every category. The categories can interact with one another.</p>
          <p>Check the analysis sample, additional categories, missing values, recoding and masking before interpreting a discrepancy. A count within the limit remains unresolved. This check cannot verify every count together, identify who belongs to a group or establish intent.</p>
        </section>
        <aside class="reference">
          <h2>Reproduce these settings</h2>
          <p>In a local copy of the <a href="${repository}">repository</a>, run the example and tests. The first command follows both proposed counts and the prediction allowance.</p>
          ${commands(steps())}
          <div class="links">
            ${fileLink("Calculation and assumptions", "CONTROLS.md")}
            ${fileLink("Invented rows (CSV)", "control_example.csv")}
            ${fileLink("Python checker", "control_margins.py")}
            ${fileLink("Test cases", "test_control_margins.py")}
          </div>
        </aside>
      </div>`;
    controlTool.mount(main.querySelector("#control-demo"), state, query => {
      main.querySelector(".commands code").textContent = commandText(steps());
      history.replaceState(null, "", "#controls?" + query);
    });
  }

  function mediationExample(params) {
    main.innerHTML = `
      ${backRow("#tools", "All tools")}
      <div class="headline md-headline">
        <div class="card-meta">Tools · Synthetic example</div>
        <h1>Does the mediated share fit?</h1>
        <p>Suppose 26.7% of the link between X and Y runs through M. Can four rounded <i>t</i> statistics support that percentage?</p>
      </div>
      <section id="mediation-demo" aria-label="Mediation check"></section>
      <div class="columns guide">
        <section class="prose">
          <h2>Why do the paths have to agree?</h2>
          <p>In simple linear mediation, the total coefficient for X equals its direct coefficient plus the indirect effect through M. Each <i>t</i> statistic uses its own standard error. The square roots below put the terms on a common scale so we can compare them.</p>
          <p class="md-formula">C√(d + B²) = D√(d + 1 + A²) + AB</p>
          <p>The left side comes from the total path. The right side adds the direct and indirect terms. Divide AB by the left side and multiply by 100 to get the mediated percentage. When the paths have opposite signs, that percentage can be negative or exceed 100%.</p>
          <h2>What could explain a mismatch?</h2>
          <p>Check signs, decimal places, missing rows, controls and residual degrees of freedom. The ranges allow the same statistic to take different values in different terms. Overlap passes a necessary check and leaves the model unresolved. A discrepancy calls for review and cannot establish intent.</p>
        </section>
        <aside class="reference">
          <h2>When can I use this?</h2>
          <p>Use ordinary least squares with one mediator, an intercept, identical rows and controls, and conventional regression standard errors. Use the full model’s residual degrees of freedom <i>d</i> for Y on X and M, including the controls. With no other controls, <i>d</i> is the sample size minus three.</p>
          <p>Different checks are needed for bootstrap, robust or clustered standard errors, weights, multilevel or logistic regression, interactions and multiple mediators. A numerical fit cannot establish causality.</p>
          <div class="links">${fileLink("Calculation and assumptions", "MEDIATION.md")}</div>
        </aside>
      </div>`;
    mediationTool.mount(main.querySelector("#mediation-demo"), params, query => {
      main.querySelector("[data-copy]").disabled = query === null;
      history.replaceState(null, "", "#mediation" + (query ? "?" + query : ""));
    });
  }

  function histogramExample() {
    main.innerHTML = `
      <div class="back-row"><a class="back" href="#tools">${arrow} All tools</a></div>
      <div class="headline md-headline">
        <div class="card-meta">Tools · Synthetic example</div>
        <h1>Could these draws yield this histogram?</h1>
        <p>Try shifting and scaling one set of numbers to reproduce a chart. Check every possible scale at once, including reversed draws and different ways to round.</p>
      </div>
      <section id="binned-demo" aria-label="Histogram calculator"></section>
      <div class="columns guide">
        <section class="prose">
          <h2>Why look at running totals?</h2>
          <p>In the original example, five observations fall below the first cut and nine below the second. For increasing values, the fifth smallest draw must land below 1 and the sixth must reach at least 1. Each cut puts a limit on the shift and scale.</p>
          <p>The smallest gap is the least possible value of the largest absolute difference in these totals across all cuts. A gap of zero reproduces all the bars. The program checks both directions unless you choose one.</p>
          <h2>Try a boundary case</h2>
          <p>Choose <strong>Exact tie</strong>. Values 0.5, 1.5 and 2.5 round to 0, 2 and 2 under ties to even. Change the rounding to <strong>Nearest, ties up</strong>. Now no shift and scale can reproduce the same histogram.</p>
        </section>
        <aside class="reference">
          <h2>What does a fit mean?</h2>
          <p>A match shows one way to make the chart. Binning discards order and many distinct inputs can fit. Testing many candidates increases the chance of a match. Neither a fit nor a miss establishes the origin of observations or anyone’s intent.</p>
          <p>The command-line version can generate seeded draws or fit several charts with one shared transformation.</p>
          <div class="links">${fileLink("Derivation and examples", "BINNED_DRAWS.md")}${fileLink("Python source", "binned_draws.py")}</div>
        </aside>
      </div>`;
    binnedTool.mount(main.querySelector("#binned-demo"));
  }

  function scoreExample(params) {
    main.innerHTML = `
      ${backRow("#tools", "All tools")}
      <div class="headline md-headline">
        <div class="card-meta">Tools · Synthetic example</div>
        <h1>Can this score reach the reported AUC?</h1>
        <p>Each yes adds one point. How well could five questions separate cases from controls if we know only the score bands and a limit on each answer count?</p>
      </div>
      <section id="score-demo" aria-label="Score band calculator"></section>
      <div class="columns guide">
        <section class="prose">
          <h2>Why do the item limits matter?</h2>
          <p>Anyone in the top band needs at least four yes answers on four different questions. Even if there are plenty of yes answers overall, a shortage on particular questions can rule out the whole table. Try the last example above.</p>
          <h2>How high could the area go?</h2>
          <p>Compare each case with each control. A higher case score earns a point, a tie earns half a point and a lower score earns zero. The average is the empirical area under the ROC curve, or AUC.</p>
          <p>Start everyone at the bottom of their band. Raise cases by one point where possible, starting in the band with the most controls. Each increase breaks all ties within that band in favor of one case. To find the lower endpoint, raise controls instead.</p>
        </section>
        <aside class="reference">
          <h2>When can I use this?</h2>
          <p>Check that the area uses these same records and an unweighted count of yes answers, with higher scores favoring cases. Adjusted estimates, other samples and continuous predictions can give different answers.</p>
          <p>The limits allow any smaller item count. Passing the check leaves open whether a specific area is attainable. A discrepancy calls for checking the definitions and the underlying tables. It cannot establish intent.</p>
          <div class="links">${fileLink("Proof and other table sizes", "SCORE_BANDS.md")}</div>
        </aside>
      </div>`;
    scoreTool.mount(main.querySelector("#score-demo"), params, query => {
      main.querySelector("[data-copy]").disabled = query === null;
      history.replaceState(null, "", "#score" + (query ? "?" + query : ""));
    });
  }

  function methods() {
    main.innerHTML = `${backRow()}
      <div class="headline">
        <h1>How the checks work</h1>
        <p>We ask what a short program can reproduce, which published numbers agree, and what remains unknown.</p>
      </div>
      <div class="columns guide">
        <section class="prose">
          <h2>Reconstruct the file</h2>
          <p>A seed sets the starting point for a sequence of computer-generated numbers. With the same generator and steps, a program can repeat that sequence. We look for sequences that fit patterns in a public file and build a program to reproduce the values in their recorded order.</p>
          <p>The inputs matter. The buying checks use observed counts for each answer category. The teacher log check uses the weeks and counts of repeat sessions. The advertising program reproduces the cleaned file without using category totals.</p>
          <h2>Check the paper separately</h2>
          <p>We compare reconstructed values with specific tables and figures. For the consumer surveys, we recalculate standardized alpha, a measure of consistency among questions, and ratios comparing different scales. We count matches to the precision the authors printed.</p>
          <p>For the teacher study we compare correlations, positions in charts and weekly totals. Agreement connects a public file to the reported numbers. A public reconstruction designed to preserve the results could also agree.</p>
          <h2>Which sample sizes fit the item summaries?</h2>
          <p>On a scale of whole numbers, each question’s scores must add up to an integer. Rounded means, standard deviations and the shape of each distribution constrain how many answers are possible.</p>
          <p><a class="action" href="#moments">Check item summaries ${arrow}</a></p>
          <h2>Can one category hold that many rows?</h2>
          <p>Even when a regression file omits category labels, its fitted predictions can limit how many rows share one category. Change the proposed count and the rounding allowance in a small example.</p>
          <p><a class="action" href="#controls">Check category counts ${arrow}</a></p>
          <h2>Can a score separate two groups this well?</h2>
          <p>Score bands determine which pairs are already in order. The number of yes answers available on each question limits how many ties within a band can be broken.</p>
          <p><a class="action" href="#score">Check score bands ${arrow}</a></p>
          <h2>Can a sequence of draws reproduce the bars?</h2>
          <p>Each cut in a histogram restricts the possible shifts and scales. Combine those limits to check an entire chart.</p>
          <p><a class="action" href="#histogram">Compare histograms ${arrow}</a></p>
          <h2>Does the mediated share fit?</h2>
          <p>In simple linear mediation, the total path combines a direct link and an indirect one through a mediator. See how four rounded <i>t</i> statistics constrain the share attributed to that indirect path.</p>
          <p><a class="action" href="#mediation">Check a mediated share ${arrow}</a></p>
          <h2>Can two tables come from the same rows?</h2>
          <p>Different drafts can use different copies of a file. With just four invented rows, you can test every possible mixture of two versions and see which printed numbers agree.</p>
          <p><a class="action" href="#pairing">Try the four-row example ${arrow}</a></p>
          <h2>How much variation can one component explain?</h2>
          <p>A survey summary can put a lower bound on the first principal component. Explore how the analysis method changes that bound, then see what happens when you rotate two components.</p>
          <p><a class="action" href="#components">Explore component bounds and rotation ${arrow}</a></p>
          <h2>Test other explanations</h2>
          <p>We try different seeds, shift where a sequence starts, and shuffle whole rows to preserve relationships between questions. These checks help identify which steps matter. They do not give a probability that any particular explanation is true.</p>
          <div class="alternative">
            <h2>Limits of this review</h2>
            <p>We chose files and fitted programs after inspecting the data. Our search favored small, accessible tables. The two consumer studies share a coauthor. These examples cannot establish how frequently such patterns occur.</p>
            <p>Other programs could give the same values. Privacy protection, demonstration files and version differences are possible explanations. No calculation here establishes who prepared a release, whether a survey took place or anyone’s intent.</p>
          </div>
        </section>
        <aside class="reference">
          <h2>Run the checks</h2>
          <p>With <a href="https://docs.astral.sh/uv/">uv</a> installed, open a local copy of the <a href="${repository}">repository</a> and run the verifier.</p>
          ${commands(["verify.py"])}
          <p>It retrieves seven public files if needed, verifies their fingerprints and compares the programs with the workbooks. It also checks the consumer papers’ tables. Keep the local data cache private.</p>
          <p>After download, reuse those files offline.</p>
          ${commands(["verify.py --offline"])}
          <div class="links">
            <a href="${repository}#full-replication">Full reproduction ${external}</a>
            ${fileLink("Research brief (PDF)", "Evidence.pdf")}
            ${fileLink("Methods and limitations", "METHODS.md")}
            ${fileLink("Source manifest", "sources.json")}
            <a href="${repository}#evidence-tables">Evidence tables ${external}</a>
          </div>
        </aside>
      </div>`;
  }

  function pairExample() {
    main.innerHTML = `
      <div class="back-row"><a class="back" href="#methods">← Methods</a></div>
      <div class="headline">
        <div class="card-meta">Methods · Synthetic example</div>
        <h1>Can the same rows explain both tables?</h1>
        <p>One table reports four group means. Another reports an overall mean and standard deviation. All the scores here are invented. Can you match all six numbers at once?</p>
      </div>
      <section id="pair-demo" aria-label="Compare two versions of four rows"></section>
      <div class="columns guide">
        <section class="prose"><h2>What a disagreement tells us</h2>
          <p>The exercise assumes the same rows appear in both tables and each score comes from one of two files. A later correction, different groups, survey weights or a third version could change the answer. A conflict gives us a question to check with the analysis history.</p>
        </section>
        <aside class="reference">
          <h2>Run the comparison</h2>
          ${commands(["paired_scores.py"])}
          <div class="links">${fileLink("Calculation and limits", "PAIRING.md")}${fileLink("Source code", "paired_scores.py")}</div>
        </aside>
      </div>`;
    pairing.mount(main.querySelector("#pair-demo"));
  }

  function componentExample(params) {
    const steps = units => [
      "component_bound.py component_example.json" + (units === 1 ? " --units 1" : ""),
      "python -m unittest test_component_bound"
    ];
    const state = components.settings(params);
    main.innerHTML = `
      ${backRow("#methods", "Methods")}
      <div class="headline">
        <div class="card-meta">Methods · Synthetic examples</div>
        <h1>How small can the first component be?</h1>
        <p>The first principal component combines survey questions into one score that captures as much variation as possible. Could it explain just 39%? Even without the individual answers, a summary table can help us check.</p>
      </div>
      <div id="component-demo"></div>
      <div class="columns guide">
        <section class="prose">
          <h2>When does the check apply?</h2>
          <p>Use separate groups of questions with no overlap. Each scale must be a sum or average of its items. The raw Cronbach’s alpha and Pearson correlations between scores must use the same cases, coding and weights as the component analysis.</p>
          <p>Check whether the analysis changed the diagonal of the item correlation matrix or rotated the loadings. Here, every percentage uses the total number of standardized items as its denominator, even if some scales are missing from the summary.</p>
          <p>A conflict is a reason to check those choices. An open result means the lower bound alone cannot decide. This calculation cannot measure common-method bias or tell us anyone’s intent.</p>
        </section>
        <aside class="reference">
          <h2>Reproduce the examples</h2>
          <p>Run these commands from a local copy of the <a href="${repository}">repository</a>. The first follows the selected rounding allowance. The tests include the rotation example.</p>
          ${commands(steps(state.units))}
          <div class="links">
            ${fileLink("Derivation and assumptions", "COMPONENTS.md")}
            ${fileLink("Synthetic inputs (JSON)", "component_example.json")}
            ${fileLink("Bound calculation", "component_bound.py")}
            ${fileLink("Test cases", "test_component_bound.py")}
          </div>
        </aside>
      </div>`;
    components.mount(main.querySelector("#component-demo"), state, (query, units) => {
      main.querySelector(".commands code").textContent = commandText(steps(units));
      history.replaceState(null, "", "#components?" + query);
    });
  }

  function corrections() {
    main.innerHTML = `${backRow()}
      <div class="headline">
        <h1>Corrections</h1>
        <p>We welcome corrections and alternative explanations supported by public sources or reproducible calculations.</p>
      </div>
      <div class="columns guide">
        <section class="prose">
          <h2>Make the correction easy to check</h2>
          <ol>
            <li>Identify the study and the exact statement, figure or calculation you are addressing.</li>
            <li>Link to a public source. Include the release version, table or page where possible.</li>
            <li>Explain the proposed change and how someone else can verify it. Use aggregate results for numerical examples.</li>
          </ol>
          <h2>Protect privacy</h2>
          <p>GitHub issues are public. Use public sources only. Leave out personal details, participant information, row-level data, private correspondence and unpublished files. Please keep the discussion focused on the evidence.</p>
        </section>
        <aside class="reference">
          <h2>Send a correction</h2>
          <p>Review the existing issues first. If the point is new, you can open a public issue on GitHub. A GitHub account is required to post.</p>
          <a href="${repository}/issues" class="button">View GitHub issues ${external}</a>
          <div class="links">
            <a href="${repository}/issues/new">Open a new issue ${external}</a>
            <a href="${repository}/commits/main/">Repository history ${external}</a>
          </div>
        </aside>
      </div>`;
  }

  async function copy(button) {
    const label = button.querySelector("span");
    const previous = button.dataset.copy === "url" ? "Copy link" : "Copy";
    const value = button.dataset.copy === "url" ? location.href : button.parentElement.querySelector("code").textContent;
    try {
      await navigator.clipboard.writeText(value);
      label.textContent = "Copied";
      status.textContent = button.dataset.copy === "url" ? "Link copied." : "Commands copied.";
      clearTimeout(copyTimeout.get(button));
      copyTimeout.set(button, setTimeout(() => {label.textContent = previous;}, 2000));
    } catch {
      window.prompt("Copy this text", value);
    }
  }

  function render(first = false) {
    const [path, query] = location.hash.slice(1).split("?");
    const study = studies.find(record => studyURL(record) === "#" + path);
    const isIndex = !path || path === "studies";
    const previous = lastStudy;
    lastStudy = study;
    status.textContent = "";
    if (isIndex) index(new URLSearchParams(query));
    else if (study) detail(study, new URLSearchParams(query));
    else if (path === "tools") tools();
    else if (path === "moments") itemExample();
    else if (path === "controls") controlExample(new URLSearchParams(query));
    else if (path === "mediation") mediationExample(new URLSearchParams(query));
    else if (path === "score") scoreExample(new URLSearchParams(query));
    else if (path === "histogram") histogramExample();
    else if (path === "methods") methods();
    else if (path === "pairing") pairExample();
    else if (path === "components") componentExample(new URLSearchParams(query));
    else if (path === "corrections") corrections();
    else main.innerHTML = `<div class="headline"><h1>Page unavailable</h1><p><a href="#studies">Browse all studies</a></p></div>`;

    document.title = (isIndex ? "Study index" : main.querySelector("h1").textContent) + " · " + name;
    const example = path === "pairing" || path === "components";
    const tool = path === "moments" || path === "controls" || path === "mediation" || path === "score" || path === "histogram";
    const selected = study || isIndex ? "#studies" : example ? "#methods" : tool ? "#tools" : "#" + path;
    document.querySelectorAll(".top nav a").forEach(link => {
      if (link.hash === selected) link.setAttribute("aria-current", study || example || tool ? "true" : "page");
      else link.removeAttribute("aria-current");
    });
    if (first) return;
    const returning = isIndex && previous && main.querySelector(`a[href="${studyURL(previous)}"]`);
    if (returning) {
      returning.focus({preventScroll: true});
      returning.closest("article").scrollIntoView({block: "nearest"});
    } else {
      window.scrollTo(0, 0);
      main.focus({preventScroll: true});
    }
  }

  main.addEventListener("click", event => {
    const button = event.target.closest("[data-copy]");
    if (button) copy(button);
  });
  history.scrollRestoration = "manual";
  window.addEventListener("hashchange", () => render());
  render(true);
})();
