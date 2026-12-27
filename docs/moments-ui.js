/* Browser controls for moments.js. Entered summaries stay in this page. */
const itemTool = (() => {
  "use strict";
  const fields = ["Mean", "SD", "Skewness", "Kurtosis"];
  const stages = {
    mean: ["mean", "No whole-number total on this scale fits the mean."],
    sd: ["SD", "No allowed total and sum of squares pass the SD check with positive variance."],
    third: ["sum of cubes", "No sum of cubes passed the scale and third-moment checks."],
    fourth: ["kurtosis", "No sum of fourth powers passed the kurtosis and scale checks."],
    counts: ["frequencies", "No nonnegative whole-number frequencies give the surviving sums."],
    fit: ["Fits", "At least one set of whole-number frequencies fits the supplied statistics."]
  };
  const item = i => i < 26 ? String.fromCharCode(65+i) : String(i+1);
  const quantity = (count, singular) => count + " " + singular + (count === 1 ? "" : "s");
  const wait = () => new Promise(resolve => setTimeout(resolve, 0));

  function controls() {
    return `
      <form autocomplete="off" novalidate>
        <div class="item-presets">
          <label for="item-example">Synthetic example</label>
          <select id="item-example">${moments.examples.map((e,i) => `<option value="${i}">${e.name}</option>`).join("")}</select>
          <button type="button" id="item-reset">Reset</button>
          <p id="item-note"></p>
        </div>
        <button type="button" id="item-jump" class="item-jump" aria-controls="item-results">See results ↓</button>
        <div class="item-settings">
          <label><span>Sample size <i>N</i></span><input type="text" id="item-n" inputmode="numeric" required></label>
          <label>Lowest score<input type="text" id="item-low" required></label>
          <label>Highest score<input type="text" id="item-high" required></label>
        </div>
        <p class="item-hint">Use 2 to 7 consecutive integer levels and at least 4 answers.</p>
        <div class="item-heading"><h2>Item summaries</h2>
          <button type="button" id="item-clear">Clear table</button></div>
        <p class="item-hint">Mean and standard deviation (SD) are required. Leave either shape statistic blank to skip it. Keep trailing zeros.</p>
        <div class="item-grid item-head" aria-hidden="true"><span>Item</span>${fields.map(x => `<span>${x}</span>`).join("")}</div>
        <div id="item-rows"></div>
        <button type="button" id="item-add">+ Add item</button>
        <div class="item-search">
          <label class="item-tick"><input type="checkbox" id="item-scan">Also search a range</label>
          <div id="item-window">
            <label>From<input id="item-from" type="text" inputmode="numeric" required></label>
            <label>To<input id="item-to" type="text" inputmode="numeric" required></label>
          </div>
        </div>
        <details class="item-options">
          <summary>Rounding and analysis settings</summary>
          <label>Standard deviation
            <select id="item-divisor">
              <option value="sample">Sample · divide by N − 1</option>
              <option value="population">Population · divide by N</option>
            </select>
          </label>
          <label>Skewness and kurtosis
            <select id="item-shape">
              <option value="adjusted">Bias adjusted</option>
              <option value="moment">Unadjusted moments</option>
              <option value="rescaled">Rescaled by sample SD</option>
            </select>
          </label>
          <label>Kurtosis definition
            <select id="item-kurt">
              <option value="excess">Excess kurtosis</option>
              <option value="raw">Raw · add 3 to excess</option>
            </select>
          </label>
          <label>Allowance on each side
            <select id="item-units">
              <option value="0.5">Half a last digit</option>
              <option value="1">One full last digit</option>
              <option value="0">Exact values only</option>
            </select>
          </label>
          <label class="item-tick"><input type="checkbox" id="item-ends">Require both end scores on every item</label>
          <p class="item-hint">Only require endpoints when each item’s observed minimum and maximum are known.</p>
        </details>
        <p class="sr" id="item-error" role="alert"></p>
        <div class="item-actions"><button type="submit" class="button">Check counts</button>
          <button type="button" id="item-stop" hidden>Stop</button>
          <span>Runs locally. Entries stay in this tab.</span>
        </div>
      </form>
      <section class="item-output" aria-label="Results" tabindex="-1">
        <p class="sr" role="status" aria-atomic="true" id="item-status"></p>
        <div id="item-results"></div>
        <button type="button" id="item-edit" class="item-jump">Back to inputs ↑</button>
      </section>`;
  }

  function rowElement(values) {
    const group = document.createElement("div");
    group.className = "item-grid item-row";
    group.setAttribute("role", "group");
    group.innerHTML = `<strong aria-hidden="true"></strong>
      ${fields.map((name,j) => `<label><span>${name}</span>
        <input type="text" spellcheck="false" ${j<2 ? "required" : 'placeholder="—"'}></label>`).join("")}
      <button type="button" class="item-remove"><span aria-hidden="true">×</span></button>`;
    group.querySelectorAll("input").forEach((field,i) => { field.value = values[i] || ""; });
    return group;
  }

  function labels(groups) {
    groups.forEach((group,i) => {
      group.setAttribute("aria-label", "Item " + item(i));
      group.querySelector("strong").textContent = item(i);
      group.querySelectorAll("input").forEach((field,j) => {
        field.setAttribute("aria-label", "Item " + item(i) + " " + fields[j]);
      });
      const remove = group.querySelector(".item-remove");
      remove.setAttribute("aria-label", "Remove item " + item(i));
      remove.disabled = groups.length === 1;
    });
  }

  function read(form) {
    const field = id => form.querySelector("#item-" + id);
    function invalid(input, message) {
      input.setAttribute("aria-invalid", "true");
      input.setAttribute("aria-describedby", "item-error");
      throw new Error(message);
    }
    function integer(id, name, min = 4) {
      const input = field(id);
      const text = input.value.trim().replaceAll("−", "-");
      const value = Number(text);
      if (!/^[+-]?\d+$/.test(text) || value < min || value > moments.maxN) {
        invalid(input, name + " must be an integer from " + (min === 4 ? "4" : "−1,000,000") + " to 1,000,000.");
      }
      return value;
    }
    const n = integer("n", "The sample size");
    const low = integer("low", "The lowest score", -moments.maxN);
    const high = integer("high", "The highest score", -moments.maxN);
    if (high-low < 1 || high-low > 6) invalid(field("high"), "Use 2 to 7 consecutive scores, with the highest greater than the lowest.");
    const scan = field("scan").checked;
    const start = scan ? integer("from", "The start of the range") : n;
    const end = scan ? integer("to", "The end of the range") : n;
    if (end < start) invalid(field("to"), "The end of the range must be at least the starting count.");
    if (end - start >= 2000) invalid(field("to"), "Search up to 2,000 counts at a time. Reduce the range or check one count.");
    const options = {
      low, high, units: +field("units").value, ends: field("ends").checked,
      shape: field("shape").value, sampleSD: field("divisor").value === "sample", raw: field("kurt").value === "raw"
    };
    const rows = [...form.querySelectorAll(".item-row")].map((group,i) => {
      const inputs = [...group.querySelectorAll("input")];
      const values = inputs.map((input,j) => {
        const v = input.value.trim();
        if (j >= 2 && !v) return "";
        let pair;
        try { pair = moments.rounded(v, options.units); }
        catch (e) { invalid(input, "Item " + item(i) + " " + fields[j] + " is invalid. " + e.message); }
        if (j === 1 && pair.hi <= 0n) invalid(input, "Item " + item(i) + " needs an SD interval that includes positive values.");
        return v;
      });
      return moments.intervals(values, options.units);
    });
    return {n, rows, start, end, options, scan};
  }

  function ranges(counts) {
    const groups = [];
    for (let i = 0; i < counts.length; i++) {
      const a = counts[i];
      while (counts[i+1] === counts[i]+1) i++;
      groups.push(a === counts[i] ? String(a) : a + "–" + counts[i]);
    }
    if (!groups.length) return "None";
    if (groups.length <= 7) return groups.join(", ");
    return `<details><summary>${quantity(counts.length,"count")}</summary><p>${groups.join(", ")}</p></details>`;
  }

  function inspect(container, rows, checks, n) {
    function show(i) {
      const r = rows[i], x = checks[i];
      const total = BigInt(x.tMin) > BigInt(x.tMax) ? "No integer" : x.tMin === x.tMax ? x.tMin : x.tMin + " to " + x.tMax;
      container.querySelector(".item-math").innerHTML = `<dl>
        ${r.map((pair,j) => `<div><dt>${fields[j]}</dt><dd>${moments.endpoints(pair)}</dd></div>`).join("")}
        <div><dt>Total from mean</dt><dd>${total}</dd></div></dl>
        <p>Multiplying the mean interval by ${n} gives the possible integer totals before applying the scale limits. ${stages[x.stage][1]}</p>`;
    }
    container.innerHTML = `<summary>Inspect a calculation</summary>
      <label>Intervals at N = ${n}
        <select>${rows.map((_,i)=>`<option value="${i}">Item ${item(i)}</option>`).join("")}</select>
      </label>
      <div class="item-math" aria-live="polite" aria-atomic="true"></div>
      <p>Rounding includes ties. A blank field puts no limit on that statistic. A smaller rounding allowance can remove matches.</p>
      <p>After checking the total, the calculator tests integer sums of squares, cubes and fourth powers. It then checks whether possible counts at the allowed levels can produce those sums.</p>`;
    container.querySelector("select").addEventListener("change", event => show(+event.target.value));
    show(0);
  }

  function report(target, model, checks, hits, common, incomplete) {
    const {n, rows, options: o, scan, start, end} = model;
    const fits = checks.filter(x=>x.fits).length;
    const headline = rows.length === 1 ? (fits ? "Item fits N = " : "No fit at N = ") + n :
      fits + " of " + rows.length + " items fit N = " + n;
    const stageName = (stage, i) => stage === "third" && rows[i][2] ? "skewness" : stages[stage][0];
    const window = start + " to " + end;
    const summary = !scan ? "" : incomplete ? "Search incomplete." :
      common.length === 1 ? "Only " + common[0] + " fits every item from " + window + "." :
      common.length === 0 ? "No shared count from " + window + "." :
      common.length + (rows.length === 1 ? " possible" : " shared") + " counts from " + window + ".";
    const convention = {adjusted:"adjusted", moment:"unadjusted", rescaled:"rescaled"}[o.shape];
    const allowance = {"0":"exact", "0.5":"± half a digit", "1":"± one digit"}[o.units];
    const resultTable = `<table class="item-fits">
      <caption class="sr">Fit at the selected sample size${scan && !incomplete ? " and possible counts in the range" : ""}</caption>
      <thead><tr><th scope="col">Item</th><th scope="col">At ${n}</th>${scan && !incomplete ? "<th scope=\"col\">Fits in range</th>" : ""}</tr></thead>
      <tbody>${checks.map((r,i) => `<tr>
        <th scope="row">${item(i)}</th>
        <td class="${r.fits ? "item-pass" : "item-fail"}">${r.fits ? "Fits" : "Stops at " + stageName(r.stage, i)}</td>
        ${scan && !incomplete ? `<td>${ranges(hits[i])}</td>` : ""}
      </tr>`).join("")}</tbody></table>`;
    target.innerHTML = `<div class="card-meta">Sample size check</div>
      <h2>${headline}</h2>
      ${scan && !incomplete ? `<div class="item-shared">
        <h3>${rows.length === 1 ? "Possible" : "Shared"} counts from ${window}</h3>
        <div class="item-common">
          <div class="${common.length === 1 ? "item-single" : ""}">${ranges(common)}</div>
          ${common.length && !common.includes(n) ? `<button type="button" class="button" data-try="${common[0]}">Check ${common[0]}</button>` : ""}
        </div>
        <p>${common.length === 0 ? "No count in this range fits the table under these assumptions." :
          common.length === 1 ? "Only this count fits the table in the selected range." :
          "More than one count fits. The summaries leave the sample size open."}</p>
      </div>` : ""}
      ${incomplete ? '<p class="item-warning">The range search reached the browser’s work limit. No range conclusion is available. Try a narrower range or check one count.</p>' : ""}
      ${resultTable}
      ${fits < rows.length ? '<p class="item-hint">A stop marks the first check that eliminated all remaining possibilities. It does not identify the source of a discrepancy.</p>' : ""}
      <p class="item-hint">Scale ${o.low} to ${o.high}${o.ends ? " with both endpoints observed" : ""} · ${o.sampleSD ? "sample" : "population"} SD · ${convention} shape statistics · ${o.raw ? "raw" : "excess"} kurtosis · ${allowance}</p>
      <details class="item-audit"></details>`;
    inspect(target.querySelector(".item-audit"), rows, checks, n);
    return headline + ". " + summary;
  }

  function mount(container) {
    container.innerHTML = controls();
    const form = container.querySelector("form");
    const groups = container.querySelector("#item-rows");
    const find = id => container.querySelector("#item-" + id);
    const result = find("results"), status = find("status");
    const pane = container.querySelector(".item-output");
    const submit = form.querySelector("[type=submit]");
    let revision = 0;
    function showResults() {
      pane.focus({preventScroll: true});
      pane.scrollIntoView({block: "start"});
    }
    find("jump").addEventListener("click", showResults);
    find("edit").addEventListener("click", () => {
      find("n").focus({preventScroll: true});
      form.scrollIntoView({block: "start"});
    });
    function loading(on) {
      submit.disabled = on;
      find("stop").hidden = !on;
      pane.setAttribute("aria-busy", String(on));
    }
    function message(text) {
      result.textContent = text;
      status.textContent = text;
    }
    function clearError() {
      find("error").textContent = "";
      form.querySelector(".item-validation")?.remove();
      form.querySelectorAll("[aria-invalid]").forEach(input => {
        input.removeAttribute("aria-invalid");
        input.removeAttribute("aria-describedby");
      });
    }
    function changed() {
      revision++;
      loading(false);
      clearError();
      find("note").textContent = "Custom table. Reset to restore the selected example.";
      if (!result.classList.contains("item-stale")) message("Inputs changed. Check counts to update the result.");
      result.classList.add("item-stale");
    }
    function searchSetting() {
      const scan = find("scan").checked;
      find("window").hidden = !scan;
      find("from").disabled = find("to").disabled = !scan;
    }

    async function calculate(focus = false) {
      const current = ++revision;
      const cancelled = () => revision !== current || !container.isConnected;
      clearError();
      result.classList.remove("item-stale");
      let model;
      try { model = read(form); }
      catch (e) {
        const input = form.querySelector("[aria-invalid]");
        if (!input) throw e;
        find("error").textContent = e.message;
        // Keep the live alert in place and put the same guidance beside the field.
        const hint = document.createElement("p");
        hint.className = "item-validation";
        hint.setAttribute("aria-hidden", "true");
        hint.textContent = e.message;
        const group = input.closest(".item-row,.item-settings,.item-search");
        if (group.classList.contains("item-row")) group.append(hint);
        else group.after(hint);
        input.focus({preventScroll: true});
        input.scrollIntoView({block: "center"});
        message("Check the highlighted input.");
        return;
      }
      loading(true);
      const {rows, options, n, start, end, scan} = model;
      const checks = [], hits = rows.map(()=>[]), common = [];
      const started = performance.now();
      let frame = started, incomplete = false;
      // A single hard count and a wide search both have explicit safety limits.
      const budget = {remaining: 4000000, expired: () => performance.now()-started > 3000 || performance.now()-frame > 220};
      try {
        for (const row of rows) checks.push(moments.audit(row, n, options, budget));
        for (let candidate = start; scan && candidate <= end; candidate++) {
          if (performance.now() - frame > 18) {
            result.textContent = "Checking counts from " + start + " to " + end + "…";
            await wait();
            if (cancelled()) return;
            frame = performance.now();
          }
          let all = true;
          for (const [i,row] of rows.entries()) {
            const x = candidate === n ? checks[i] : moments.audit(row, candidate, options, budget);
            if (x.fits) hits[i].push(candidate);
            else all = false;
          }
          if (all) common.push(candidate);
        }
      } catch (e) {
        loading(false);
        if (!(e instanceof moments.WorkLimit)) throw e;
        if (checks.length !== rows.length) {
          message("This count exceeded the browser’s work limit. No conclusion is available. Check the printed precision or use the Python checker for a complete row.");
          if (focus) showResults();
          return;
        }
        incomplete = true;
      }
      if (cancelled()) return;
      loading(false);
      status.textContent = report(result, model, checks, hits, common, incomplete);
      if (focus) showResults();
    }

    function preset() {
      const ex = moments.examples[+find("example").value];
      for (const [name, value] of Object.entries({n: ex.n, low: ex.low, high: ex.high, from: 4, to: ex.to,
        units: 0.5, shape: "adjusted", divisor: "sample", kurt: "excess"})) find(name).value = value;
      find("scan").checked = true;
      find("ends").checked = false;
      searchSetting();
      find("note").textContent = ex.note;
      groups.replaceChildren(...ex.rows.map(rowElement));
      labels([...groups.children]);
      calculate();
    }
    form.addEventListener("submit", event => { event.preventDefault(); calculate(true); });
    form.addEventListener("input", changed);
    find("scan").addEventListener("change", searchSetting);
    find("example").addEventListener("change", preset);
    find("reset").addEventListener("click", preset);
    find("stop").addEventListener("click", () => {
      changed();
      message("Stopped. No conclusion is available for this run.");
      submit.focus();
    });
    function addRow(clear) {
      changed();
      if (clear) groups.replaceChildren();
      const row = rowElement([]);
      groups.append(row);
      labels([...groups.children]);
      row.querySelector("input").focus();
    }
    find("add").addEventListener("click", () => addRow(false));
    find("clear").addEventListener("click", () => addRow(true));
    groups.addEventListener("click", event => {
      const button = event.target.closest(".item-remove");
      if (!button || groups.children.length < 2) return;
      changed();
      const group = button.closest(".item-row");
      const next = group.nextElementSibling || group.previousElementSibling;
      group.remove();
      labels([...groups.children]);
      next.querySelector("input").focus();
    });
    result.addEventListener("click", event => {
      const button = event.target.closest("[data-try]");
      if (button) { find("n").value = button.dataset.try; calculate(true); }
    });
    preset();
  }
  return {mount};
})();
