// Exact decimal and rational arithmetic for a single candidate histogram.
const binnedTool = (() => {
  "use strict";
  const D = 10n ** 12n;
  const sample = {
    cuts: "1, 2, 3, 4, 5",
    counts: "5, 4, 3, 3, 2, 3",
    draws: "0.18, -1.20, -0.38, 1.45, -0.32, -0.89, -1.88, 1.85, -0.58, 0.72, 2.02, -1.04, 0.08, -0.90, -1.27, 0.92, -0.15, -1.32, 0.38, -0.60",
    rounding: "floor", step: "1", origin: "0", low: "0", high: "5", direction: "both"
  };
  const examples = [sample,
    {...sample, counts: "5, 3, 5, 4, 2, 1"},
    {...sample, counts: "3, 5, 6, 3, 1, 2"},
    {...sample, cuts: "1, 2, 3", counts: "1, 0, 2, 0", draws: "0, 1, 2", rounding: "even", low: "", high: ""}
  ];
  const names = ["Original", "Reversed", "Near miss", "Exact tie"];
  const modes = {continuous: "No rounding", floor: "Round down", ceil: "Round up",
    nearest: "Nearest, ties up", even: "Nearest, ties to even", truncate: "Toward zero"};
  const gcd = (x,y) => {
    x = x < 0n ? -x : x;
    while (y) [x,y] = [y,x%y];
    return x;
  };
  const rat = (n,d=1n,closed=false) => {
    if (d < 0n) [n,d] = [-n,-d];
    const g = gcd(n,d);
    return {n:n/g, d:d/g, closed};
  };
  const cmp = (a,b) => a.n*b.d - b.n*a.d;
  const mid = (a,b) => !b ? (a ? rat(a.n+a.d,a.d) : rat(0n)) :
    !a ? rat(b.n-b.d,b.d) : rat(a.n*b.d+b.n*a.d,2n*a.d*b.d);
  const exact = q => q.d===1n ? String(q.n) : String(q.n)+"/"+String(q.d);
  const approx = q => {
    const v = Number(q.n) / Number(q.d);
    return Number(v.toPrecision(6)).toString().replace("-", "−");
  };
  const decimal = (raw,key) => {
    const text = String(raw).trim().replace("−","-");
    if (!/^[+-]?(?:\d{1,12}(?:\.\d{0,12})?|\.\d{1,12})$/.test(text))
      throw {key, message:"Use decimal numbers with up to 12 digits on each side of the point."};
    const [whole,fraction=""] = text.replace(/^[+-]/,"").split(".");
    const n = BigInt(whole||"0")*D+BigInt(fraction.padEnd(12,"0"));
    return text.startsWith("-") ? -n : n;
  };
  const pieces = (v,key) => {
    const t = v[key].trim();
    if (!t || /(^,|,$|,\s*,)/.test(t)) throw {key, message:"Enter a full list of numbers, separated by commas or spaces."};
    return t.split(/\s*,\s*|\s+/);
  };
  function parse(v) {
    const cuts = pieces(v,"cuts").map(q => decimal(q,"cuts"));
    if (cuts.length>40 || cuts.some((c,i) => i && c<=cuts[i-1]))
      throw {key:"cuts", message:"Enter 1 to 40 different cuts in increasing order."};
    const counts = pieces(v,"counts").map(q => {
      if (!/^\d{1,4}$/.test(q)) throw {key:"counts", message:"Each count must be a whole number from 0 to 5,000."};
      return Number(q);
    });
    if (counts.length!==cuts.length+1)
      throw {key:"counts", message:"Enter one more count than there are cuts. Include zero for empty bins."};
    const n = counts.reduce((a,b) => a+b,0);
    if (n<1 || n>5000) throw {key:"counts", message:"The counts need to add up to between 1 and 5,000."};
    const list = pieces(v,"draws");
    if (list.length!==n) throw {key:"draws", message:"The counts add up to "+n+". You supplied "+list.length+" draws."};
    const z = list.map(s => decimal(s,"draws")).sort((a,b) => a<b ? -1 : a>b ? 1 : 0);
    const mode = v.rounding;
    if (!Object.hasOwn(modes,mode)) throw {key:"rounding",message:"Choose a rounding method."};
    const h = mode==="continuous" ? D : decimal(v.step,"step");
    const origin = mode==="continuous" ? 0n : decimal(v.origin,"origin");
    if (h<=0n) throw {key:"step", message:"Choose a positive step size."};
    const low = v.low.trim() ? decimal(v.low,"low") : null;
    const high = v.high.trim() ? decimal(v.high,"high") : null;
    if (low!==null && high!==null && low>high) throw {key:"high",message:"The upper clip cannot be below the lower clip."};
    let c=0;
    const limits = cuts.map((cut,i) => {
      c += counts[i];
      if (low!==null && cut<=low) return {c,forced:0};
      if (high!==null && cut>high) return {c,forced:n};
      if (mode==="continuous") return {c,t:2n*cut,equal:false};
      const diff = cut-origin;
      const k = diff/h + (diff%h>0n ? 1n : 0n);
      const t = 2n*(origin+h*k);
      if (mode==="ceil" || (mode==="truncate" && k<=0n)) return {c,t:t-2n*h,equal:true};
      if (mode==="nearest" || mode==="even") return {c,t:t-h,equal:mode==="even"&&k%2n!==0n};
      return {c,t,equal:false};
    });
    return {n,cuts,counts,limits,z};
  }
  // Coordinates use one trillion units per input unit and twice that for thresholds.
  function fit({n,z,limits,counts},sign) {
    const sorted = sign===1 ? z : z.map(v => -v).reverse();
    function solve(e) {
      const left=[], right=[];
      for (const {c,t,equal,forced} of limits) {
        if (forced!==undefined) {
          if (Math.abs(c-forced)>e) return null;
          continue;
        }
        if (c+e<n) left.push({x:2n*sorted[c+e],t,closed:!equal});
        if (c>e) right.push({x:2n*sorted[c-e-1],t,closed:equal});
      }
      let lo=rat(0n), hi=null;
      for (const a of left) for (const b of right) {
        const dx=a.x-b.x, dt=a.t-b.t, closed=a.closed&&b.closed;
        if (!dx) {
          if (dt>0n || (!closed && dt===0n)) return null;
          continue;
        }
        const q=rat(dt,dx,closed);
        if (dx>0n) {
          if (cmp(q,lo)>0n || (cmp(q,lo)===0n && !q.closed)) lo=q;
        } else if (!hi || cmp(q,hi)<0n || (cmp(q,hi)===0n && !q.closed)) hi=q;
        if (hi && (cmp(lo,hi)>0n || (cmp(lo,hi)===0n && !(lo.closed&&hi.closed)))) return null;
      }
      const scale=mid(lo,hi);
      const line = a => rat(a.t*scale.d-a.x*scale.n,scale.d*2n*D,a.closed);
      const low = left.map(line).reduce((q,p) => !q || cmp(p,q)>0n ? p : q,null);
      const high = right.map(line).reduce((q,p) => !q || cmp(p,q)<0n ? p : q,null);
      // Match the second implementation's unit step on an unbounded side.
      const offset=mid(low,high);
      return {lo,hi,scale,offset};
    }
    let low=-1, high=0, out=solve(0);
    if (!out) {
      high=n;
      low=0;
      while (high-low>1) {
        const q=Math.floor((high+low)/2);
        if (solve(q)) high=q;
        else low=q;
      }
      out=solve(high);
    }
    const {scale,offset}=out;
    const totals=limits.map(({t,equal,forced}) => {
      if (forced!==undefined) return forced;
      let a=0, b=n;
      const target=t*offset.d*scale.d - 2n*D*offset.n*scale.d;
      while (a<b) {
        const j=(a+b)>>1;
        const v=2n*sorted[j]*scale.n*offset.d;
        if (v<target || (v===target && equal)) a=j+1;
        else b=j;
      }
      return a;
    });
    const diffs=limits.map((p,i) => totals[i]-p.c);
    if (Math.max(...diffs.map(Math.abs))!==high) throw new Error("Histogram verification failed.");
    const bins=[...totals,n].map((t,i) => t-(totals[i-1]||0));
    return {...out, sign, bins, counts, diffs, error:high};
  }
  function evaluate(v) {
    try {
      const p=parse(v);
      const signs=v.direction==="both"?[1,-1]:[v.direction==="up"?1:-1];
      return {fits:signs.map(s => fit(p,s)).sort((a,b) => a.error-b.error),n:p.n};
    } catch (err) {
      if (!err.key) throw err;
      return {invalid:err};
    }
  }
  function mount(root) {
    const input=(k,t,hold="") => `<label for="bd-${k}">${t}<input id="bd-${k}" spellcheck="false" autocomplete="off" type="text" placeholder="${hold}"></label>`;
    root.innerHTML=`<div class="sb-options" aria-label="Examples">${names.map(t => `<button type="button" aria-pressed="false">${t}</button>`).join("")}</div>
      <div class="bd-grid">
        <div class="bd-form">
          <h2>Histogram and candidate draws</h2>
          <p>Separate values with commas or spaces. A value equal to a cut goes in the bin to its right.</p>
          ${input("cuts","Internal cuts")}${input("counts","Counts from left to right")}
          <label for="bd-draws">Candidate draws
            <textarea id="bd-draws" rows="4" maxlength="150000" autocomplete="off" spellcheck="false"></textarea>
          </label>
          <div class="bd-pair">
            <label>Direction<select id="bd-direction">
              <option value="both">Try both</option><option value="up">Increasing</option><option value="down">Decreasing</option>
            </select></label>
            <label>Rounding<select id="bd-rounding">${Object.entries(modes).map(([k,v]) => `<option value="${k}">${v}</option>`).join("")}</select></label>
          </div>
          <div class="bd-pair" id="bd-grid">${input("step","Grid step")}${input("origin","Grid origin")}</div>
          <div class="bd-pair">${input("low","Lower clip","No limit")}${input("high","Upper clip","No limit")}</div>
          <p>Up to 40 cuts and 5,000 draws. Use invented or public inputs. Custom values stay in this tab.</p>
        </div>
        <div id="bd-output" class="bd-output">
          <div aria-live="polite" aria-atomic="true">
            <div class="card-meta" id="bd-kind"></div>
            <h2 id="bd-title"></h2>
            <p id="bd-note"></p>
          </div>
          <div id="bd-details">
            <div class="bd-legend"><span>Target</span><span>One fit</span></div>
            <div id="bd-bars" aria-hidden="true"></div>
            <div class="bd-key" aria-hidden="true">Bins from left to right</div>
            <div id="bd-witness"></div>
            <details id="bd-precision"><summary>Exact values and bin counts</summary>
              <div id="bd-exact"></div>
              <table><thead><tr><th>Bin</th><th>Target</th><th>Fit</th><th>Running<br>gap</th></tr></thead><tbody id="bd-rows"></tbody></table>
            </details>
          </div>
        </div>
      </div>`;
    const $ = k => root.querySelector("#bd-"+k);
    const keys=Object.keys(sample);
    const buttons=Array.from(root.querySelectorAll(".sb-options button"));
    function show() {
      const v=Object.fromEntries(keys.map(k => [k,$(k).value.trim()]));
      $("grid").hidden=v.rounding==="continuous";
      const result=evaluate(v);
      const invalid=result.invalid;
      const selected=examples.findIndex(row => keys.every(k => v[k]===row[k]));
      buttons.forEach((btn,i) => btn.setAttribute("aria-pressed",String(i===selected)));
      keys.forEach(k => {
        const bad=invalid?.key===k;
        $(k).setAttribute("aria-invalid",String(bad));
        if (bad) $(k).setAttribute("aria-errormessage","bd-note");
        else $(k).removeAttribute("aria-errormessage");
      });
      $("details").hidden=!!invalid;
      $("output").classList.toggle("bd-warning",!!invalid || result.fits[0].error!==0);
      if (invalid) {
        $("kind").textContent="Input check";
        $("title").textContent="Check the values";
        $("note").textContent=invalid.message;
        return;
      }
      const [best,other]=result.fits;
      const {bins,counts,lo,hi,diffs,scale,offset,error,sign}=best;
      const direction=sign===1?"Increasing":"Decreasing";
      $("kind").textContent=direction+" · "+result.n.toLocaleString("en-US")+" draws";
      $("title").textContent=error===0?"All counts fit":"Smallest gap is "+error;
      const i=diffs.findIndex(n => Math.abs(n)===error);
      const note=error===0?"One shift and scale reproduce every bin.":"Even the best fit misses a running total by at least "+error+". In the example below, this happens after bin "+(i+1)+".";
      $("note").textContent=note+(other ? (other.error===error?" Both directions allow the same minimum gap.":" The other direction has a minimum gap of "+other.error+".") : "");
      const max=Math.max(...bins,...counts);
      const showCount=bins.length<=8 && max<100;
      const bar=n => `<i style="height:${n*100/max}%">${showCount?`<b>${n}</b>`:""}</i>`;
      $("bars").innerHTML=bins.map((n,j) => `<div>${bar(counts[j])}${bar(n)}</div>`).join("");
      const interval=hi && cmp(lo,hi)===0 ? "Only "+exact(lo) :
        (lo.closed?"[":"(")+exact(lo)+", "+(hi?exact(hi)+(hi.closed?"]":")"):"∞)");
      $("witness").innerHTML=`<h3>${error?"One closest fit":"One working transformation"}</h3>
        <p class="bd-formula">y ≈ ${approx(offset)} ${sign===1?"+":"−"} ${approx(scale)} × draw</p>
        <p>Apply the selected rounding rule and then the clip limits. The displayed formula is approximate.</p>`;
      $("exact").innerHTML=`<p>Location <b>${exact(offset)}</b><br>Scale <b>${exact(scale)}</b><br>Possible scales at this gap <b>${interval}</b></p>
        <p>Parentheses exclude the end, brackets include it. The running gap is the fitted total so far minus the target total.</p>`;
      $("rows").innerHTML=bins.map((n,j) => `<tr><td>${j+1}</td><td>${counts[j]}</td><td>${n}</td><td>${diffs[j]||0}</td></tr>`).join("");
    }
    function choose(i) {
      keys.forEach(k => {$(k).value=examples[i][k];});
      show();
    }
    buttons.forEach((btn,i) => btn.addEventListener("click",() => choose(i)));
    root.addEventListener("input",show);
    choose(0);
  }
  return {examples,evaluate,mount,exact};
})();
