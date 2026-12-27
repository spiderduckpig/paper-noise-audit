/* A four-row, offline demonstration. Every score below is invented. */
const pairing = (() => {
  "use strict";
  const rows = [
    ["North", "Morning",   8, 6],
    ["North", "Afternoon", 5, 7],
    ["South", "Morning",   6, 5],
    ["South", "Afternoon", 4, 5]
  ];
  const targets = [
    ["North", "6.50"], ["South", "5.00"], ["Morning", "7.00"], ["Afternoon", "4.50"],
    ["Overall mean", "5.75"], ["Sample SD", "0.957"]
  ];
  function compare(mask) {
    const scores = rows.map((row, i) => row[2 + ((mask >> i) & 1)]);
    const [a,b,c,d] = scores;
    const mean = (a+b+c+d) / 4;
    const sd = Math.sqrt(scores.reduce((sum, x) => sum + (x-mean)**2, 0) / 3);
    const stats = [(a+b)/2, (c+d)/2, (a+c)/2, (b+d)/2, mean, sd];
    const values = stats.map((x, i) => x.toFixed(i === 5 ? 3 : 2));
    const ok = targets.map((row, i) => row[1] === values[i]);
    return {scores, values, ok, subgroup: ok.slice(0,4).every(Boolean), overall: ok[4] && ok[5]};
  }

  function mount(container) {
    const all = Array.from({length: 16}, (_, i) => compare(i));
    const count = test => all.filter(test).length;
    let mask = 0;
    container.innerHTML = `
      <div class="pair-choices">
        <h2>Choose a version for each row</h2>
        <p>Each row has a score in file A and another in B. Mix them freely, using one score per row.</p>
        <div class="pair-controls">
          ${rows.map(([region, shift, a, b], i) => `
            <div role="group" aria-label="${region}, ${shift}">
              <span>${region}<small>${shift}</small></span>
              ${[a,b].map((x,j) => `<button type="button" data-row="${i}" data-file="${j}"><span>${j ? "B" : "A"}</span> ${x}</button>`).join("")}
            </div>`).join("")}
        </div>
        <div class="pair-presets"><button type="button" data-all="0">All A</button><button type="button" data-all="15">All B</button></div>
      </div>
      <div class="pair-check">
        <h2>Compare the results</h2>
        <table>
          <caption class="sr">Target and calculated means and sample standard deviation</caption>
          <thead><tr><th scope="col">Measure</th><th scope="col">Target</th><th scope="col">Your rows</th></tr></thead>
          <tbody>${targets.map(([name,target]) => `<tr><th scope="row">${name}</th><td>${target}</td><td></td></tr>`).join("")}</tbody>
        </table>
        <p aria-live="polite" aria-atomic="true" class="pair-message"></p>
      </div>
      <details class="pair-answer">
        <summary>Check all 16 combinations</summary>
        <p>The four subgroup means work with ${count(x => x.subgroup)} selection (all A).
          The overall mean and sample standard deviation work together with ${count(x => x.overall)} selection (all B).
          There are <strong>${count(x => x.subgroup && x.overall)} selections</strong> that satisfy both.</p>
        <p>Both files have the same overall mean. The morning total of 14 and afternoon total of 9 require A on every row. Only B on every row gives the required spread at that mean.</p>
      </details>`;
    const controls = container.querySelectorAll("[data-row]");
    const cells = container.querySelectorAll("tbody td:last-child");
    const message = container.querySelector(".pair-message");
    function update() {
      const {values, ok, subgroup, overall} = all[mask];
      controls.forEach(button => {
        const selected = (mask >> Number(button.dataset.row)) & 1;
        button.setAttribute("aria-pressed", String(selected === Number(button.dataset.file)));
      });
      cells.forEach((cell, i) => {
        cell.classList.toggle("pair-diff", !ok[i]);
        cell.innerHTML = values[i] + (ok[i] ? ' <span aria-hidden="true">✓</span><span class="sr"> matches</span>' : ' <span aria-hidden="true">≠</span><span class="sr"> differs</span>');
      });
      const detail = subgroup ? "Only the spread differs." : overall ? "The morning and afternoon means differ." : "Check the highlighted differences.";
      message.textContent = ok.filter(Boolean).length + " of 6 match. " + detail;
    }
    container.addEventListener("click", event => {
      const button = event.target.closest("button");
      if (!button) return;
      const {all, row, file} = button.dataset;
      if (all !== undefined) mask = Number(all);
      else mask = (mask & ~(1 << row)) | (Number(file) << row);
      update();
    });
    update();
  }
  return {compare, mount};
})();
