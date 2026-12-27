/* Two synthetic examples. This page runs from a local file, with no server. */
const components = (() => {
  "use strict";

  // Keep the printed precision of component_example.json. The Node test checks this copy.
  const example = {
    counts: [5, 4, 6, 5],
    alphas: ["0.860", "0.804", "0.900", "0.829"],
    lower: [[], ["0.580"], ["0.620", "0.540"], ["0.510", "0.490", "0.610"]]
  };
  const methods = [
    ["pca", "Principal component analysis", "The original item correlation matrix has ones on its diagonal."],
    ["reduced", "Any nonnegative diagonal", "Replace the ones with nonnegative estimates of shared variance."],
    ["smc", "Initial squared multiple correlations", "Predict each item from the others to set the diagonal. This bound applies only at that first step."]
  ];

  // Integer directions printed by component_bound.py, with all signs reversed together.
  // The first two analyses share a direction because their matrices differ by the identity.
  const directions = {
    0.5: [[50568205, 40768945, 60385541, 46198877], [50567508, 40347265, 60981797, 45784776]],
    1:   [[50571942, 40781647, 60368667, 46205627], [50571843, 40361724, 60962384, 45793096]]
  };
  const scale = 10n ** 14n;
  const places = 100000;

  function root(n) {
    // Floor of the square root for the positive integers in this example.
    let x = n;
    for (let y = (x + n / x) / 2n; y < x; y = (x + n / x) / 2n) x = y;
    return x;
  }

  function lowerBound(mode, units) {
    // Specific to these positive correlations, alphas and direction entries. All products
    // increase with their inputs, so integer divisions can round down throughout. The
    // repository code also handles general signs and different numbers of decimal places.
    const w = directions[units][mode === "smc" ? 1 : 0].map(BigInt);
    const counts = example.counts.map(BigInt);
    const low = s => 2n * BigInt(s.replace(".", "")) - BigInt(2 * units); // in 1/2000
    const g = counts.map((k, i) => scale * 2000n * k / (2000n * k - (k - 1n) * low(example.alphas[i])));
    let sum = 0n;
    for (const [i, k] of counts.entries()) {
      const shared = g[i] - scale;
      const extra = shared ** 2n / ((k - 2n) * g[i] + scale);
      const diagonal = mode === "pca" ? g[i] : mode === "smc" ? shared + extra : shared;
      sum += w[i] ** 2n * diagonal;
      for (let j = 0; j < i; j++) {
        const cross = low(example.lower[i][j]) * root(g[i] * g[j]) / 2000n;
        sum += 2n * w[i] * w[j] * cross;
      }
    }
    const items = counts.reduce((a, b) => a + b);
    const norm = w.reduce((a, b) => a + b ** 2n, 0n);
    // Units of 0.00001 percentage point. These displayed lower bounds are conservative.
    return Number(100n * BigInt(places) * sum / (scale * items * norm));
  }

  function compare(share, units, tenths = false) {
    const upper = Math.round(share * places) + (tenths ? places / 20 : places / 2);
    return methods.map(([id]) => {
      const floor = lowerBound(id, units);
      return {id, value: floor / places, conflict: floor > upper};
    });
  }

  function rotate(angle) {
    // The two unrotated loading columns are orthogonal with shares 51% and 17%.
    const s = Math.sin(angle * Math.PI / 180);
    const first = 51 - 34 * s * s;
    return [first, 68 - first];
  }

  function settings(params) {
    const share = params.get("share"), angle = params.get("angle");
    const valid = /^\d{2}(\.\d)?$/.test(share) && +share >= 30 && +share <= 50;
    return {
      share: valid ? +share : 39,
      tenths: valid && share.includes("."),
      units: params.get("units") === "1" ? 1 : 0.5,
      angle: /^\d{1,2}$/.test(angle) && +angle <= 45 ? +angle : 0
    };
  }

  function summaryTables() {
    const names = ["A", "B", "C", "D"];
    return `<details class="comp-details">
      <summary>See the four scales and the calculation</summary>
      <div class="comp-tables">
        <table>
          <caption>Items and reliability</caption>
          <thead><tr><th scope="col">Scale</th><th scope="col">Items</th><th scope="col">Raw alpha</th></tr></thead>
          <tbody>${names.map((name, i) => `<tr><th scope="row">${name}</th>
            <td>${example.counts[i]}</td><td>${example.alphas[i]}</td></tr>`).join("")}</tbody>
        </table>
        <table>
          <caption>Pearson correlations between scores</caption>
          <thead><tr><th scope="col"><span class="sr">Scale</span></th>
            ${names.map(name => `<th scope="col">${name}</th>`).join("")}</tr></thead>
          <tbody>${names.map((name, i) => `<tr><th scope="row">${name}</th>
            ${names.map((_, j) => `<td>${i === j ? "1" : example.lower[Math.max(i,j)][Math.min(i,j)]}</td>`).join("")}</tr>`).join("")}</tbody>
        </table>
      </div>
      <p>For a scale with <i>k</i> items and raw alpha <i>α</i>, the variance of its sum divided by the sum of the item variances is <span class="comp-formula">k / [k − (k − 1)α]</span>. For scale A this is about 3.21 using the printed alpha.</p>
      <p>The correlations tell us how these four scores vary together. Any combination of the scores is also a combination of the original items. The first principal component must capture at least as much variation as such a combination with the same length of weights.</p>
      <p>The calculation checks one set of weights for each analysis, allows for rounding and divides by all 20 items. A smaller diagonal can reduce the bound. Each result is rounded down to five decimal places.</p>
    </details>`;
  }

  function comparisonPanel() {
    return `<section class="comp-section" aria-labelledby="comp-check">
      <div class="comp-inputs">
        <div class="card-meta">01 · Four scales · 20 questions</div>
        <h2 id="comp-check">Test a reported percentage</h2>
        <p>Try a share for the first unrotated component. If a lower bound exceeds the entire range allowed by rounding, the reported share is too low for that analysis.</p>
        <label class="comp-label" for="comp-share">Reported share <span aria-hidden="true" id="comp-percent"></span></label>
        <input type="range" id="comp-share" min="30" max="50" step="1" aria-describedby="comp-rounding">
        <div class="comp-ends" aria-hidden="true"><span>30%</span><span>50%</span></div>
        <div class="comp-format">
          <label><input type="checkbox" id="comp-tenths">Report one decimal place</label>
          <button type="button" id="comp-try">Try 40.2%</button>
        </div>
        <p class="comp-message" id="comp-rounding" role="status" aria-atomic="true"></p>
        <label class="comp-choice" for="comp-units">Rounding of alphas and correlations</label>
        <select id="comp-units" aria-describedby="comp-precision">
          <option value="0.5">Nearest 0.001</option>
          <option value="1">Allow for truncation</option>
        </select>
        <p class="comp-muted" id="comp-precision"></p>
      </div>
      <figure class="comp-bounds">
        <figcaption>Three lower bounds</figcaption>
        <div class="comp-legend" aria-hidden="true"><span>Lower bound</span><span id="comp-band"></span></div>
        ${methods.map(([id, label, explanation]) => `<div class="comp-method" data-method="${id}">
          <div class="comp-row"><strong>${label}</strong><span class="comp-verdict"></span></div>
          <div class="comp-row"><div class="comp-track" aria-hidden="true"><span></span></div>
            <span class="comp-value"></span></div>
          <p>${explanation}</p>
        </div>`).join("")}
        <p class="comp-muted">“Open” means the bound alone cannot decide whether the report is possible.</p>
      </figure>
      ${summaryTables()}
    </section>`;
  }

  function rotationPanel() {
    return `<section class="comp-section" aria-labelledby="comp-rotate">
      <div class="comp-inputs">
        <div class="card-meta">02 · Two scales · 10 questions</div>
        <h2 id="comp-rotate">Why rotation matters</h2>
        <p>Start with a different invented survey. Its first two components explain 51% and 17%. Rotate their loading columns to redistribute the same 68%.</p>
        <label class="comp-label" for="comp-angle">Rotation angle <span aria-hidden="true" id="comp-degrees"></span></label>
        <input type="range" id="comp-angle" min="0" max="45" step="1" aria-describedby="comp-rotation-hint">
        <div class="comp-ends" aria-hidden="true"><span>0°</span><span>45°</span></div>
        <div class="comp-presets">
          <button type="button" data-angle="0">Unrotated</button>
          <button type="button" data-angle="45">Equal split at 45°</button>
        </div>
        <p class="comp-muted" id="comp-rotation-hint">Each scale has five items. Correlations are 0.60 within a scale and 0.34 between scales.</p>
      </div>
      <figure class="comp-rotation">
        <figcaption>Same data, different shares</figcaption>
        <div class="comp-dial">
          <svg class="chart" viewBox="0 0 160 160" aria-hidden="true">
            <circle class="comp-ring" cx="80" cy="80" r="68"/>
            <path class="comp-cross" d="M12 80H148M80 12V148"/>
            <g class="comp-axes">
              <path class="comp-first" d="M24 80H136"/>
              <path class="comp-second" d="M80 24V136"/>
              <circle class="comp-first" cx="136" cy="80" r="5"/>
              <path class="comp-second" id="comp-diamond" d="M80 17l7 7-7 7-7-7z"/>
              <circle class="comp-origin" cx="80" cy="80" r="3"/>
            </g>
          </svg>
          <dl aria-live="polite" aria-atomic="true">
            <div><dt>Column A</dt><dd id="comp-a"></dd></div>
            <div><dt>Column B</dt><dd id="comp-b"></dd></div>
          </dl>
        </div>
        <div class="comp-stripe" aria-hidden="true"><span></span><span></span><span></span></div>
        <div class="comp-totals"><span>Combined <strong>68%</strong></span><span>Remaining <strong>32%</strong></span></div>
        <p>At 45°, both columns explain <strong>34%</strong>. That is consistent with a first unrotated component of <strong>51%</strong>. Check the rotation before applying a lower bound.</p>
      </figure>
      <details class="comp-details">
        <summary>Why do the two columns split evenly at 45°?</summary>
        <p>Along the average of each group of five items, the variance for a unit direction is 1 + 4 × 0.60 = 3.4. The covariance between these two directions is 5 × 0.34 = 1.7. The two principal components capture 3.4 + 1.7 = 5.1 and 3.4 − 1.7 = 1.7. Divide by 10 items to get 51% and 17%.</p>
        <p>The two original loading columns are perpendicular. After a turn by angle θ, column A explains 51% × cos² θ + 17% × sin² θ. At 45° both weights equal one half, so each column gets the average of 51% and 17%.</p>
      </details>
    </section>`;
  }

  function mount(container, state, sync) {
    container.innerHTML = comparisonPanel() + rotationPanel();
    const find = selector => container.querySelector(selector);
    const share = find("#comp-share"), units = find("#comp-units"), angle = find("#comp-angle");
    const tenths = find("#comp-tenths");
    tenths.checked = state.tenths;
    share.step = state.tenths ? "0.1" : "1";
    share.value = state.share;
    units.value = state.units;
    angle.value = state.angle;
    const printed = () => state.share.toFixed(state.tenths ? 1 : 0);
    function updateBounds() {
      const {share: p, units: u, tenths: fine} = state;
      const radius = fine ? 0.05 : 0.5;
      const lo = p - radius, hi = p + radius;
      const range = lo.toFixed(fine ? 2 : 1) + "% to " + hi.toFixed(fine ? 2 : 1) + "%";
      find("#comp-percent").textContent = printed() + "%";
      share.setAttribute("aria-valuetext", printed() + " percent");
      find("#comp-band").textContent = "Report " + range;
      find("#comp-precision").textContent = u === 1 ?
        "With ±0.001 allowed, 0.860 could be 0.8590 to 0.8610." :
        "With ±0.0005 allowed, 0.860 could be 0.8595 to 0.8605.";
      const results = compare(p, u, fine);
      if (p === 40.2) {
        find("#comp-precision").textContent += " Change this setting to see the third result switch.";
      }
      // Common 29–51% scale gives the full rounding band room at both slider endpoints.
      const position = x => ((x - 29) / 22 * 100) + "%";
      find(".comp-bounds").style.setProperty("--report", position(lo));
      find(".comp-bounds").style.setProperty("--band-width", 2 * radius / 22 * 100 + "%");
      for (const {id, value, conflict} of results) {
        const row = find('[data-method="' + id + '"]');
        row.classList.toggle("comp-conflict", conflict);
        row.style.setProperty("--bound", position(value));
        row.querySelector(".comp-verdict").textContent = conflict ? "Ruled out" : "Open";
        row.querySelector(".comp-value").textContent = value.toFixed(5) + "%";
      }
      const count = results.filter(x => x.conflict).length;
      find(".comp-message").textContent = "Allow " + range + " for rounding. " +
        (count ? "The report conflicts with " + count + " of 3 bounds." : "All three bounds leave the report open.");
    }
    function updateRotation() {
      const {angle: degrees} = state;
      const [first, second] = rotate(degrees);
      angle.setAttribute("aria-valuetext", degrees + (degrees === 1 ? " degree" : " degrees"));
      find("#comp-degrees").textContent = degrees + "°";
      find("#comp-a").textContent = Number(first.toFixed(2)) + "%";
      find("#comp-b").textContent = Number(second.toFixed(2)) + "%";
      find(".comp-axes").setAttribute("transform", "rotate(" + -degrees + " 80 80)");
      find("#comp-diamond").setAttribute("transform", "rotate(" + degrees + " 80 24)");
      find(".comp-stripe").style.gridTemplateColumns = first + "% " + second + "% 32%";
      container.querySelectorAll("[data-angle]").forEach(button => {
        button.setAttribute("aria-pressed", String(+button.dataset.angle === degrees));
      });
    }
    function remember() {
      sync(new URLSearchParams({share: printed(), units: state.units, angle: state.angle}), state.units);
    }
    function setPrecision(next) {
      state.tenths = tenths.checked;
      share.step = state.tenths ? "0.1" : "1";
      share.value = state.tenths ? next : Math.round(next);
      state.share = +share.value;
      updateBounds();
      remember();
    }
    // Redraw as the slider moves. Update the address just once when the user releases it.
    share.addEventListener("input", () => { state.share = +share.value; updateBounds(); });
    share.addEventListener("change", remember);
    angle.addEventListener("input", () => { state.angle = +angle.value; updateRotation(); });
    angle.addEventListener("change", remember);
    units.addEventListener("change", () => { state.units = +units.value; updateBounds(); remember(); });
    tenths.addEventListener("change", () => setPrecision(state.share));
    find("#comp-try").addEventListener("click", () => {
      tenths.checked = true;
      setPrecision(40.2);
    });
    container.querySelectorAll("[data-angle]").forEach(button => {
      button.addEventListener("click", () => {
        state.angle = +button.dataset.angle;
        angle.value = state.angle;
        updateRotation();
        remember();
      });
    });
    updateBounds();
    updateRotation();
  }
  return {example, compare, rotate, settings, mount};
})();
