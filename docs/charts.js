// The same rows drive the overview figures, selectable details and data tables.
const charts = (() => {
  const patterns = {
    constant: "Constant",
    partial: "Partial",
    pattern: "Patterned",
    extreme: "Extreme"
  };

  function label(x, y, value, anchor = "start") {
    return `<text x="${x}" y="${y}" text-anchor="${anchor}">${value}</text>`;
  }

  function axis(y, value) {
    return label(24, y + 4, value, "end") +
      `<path class="gridline" d="M32 ${y}H305"/>`;
  }

  function target(index, x, y, width, height) {
    return `<rect class="hit" data-index="${index}" x="${x}" y="${y}" width="${width}" height="${height}" rx="3"/>`;
  }

  const renderers = {
    exclusions: {
      name: row => patterns[row.rule],
      metrics: row => [
        ["Rows", row.rows], ["Ratings", row.ratings], ["Blanks", row.blanks]
      ],
      draw(rows, active) {
        return rows.map((row, index) => {
          const y = 15 + 31 * index;
          const dots = Array.from({length: row.rows}, (_, j) =>
            `<circle cx="${79 + j * 13.15}" cy="${y}" r="4.7"/>`).join("");
          return `<g class="series ${index === active ? "selected" : ""}">
            ${label(2, y + 4, patterns[row.rule])}
            ${dots}
            ${label(306, y + 4, row.rows, "end")}
            ${active >= 0 ? target(index, 0, y - 14, 311, 29) : ""}
          </g>`;
        }).join("");
      }
    },

    changes: {
      name: row => row.item,
      metrics: row => [
        ["Changed", row.changed], ["Mean in v1", row.old.toFixed(4)], ["Mean in v2", row.revised.toFixed(4)]
      ],
      draw(rows, active) {
        const x = i => 32 + i * (273 / rows.length);
        const y = n => 100 - n * (90 / 589);
        return [589, 300, 0].map(value => axis(y(value), value)).join("") +
          rows.map((row, index) => {
            const h = 100 - y(row.changed);
            return `<g class="series ${index === active ? "selected" : ""}">
              <rect x="${x(index) + 1.4}" y="${100 - h}" width="${x(1) - x(0) - 2.8}" height="${h}" rx="1"/>
              ${active >= 0 ? target(index, x(index), 0, x(1) - x(0), 105) : ""}
            </g>`;
          }).join("") +
          label(32, 120, rows[0].item) + label(169, 120, "27 questions", "middle") +
          label(305, 120, rows.at(-1).item, "end");
      }
    },

    weeks: {
      name: row => "Week " + row.week,
      metrics: row => [
        ["Sessions", row.sessions], ["Of which repeats", row.extra], ["Figure 9", row.figure]
      ],
      draw(rows, active) {
        const x = i => 34 + i * 18;
        const y = n => 100 - (n - 20) * 4.45;
        const points = rows.map((row, i) => `${x(i)},${y(row.sessions)}`).join(" ");
        return [40, 30, 20].map(value => axis(y(value), value)).join("") +
          `<polyline class="trend" points="${points}"/>` +
          rows.map((row, index) => `<g class="series ${index === active ? "selected" : ""}">
            <circle class="point" cx="${x(index)}" cy="${y(row.sessions)}" r="${index === active ? 5.5 : 3.5}"/>
            ${active >= 0 ? target(index, x(index) - 9, 0, 18, 105) : ""}
          </g>`).join("") +
          label(32, 120, "Week 1") + label(160, 120, "8", "middle") + label(305, 120, "16", "end");
      }
    }
  };

  function plot(figure, active = -1) {
    return `<svg class="chart ${active >= 0 ? "interactive" : ""}" viewBox="0 0 312 126" role="img" aria-label="${figure.alt}">
      ${renderers[figure.kind].draw(figure.rows, active)}
    </svg>`;
  }

  function explorer(figure) {
    const renderer = renderers[figure.kind];
    const options = figure.rows.map((row, i) =>
      `<option value="${i}">${renderer.name(row)}</option>`).join("");
    const headers = renderer.metrics(figure.rows[0]).map(([label]) => `<th scope="col">${label}</th>`).join("");
    const records = figure.rows.map(row =>
      `<tr><th scope="row">${renderer.name(row)}</th>${renderer.metrics(row).map(([, value]) => `<td>${value}</td>`).join("")}</tr>`).join("");
    return `<figure class="explorer">
      <figcaption>${figure.title}</figcaption>
      <div id="plot"></div>
      <div class="chart-controls">
        <label for="row">${figure.label}</label>
        <button type="button" data-step="-1" aria-label="Previous ${figure.label.toLowerCase()}">←</button>
        <select id="row">${options}</select>
        <button type="button" data-step="1" aria-label="Next ${figure.label.toLowerCase()}">→</button>
      </div>
      <dl class="readout" aria-live="polite" aria-atomic="true"></dl>
      <p>${figure.explanation}</p>
      <details>
        <summary>View data table</summary>
        <table>
          <caption class="sr">${figure.title}</caption>
          <thead><tr><th scope="col">${figure.label}</th>${headers}</tr></thead>
          <tbody>${records}</tbody>
        </table>
      </details>
    </figure>`;
  }

  function bind(figure, selected, onChange) {
    const select = document.querySelector("#row");
    const chart = document.querySelector("#plot");
    const output = document.querySelector(".readout");
    const renderer = renderers[figure.kind];
    function update(index, sync = true) {
      const i = (index + figure.rows.length) % figure.rows.length;
      const row = figure.rows[i];
      if (sync) onChange(renderer.name(row));
      select.selectedIndex = i;
      chart.innerHTML = plot(figure, i);
      output.innerHTML = renderer.metrics(row).map(([name, value], j) =>
        `<div><dt>${j === 0 ? `<span class="sr">${renderer.name(row)}. </span>` : ""}${name}</dt><dd>${value}</dd></div>`).join("");
    }
    select.addEventListener("change", () => update(select.selectedIndex));
    document.querySelectorAll("[data-step]").forEach(button => {
      button.addEventListener("click", () => update(select.selectedIndex + Number(button.dataset.step)));
    });
    chart.addEventListener("click", event => {
      if (event.target.matches("[data-index]")) update(Number(event.target.dataset.index));
    });
    const initial = figure.rows.findIndex(row => renderer.name(row) === selected);
    update(Math.max(0, initial), false);
  }

  return {plot, explorer, bind};
})();
