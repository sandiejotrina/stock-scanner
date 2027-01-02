/* Money Trail dashboard. Plain JS, no build step. Reads JSON from ./data/. */
(() => {
  "use strict";

  // Owner and email signup. SIGNUP_URL is the Google Apps Script web app that writes to her signup Sheet
  // (see apps-script/signup.gs). While it is empty, nothing is locked.
  const INSTAGRAM = "sanjotz";
  // Paste the YouTube explainer link here. Empty hides every "Watch how it works" link.
  const YOUTUBE_URL = "";
  const videoLink = (cls = "") => YOUTUBE_URL ? `<a class="video-link ${cls}" href="${YOUTUBE_URL}" target="_blank" rel="noopener">&#9654; Watch how it works</a>` : "";
  const SIGNUP_URL = "https://script.google.com/macros/s/AKfycbzqys11v-u_qcsbR8PAVnistYHY7W80jo6PZMdwpdAt4LzuRjI-Jcy_mo3kfkgrcMvOGw/exec";
  const EMAIL_KEY = "moneytrail.email";
  const FREE_SIGNALS = 2;
  // Owner link: ?owner=<key> is her private copy of the site, always unlocked. Only the SHA-256 of the key is public.
  const OWNER_HASH = "ec657975e2549daa941677c5337ede00dab83d7bbb3d9162974d0b3fc7987953";
  async function ownerUnlock() {
    try { if (localStorage.getItem(EMAIL_KEY) === "owner") localStorage.removeItem(EMAIL_KEY); } catch { /* private mode */ }
    const key = new URLSearchParams(location.search).get("owner");
    if (!key || !crypto?.subtle) return;
    const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(key));
    const hex = [...new Uint8Array(buf)].map(b => b.toString(16).padStart(2, "0")).join("");
    // Owner mode lives only in this page, so the plain link still shows the signup, even in her browser.
    ownerMode = hex === OWNER_HASH;
    if (ownerMode) document.getElementById("journal-tab")?.removeAttribute("hidden");
  }
  let ownerMode = false;
  try { localStorage.removeItem("moneytrail.portfolio"); } catch { /* she asked for no positions on the site (2026-12-02) */ }
  const unlocked = () => { if (!SIGNUP_URL || ownerMode) return true; try { return !!localStorage.getItem(EMAIL_KEY); } catch { return true; } };

  const cache = {};
  const load = (path, fallback = null) => {
    if (!cache[path]) {
      cache[path] = fetch(`data/${path}`, { cache: "no-cache" })
        .then(r => (r.ok ? r.json() : fallback))
        .catch(() => fallback);
    }
    return cache[path];
  };

  const $ = (sel, el = document) => el.querySelector(sel);
  const view = $("#view");
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const pct = v => (v === null || v === undefined || Number.isNaN(v)) ? `<span class="muted">n/a</span>`
    : `<span class="${v > 0 ? "up" : v < 0 ? "down" : ""}">${v > 0 ? "+" : ""}${Number(v).toFixed(1)}%</span>`;
  const money = v => v == null ? "" : v >= 1e6 ? `$${(v / 1e6).toFixed(1)}M` : v >= 1e3 ? `$${Math.round(v / 1e3)}K` : `$${v}`;
  const tk = t => `<button class="tk" data-tk="${esc(t)}">${esc(t)}</button>`;
  const chip = (text, tone = "") => `<span class="chip ${tone}">${esc(text)}</span>`;
  const NEW = `<span class="new-badge">NEW</span>`;
  const BULL = `<span class="impact bull">▲ Bullish for</span>`, BEAR = `<span class="impact bear">▼ Bearish for</span>`;
  const IMPACT = { helped: ["▲ Bullish", "bull"], hurt: ["▼ Bearish", "bear"], mixed: ["◆ Mixed", "mixed"] };
  const impact = d => { const [txt, cls] = IMPACT[d] || IMPACT.mixed; return `<span class="impact ${cls}">${txt}</span>`; };
  const tkList = arr => (arr || []).filter(Boolean).map(tk).join(" ");
  const sources = list => (list && list.length)
    ? `<div class="src">Sources: ${list.map(s => `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.title || s.url)}</a>`).join(" · ")}</div>` : "";

  function spark(values) {
    if (!values || values.length < 2) return "";
    const w = 300, h = 56, min = Math.min(...values), max = Math.max(...values), span = max - min || 1;
    const pts = values.map((v, i) => `${(i / (values.length - 1)) * w},${h - 4 - ((v - min) / span) * (h - 8)}`).join(" ");
    const up = values[values.length - 1] >= values[0];
    return `<svg class="spark" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" role="img" aria-label="Six month price trend">
      <polyline fill="none" stroke="var(${up ? "--up" : "--down"})" stroke-width="2" points="${pts}" vector-effect="non-scaling-stroke"/></svg>`;
  }

  /* Sortable table. cols: [{key, label, num, render(row)}] */
  // Filter bar for long tables: search, fundamentals, theme, verdict and distance from the buy zone.
  // Choices are remembered per table in this browser.
  const FKEY = name => `moneytrail.filter.${name}`;
  function loadFilter(name) { try { return JSON.parse(localStorage.getItem(FKEY(name)) || "{}"); } catch { return {}; } }
  function saveFilter(name, f) { try { localStorage.setItem(FKEY(name), JSON.stringify(f)); } catch { /* private mode */ } }
  function applyFilter(rows, f) {
    const q = (f.q || "").trim().toLowerCase();
    return rows.filter(r => {
      if (q && ![r.ticker, r.name, ...(r.themes || [])].some(x => String(x || "").toLowerCase().includes(q))) return false;
      if (f.minQ && !(r.quality && r.quality.passed >= +f.minQ)) return false;
      if (f.theme && !(r.themes || []).some(t => t.split(":")[0] === f.theme)) return false;
      if (f.verdict && r.verdict !== f.verdict) return false;
      if (f.near && !(r.zone_dist_pct != null && r.zone_dist_pct <= +f.near)) return false;
      return true;
    });
  }
  function filterBar(name, rows, opts) {
    const f = loadFilter(name);
    const groups = [...new Set(rows.flatMap(r => (r.themes || []).map(t => t.split(":")[0])))].sort();
    const verdicts = [...new Set(rows.map(r => r.verdict).filter(Boolean))].sort();
    const sel = (k, label, options) => `<label class="small">${esc(label)} <select data-f="${k}"><option value="">Any</option>${options.map(([v, t]) => `<option value="${esc(v)}" ${String(f[k] || "") === String(v) ? "selected" : ""}>${esc(t)}</option>`).join("")}</select></label>`;
    return `<div class="filterbar" data-filter="${esc(name)}">
      <input type="search" data-f="q" placeholder="Search ticker, company or theme" value="${esc(f.q || "")}">
      ${rows.some(r => r.quality) ? sel("minQ", "Fundamentals", [["5", "5 of 5"], ["4", "4 or more"], ["3", "3 or more"]]) : ""}
      ${groups.length > 1 ? sel("theme", "Group", groups.map(g => [g, g])) : ""}
      ${opts.verdict && verdicts.length > 1 ? sel("verdict", "Verdict", verdicts.map(v => [v, v])) : ""}
      ${rows.some(r => r.zone_dist_pct != null) ? sel("near", "Price vs buy zone", [["0", "In the zone or under it"], ["3", "Within 3% of the zone"], ["10", "Within 10%"]]) : ""}
      <button type="button" data-f="clear" class="small">Clear</button>
      <span class="small muted" data-count></span></div>`;
  }

  function table(cols, rows, { sortKey = null, desc = true, empty = "Nothing here yet.", filter = null, verdictFilter = false } = {}) {
    const id = "t" + Math.random().toString(36).slice(2, 8);
    const state = { key: sortKey, desc };
    const shown = () => filter ? applyFilter(rows, loadFilter(filter)) : rows;
    const draw = () => {
      const sorted = [...shown()];
      if (state.key) {
        sorted.sort((a, b) => {
          const x = a[state.key], y = b[state.key];
          if (x == null) return 1; if (y == null) return -1;
          const r = typeof x === "number" ? x - y : String(x).localeCompare(String(y));
          return state.desc ? -r : r;
        });
      }
      if (!sorted.length) return `<div class="empty">No rows match these filters.</div>`;
      return `<table><thead><tr>${cols.map(c => `<th data-k="${c.key}" class="${c.num ? "num" : ""}">${esc(c.label)}${state.key === c.key ? (state.desc ? " ↓" : " ↑") : ""}</th>`).join("")}</tr></thead>
        <tbody>${sorted.map(r => `<tr class="${r.new ? "is-new" : ""}">${cols.map(c => `<td class="${c.num ? "num" : ""} ${c.wrap ? "wrap" : ""}">${c.key === "ticker" && r.new ? NEW : ""}${c.render ? c.render(r) : esc(r[c.key])}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
    };
    setTimeout(() => {
      const wrap = document.getElementById(id);
      if (!wrap) return;
      const count = () => { const c = wrap.parentElement?.querySelector(`[data-filter="${filter}"] [data-count]`); if (c) c.textContent = `Showing ${shown().length} of ${rows.length}`; };
      wrap.addEventListener("click", e => {
        const th = e.target.closest("th");
        if (!th) return;
        const k = th.dataset.k;
        state.desc = state.key === k ? !state.desc : true;
        state.key = k;
        wrap.innerHTML = draw();
      });
      if (filter) {
        const bar = wrap.parentElement.querySelector(`[data-filter="${filter}"]`);
        const update = el => {
          const f = loadFilter(filter);
          if (el.dataset.f === "clear") { saveFilter(filter, {}); bar.querySelectorAll("[data-f]").forEach(x => { if (x.tagName !== "BUTTON") x.value = ""; }); }
          else { f[el.dataset.f] = el.value; saveFilter(filter, f); }
          wrap.innerHTML = draw(); count();
        };
        bar?.addEventListener("input", e => { if (e.target.dataset.f) update(e.target); });
        bar?.addEventListener("click", e => { if (e.target.dataset.f === "clear") update(e.target); });
        count();
      }
    });
    if (!rows.length) return `<div class="empty">${esc(empty)}</div>`;
    return `<div>${filter ? filterBar(filter, rows, { verdict: verdictFilter }) : ""}<div class="table-wrap" id="${id}">${draw()}</div></div>`;
  }

  /* ---------- VIX ---------- */
  const VIX_TONE = { Calm: "up", Normal: "", Elevated: "warn", Fear: "down" };
  const vixSpark = (pts, w = 160, h = 36) => {
    if (!pts || pts.length < 2) return "";
    const lo = Math.min(...pts), hi = Math.max(...pts), span = hi - lo || 1;
    const xy = pts.map((v, i) => `${(i / (pts.length - 1) * w).toFixed(1)},${(h - 3 - (v - lo) / span * (h - 6)).toFixed(1)}`);
    return `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" role="img" aria-label="VIX, last 60 days"><polyline fill="none" stroke="currentColor" stroke-width="2" points="${xy.join(" ")}"/></svg>`;
  };
  const vixCard = (v, focus) => !v || v.level == null ? "" : `
    <div class="card vix">
      <div class="vix-top"><div><h4>VIX, the fear gauge</h4>
        <div class="vix-n">${esc(v.level)} ${chip(v.zone, VIX_TONE[v.zone] || "")}</div>
        <div class="small muted">${v.chg_1w == null ? "" : `${v.chg_1w > 0 ? "+" : ""}${esc(v.chg_1w)}% in a week · `}higher than ${esc(v.pct_1y)}% of the past year (range ${esc(v.low_1y)} to ${esc(v.high_1y)}) · ${esc(v.as_of)}</div></div>
        <div class="vix-spark muted">${vixSpark(v.history)}<div class="small muted">last 60 days</div></div></div>
      ${focus !== "swing" ? `<p class="small" style="margin:8px 0 0"><b>Puts:</b> ${esc(v.puts)}</p>` : ""}
      ${focus !== "puts" ? `<p class="small" style="margin:4px 0 0"><b>Swing:</b> ${esc(v.swing)}</p>` : ""}
    </div>`;

  /* ---------- What's new ---------- */
  const tkNew = arr => (arr || []).map(tk).join(" ");
  const whatsNew = c => {
    if (!c) return "";
    const rows = [
      [c.buy_zone?.length, "Moved into the buy zone", (c.buy_zone || []).map(x => `<span class="wn-item">${tk(x.ticker)} <span class="small muted">was ${esc(x.was)}</span></span>`).join("")],
      [c.swing?.length, "New swing setups", tkNew(c.swing)],
      [c.csp?.length, "New put setups", tkNew(c.csp)],
      [c.csp_ideas?.length, "New put ideas from the brief", tkNew(c.csp_ideas)],
      [c.lineup?.length, "New in the Lineup top 30", tkNew(c.lineup)],
      [c.insiders?.length, "New insider buying", tkNew(c.insiders)],
      [c.congress?.length, "New Congress buying", tkNew(c.congress)],
      [c.swing_dropped?.length, "Dropped off swing setups", tkNew(c.swing_dropped)],
    ].filter(r => r[0]);
    const themes = [...(c.themes || []), ...(c.innovations || []).map(t => ({ ...t, id: null, ind: t.id })), ...(c.countries || []).map(t => ({ ...t, id: null, cty: t.id }))].map(t => `<div class="wn-row"><div class="wn-label">${NEW} <a href="${t.cty ? `#/country/${esc(t.cty)}` : t.ind ? `#/industry/${esc(t.ind)}` : `#/theme/${esc(t.id)}`}">${esc(t.name)}</a></div><div class="small">${esc(t.what)}${t.date ? ` <span class="muted">(${esc(t.date)})</span>` : ""}${t.for_you ? `<div class="for-you"><b>For you:</b> ${esc(t.for_you)}</div>` : ""}</div></div>`);
    if (!rows.length && !themes.length) return `<div class="card whats-new quiet"><h3>What's new</h3><p class="small muted">Nothing new since the last brief. Same names, same setups.</p></div>`;
    return `<div class="card whats-new"><h3>What changed since the last brief</h3>
      ${rows.map(([, label, html]) => `<div class="wn-row"><div class="wn-label">${esc(label)}</div><div>${html}</div></div>`).join("")}
      ${themes.length ? `<div class="wn-sub">Theme, innovation and world news</div>${themes.join("")}` : ""}
      <p class="small muted" style="margin:8px 0 0">The ${NEW} tag marks only what changed. Anything without it was already here yesterday.</p></div>`;
  };

  /* A signal is new unless yesterday's brief covered the same story. The brief can say so itself
     (is_new, since_yesterday); older briefs fall back to matching tickers and title words. */
  const STOP = new Set("the a an and or of to in on for with is are as at by its it from this that be after into up down out over than more new".split(" "));
  const words = t => new Set(String(t).toLowerCase().replace(/[^a-z0-9 ]/g, " ").split(/\s+/).filter(w => w.length > 2 && !STOP.has(w)));
  const sigTk = s => new Set([...(s.beneficiaries || []), ...(s.hurt || [])]);
  function repeatOf(s, prev) {
    if (!prev) return null;
    const w = words(s.title), t = sigTk(s);
    return (prev.signals || []).find(p => {
      const pw = words(p.title), pt = sigTk(p);
      const sharedW = [...w].filter(x => pw.has(x)).length, sharedT = [...t].filter(x => pt.has(x)).length;
      return sharedT >= 2 || sharedW >= 3 || (sharedT >= 1 && sharedW >= 2);
    }) || null;
  }
  const isNewSignal = (s, prev) => s.is_new != null ? !!s.is_new : !!prev && !repeatOf(s, prev);
  const sameNote = (a, prev, key) => (prev?.[key] || []).some(p => key === "calendar"
    ? p.date === a.date && words(p.event).size && [...words(a.event)].filter(x => words(p.event).has(x)).length >= 2
    : p.who === a.who && [...words(a.what)].filter(x => words(p.what).has(x)).length >= 3);

  /* ---------- Cycle (Ray Dalio's framework) ---------- */
  const cycleCard = c => !c ? "" : `
    <div class="section-head"><div><h2>Where we are in the cycle</h2>
      <span class="muted small">Read with Ray Dalio's framework: four seasons, debt cycles and the big cycle. <a href="#/method">How this works</a></span></div></div>
    <div class="card cycle">
      <div class="chips" style="margin-bottom:8px">${chip(`Season: ${c.quadrant}`, "warn")}</div>
      <p class="small">${esc(c.quadrant_why)}</p>
      <div class="grid g3 cycle-grid">
        <div><h4>Short term debt cycle</h4><p class="small">${esc(c.short_term_debt_cycle)}</p></div>
        <div><h4>Long term debt cycle</h4><p class="small">${esc(c.long_term_debt_cycle)}</p></div>
        <div><h4>Big cycle</h4><p class="small">${esc(c.big_cycle)}</p></div>
      </div>
      <div class="grid g2" style="margin-top:10px">
        <div><h4>${impact("helped")} Tailwinds</h4><ul class="small">${(c.tailwinds || []).map(x => `<li>${esc(x)}</li>`).join("")}</ul></div>
        <div><h4>${impact("hurt")} Headwinds</h4><ul class="small">${(c.headwinds || []).map(x => `<li>${esc(x)}</li>`).join("")}</ul></div>
      </div>
      ${(c.history || []).length ? `<h4 style="margin-top:12px">History rhymes</h4>${c.history.map(h => `
        <div class="wn-row"><div class="wn-label small">${esc(h.when)}</div><div class="small">${esc(h.what)} <b>Lesson:</b> ${esc(h.lesson)}${h.source ? ` <a class="muted" href="${esc(h.source.url)}" target="_blank" rel="noopener">source</a>` : ""}</div></div>`).join("")}` : ""}
      ${c.differences ? `<p class="small"><b>What is different this time:</b> ${esc(c.differences)}</p>` : ""}
      ${c.for_you ? `<div class="for-you"><b>Why it matters to you:</b> ${esc(c.for_you)}</div>` : ""}
      <p class="small" style="margin-top:8px"><a href="#/macro">Full macro view: history, recession odds and what likely does well →</a></p>
      ${c.principle ? `<div class="principle"><b>Principle of the day:</b> "${esc(c.principle.text ?? c.principle)}" <span class="muted">Ray Dalio</span><div class="small">${esc(c.principle.applied ?? "")}</div></div>` : ""}
    </div>`;

  /* ---------- Today ---------- */
  /* ---------- Your call: log a read before seeing the desk check, scored weekly ---------- */
  const CALLS_KEY = "moneytrail.calls";
  const loadCalls = () => { try { return JSON.parse(localStorage.getItem(CALLS_KEY) || "[]"); } catch { return []; } };
  const saveCalls = c => { try { localStorage.setItem(CALLS_KEY, JSON.stringify(c)); } catch { /* private mode */ } };
  let callDay = null;  // the close the Act today cards are from
  const findCall = (day, t) => loadCalls().find(x => x.date === day && x.ticker === t);
  function callBox(c, n) {
    if (!ownerMode || !callDay || c.kind === "alert") return null;
    const mine = findCall(callDay, c.ticker);
    if (mine && n?.decision && mine.desk !== n.decision) {  // remember the desk's answer next to hers
      const all = loadCalls(); const x = all.find(y => y.date === callDay && y.ticker === c.ticker); x.desk = n.decision; saveCalls(all);
    }
    if (mine) return { html: `<div class="small" style="margin:8px 0 0">${chip(`Your call: ${mine.call}`, mine.call === "Take" ? "up" : mine.call === "Pass" ? "down" : "warn")}
      ${n?.decision ? (n.decision === mine.call ? `<span class="muted">Same as the desk.</span>` : `<span class="muted">The desk said ${esc(n.decision)}.</span>`) : ""}</div>`, reveal: true };
    return { html: `<div class="your-call" data-call-ticker="${esc(c.ticker)}" data-call-setup="${esc(c.setup)}" data-call-price="${esc(c.price)}"
      data-call-trigger="${esc(c.trigger ?? "")}" data-call-stop="${esc(c.stop ?? "")}" data-call-kind="${esc(c.kind)}">
      <b class="small">Your call first:</b> <button data-call="Take">Take</button><button data-call="Wait">Wait</button><button data-call="Pass">Pass</button>
      <span class="small muted">The desk check shows after you log your read.</span></div>`, reveal: false };
  }
  function wireCalls(brief) {
    view.addEventListener("click", e => {
      const b = e.target.closest("[data-call]"); if (!b) return;
      const box = b.closest(".your-call"); if (!box || !callDay) return;
      const d = box.dataset, note = (brief?.trade_cards || []).find(x => x.ticker === d.callTicker);
      const all = loadCalls().filter(x => !(x.date === callDay && x.ticker === d.callTicker));
      all.push({ date: callDay, ticker: d.callTicker, setup: d.callSetup, kind: d.callKind, call: b.dataset.call,
        desk: note?.decision || null, price: +d.callPrice, trigger: d.callTrigger ? +d.callTrigger : null,
        stop: d.callStop ? +d.callStop : null, logged: new Date().toISOString() });
      saveCalls(all);
      route();
    });
  }
  const isoWeek = d => { const x = new Date(d + "T12:00:00Z"); const day = (x.getUTCDay() + 6) % 7; x.setUTCDate(x.getUTCDate() - day + 3);
    const first = new Date(Date.UTC(x.getUTCFullYear(), 0, 4)); return `${x.getUTCFullYear()}-W${String(1 + Math.round(((x - first) / 864e5 - 3 + ((first.getUTCDay() + 6) % 7)) / 7)).padStart(2, "0")}`; };
  function callOutcome(cl, sc, market) {
    // Swings: the scorecard grades every Act today card by her rule. Long term: the move since the call.
    const g = (sc.calls || []).find(x => x.type === "card" && x.ticker === cl.ticker && x.date === cl.date);
    if (g && ["win", "loss"].includes(g.status)) return { done: true, r: g.result_r, won: g.status === "win", text: `${g.status}, ${g.result_r}R` };
    if (g && g.status === "never_triggered") return { done: true, r: 0, won: false, text: "never triggered" };
    const px = market[cl.ticker]?.price;
    if (cl.kind === "long" && px && cl.price) { const m = 100 * (px / cl.price - 1); return { done: false, move: m, text: `${m >= 0 ? "+" : ""}${m.toFixed(1)}% since` }; }
    return { done: false, text: g ? "open" : "not graded yet" };
  }
  async function callsSection() {
    const calls = loadCalls();
    if (!calls.length) return `<div class="section-head"><h3>Your calls</h3></div><p class="muted">No calls logged yet. On the Today page, each Act today card asks for your read (Take, Wait or Pass) before it shows the desk check.</p>`;
    const [sc, market] = await Promise.all([load("scorecard.json", { calls: [] }), load("market.json", {})]);
    const weeks = {};
    calls.forEach(c => { (weeks[isoWeek(c.date)] ||= []).push({ ...c, out: callOutcome(c, sc, market) }); });
    const rows = Object.entries(weeks).sort((a, b) => b[0].localeCompare(a[0])).map(([w, cs]) => {
      const withDesk = cs.filter(c => c.desk), agree = withDesk.filter(c => c.desk === c.call).length;
      const takes = cs.filter(c => c.call === "Take" && c.out.done), takeR = takes.length ? (takes.reduce((a, c) => a + (c.out.r || 0), 0) / takes.length).toFixed(2) : null;
      const passes = cs.filter(c => c.call !== "Take" && c.out.done), saved = passes.filter(c => !c.out.won).length, missed = passes.filter(c => c.out.won).length;
      return `<tr><td>${esc(w)}</td><td class="num">${cs.length}</td><td class="num">${withDesk.length ? `${agree} of ${withDesk.length}` : "n/a"}</td>
        <td class="num">${takes.length ? `${takes.length}, ${takeR}R avg` : "none finished"}</td><td class="num">${passes.length ? `${saved} kept you out, ${missed} missed a winner` : "none finished"}</td></tr>`;
    }).join("");
    const recent = [...calls].sort((a, b) => b.date.localeCompare(a.date)).slice(0, 20).map(c => { const o = callOutcome(c, sc, market); return `<tr><td>${esc(c.date)}</td><td>${tk(c.ticker)}</td><td class="small">${esc(c.setup)}</td><td>${chip(c.call, c.call === "Take" ? "up" : c.call === "Pass" ? "down" : "warn")}</td><td>${esc(c.desk || "n/a")}</td><td class="small">${esc(o.text)}</td></tr>`; }).join("");
    return `<div class="section-head"><h3>Your calls, scored weekly</h3></div>
      <p class="small muted">Agreement with the desk shows whether you read charts the same way. The outcome is what decides who was right: Take calls are graded by her swing rule (R from the fill); Wait and Pass calls score when the trade lost or never triggered, and count as a missed winner when it hit the target. Long term calls show the move since the call.</p>
      <div class="table-wrap"><table><thead><tr><th>Week</th><th class="num">Calls</th><th class="num">Agreed with desk</th><th class="num">Your Takes</th><th class="num">Your Waits and Passes</th></tr></thead><tbody>${rows}</tbody></table></div>
      <div class="table-wrap" style="margin-top:10px"><table><thead><tr><th>Date</th><th>Ticker</th><th>Setup</th><th>You</th><th>Desk</th><th>Outcome</th></tr></thead><tbody>${recent}</tbody></table></div>`;
  }

  /* ---------- Risk box: open risk, group cap, weekly limit, cooling off (her journal, in this browser) ---------- */
  const OPEN_RISK_CAP = 5, GROUP_CAP = 2, WEEKLY_TRADES = 2, LOSS_STREAK = 3, COOL_DAYS = 7;
  function riskState(market) {
    const a = getAcct(), j = loadJournal();
    const open = j.trades.filter(t => !t.closed);
    const riskOf = t => t.kind === "stock" && t.shares && t.entry > t.stop ? t.shares * (t.entry - t.stop) : 0;
    const openRiskPct = a.size ? 100 * open.reduce((x, t) => x + riskOf(t), 0) / a.size : 0;
    const groups = {};
    open.forEach(t => { const g = market[t.ticker]?.group; if (g) groups[g] = (groups[g] || 0) + 1; });
    const wk = isoWeek(new Date().toISOString().slice(0, 10));
    const thisWeek = j.trades.filter(t => t.opened && isoWeek(t.opened) === wk && t.kind === "stock").length;
    const closed = j.trades.filter(t => t.closed && t.kind === "stock" && t.entry > t.stop).sort((x, y) => x.closed.date.localeCompare(y.closed.date));
    const last3 = closed.slice(-LOSS_STREAK);
    const streak = last3.length === LOSS_STREAK && last3.every(t => t.closed.price < t.entry);
    const coolUntil = streak ? new Date(new Date(last3[last3.length - 1].closed.date).getTime() + COOL_DAYS * 864e5).toISOString().slice(0, 10) : null;
    const cooling = coolUntil && coolUntil > new Date().toISOString().slice(0, 10);
    return { a, openRiskPct, groups, thisWeek, cooling, coolUntil, openCount: open.length };
  }
  function riskBox(market) {
    if (!ownerMode || !market) return "";
    const r = riskState(market);
    const line = (ok, text) => `<li>${ok ? "✓" : "✗"} ${text}</li>`;
    return `<div class="card" style="margin-bottom:16px"><h4 style="margin-top:0">Your risk today</h4>
      <ul class="checks small">
        ${line(r.openRiskPct < OPEN_RISK_CAP, `Open risk: ${r.openRiskPct.toFixed(1)}% of the account if every stop hits (cap ${OPEN_RISK_CAP}%). Room for about ${Math.max(0, Math.floor((OPEN_RISK_CAP - r.openRiskPct) / r.a.risk))} more trade(s) at ${r.a.risk}% each.`)}
        ${line(!Object.values(r.groups).some(n => n >= GROUP_CAP), Object.keys(r.groups).length ? `Groups held: ${Object.entries(r.groups).map(([g, n]) => `${esc(g)} ${n}`).join(", ")} (max ${GROUP_CAP} per group).` : `No open positions in any group (max ${GROUP_CAP} per group).`)}
        ${line(r.thisWeek < WEEKLY_TRADES, `New trades this week: ${r.thisWeek} of ${WEEKLY_TRADES} while you are learning.`)}
        ${line(!r.cooling, r.cooling ? `Three losses in a row: no new entries until ${r.coolUntil}. Review the three trades instead.` : `No losing streak (${LOSS_STREAK} losses in a row pauses new entries for a week).`)}
      </ul><p class="small muted" style="margin:0">From your journal, in this browser only. Account size and risk per trade are set on the Setups tab.</p></div>`;
  }
  function riskWarnings(t, riskPct, market) {
    if (!ownerMode || !market) return [];
    const r = riskState(market), out = [], g = market[t]?.group;
    if (r.openRiskPct + riskPct > OPEN_RISK_CAP) out.push(`This trade would take open risk to ${(r.openRiskPct + riskPct).toFixed(1)}%, over your ${OPEN_RISK_CAP}% cap.`);
    if (g && (r.groups[g] || 0) >= GROUP_CAP) out.push(`You already hold ${r.groups[g]} in ${g} (max ${GROUP_CAP}).`);
    if (r.thisWeek >= WEEKLY_TRADES) out.push(`You have used your ${WEEKLY_TRADES} new trades this week.`);
    if (r.cooling) out.push(`Cooling off after 3 losses until ${r.coolUntil}.`);
    return out;
  }

  /* ---------- Top 3: one score across every list ---------- */
  let MARKET_NOW = null;
  const PART_LABEL = { edge: "Setup edge", strength: "Strength (RS)", group: "Group rank", volume: "Buyers' volume", fundamentals: "Fundamentals", smart_money: "Smart money", distance: "Close to a buy" };
  function scoreLine(i) {
    return `<details class="small" style="margin:6px 0 0"><summary><b>Score ${i.score}</b> of 100 · RS ${i.rs_rating ?? "n/a"}${i.group ? ` · ${esc(i.group)} (group #${i.group_rank})` : ""}</summary>
      <ul class="checks">${Object.entries(i.parts).map(([k, v]) => `<li>${esc(PART_LABEL[k] || k)}: ${v}</li>`).join("")}</ul></details>`;
  }
  function ideaCard(i, notes) {
    if (i.card) {
      const tier = i.label === "Act today" ? "act" : "ready";
      const html = tradeCard(i.card, tier, notes).replace('<div class="chips">', `<div class="chips">${chip(`Score ${i.score}`, "accent")} `);
      const end = html.lastIndexOf("</div>");
      return html.slice(0, end) + scoreLine(i) + html.slice(end);
    }
    return `<div class="card trade${i.blocked?.length ? " is-blocked" : ""}"><div class="chips">${chip(i.label, "accent")} ${chip(`Score ${i.score}`, "accent")}${i.setup ? ` ${chip(i.setup)}` : ""}</div>
      <h3 style="margin:8px 0 4px">${tk(i.ticker)} ${tvLink(i.ticker)}</h3>
      ${i.blocked?.length ? `<div class="note" style="margin:6px 0"><b>Why not today:</b> ${i.blocked.map(esc).join(" ")}</div>` : ""}
      ${i.what ? `<p class="small" style="margin:4px 0"><b>What:</b> ${esc(i.what)}</p>` : ""}
      ${i.plan ? `<p class="small" style="margin:4px 0"><b>Plan:</b> ${esc(i.plan)}</p>` : ""}
      ${i.level ? `<div class="levels">${`<div class="level"><div class="n">Level</div><div class="v">${esc(i.level)}</div></div>`}${i.stop ? `<div class="level"><div class="n">Stop</div><div class="v">${esc(i.stop)}</div></div>` : ""}</div>` : ""}
      ${scoreLine(i)}</div>`;
  }
  function topBlock(a, brief) {
    if (!a?.top) return "";
    callDay = a.as_of;
    const notes = Object.fromEntries((brief?.trade_cards || []).map(n => [n.ticker, n]));
    const more = a.more || [];
    return `<div class="section-head"><div><h2>Top ${a.top.length} today</h2><span class="muted small">Every list ranked on one score: setup edge, strength, group, buyers' volume, fundamentals, smart money and how close it is to a buy. Triggered and allowed ideas come first. Most days the right number of trades is one or none.</span></div></div>
      ${a.top.length ? `<div class="grid g2">${a.top.map(i => ideaCard(i, notes)).join("")}</div>` : `<div class="card"><p class="muted" style="margin:0">No ideas today.</p></div>`}
      ${more.length ? `<details class="ready-block"><summary><b>Next ${more.length} by score</b></summary>
        <div class="table-wrap" style="margin-top:10px"><table><thead><tr><th>Ticker</th><th class="num">Score</th><th>Where</th><th>Setup</th><th class="num">RS</th><th>Group</th><th>Blocked</th><th></th></tr></thead><tbody>
        ${more.map(i => `<tr><td>${tk(i.ticker)}</td><td class="num"><b>${i.score}</b></td><td class="small">${esc(i.label)}</td><td class="small">${esc(i.setup || "")}</td><td class="num">${i.rs_rating ?? ""}</td><td class="small">${esc(i.group || "")}${i.group_rank ? ` #${i.group_rank}` : ""}</td><td class="wrap small muted">${esc((i.blocked || [])[0] || "")}</td><td>${tvLink(i.ticker)}</td></tr>`).join("")}</tbody></table></div></details>` : ""}`;
  }
  function groupsBlock(a) {
    const g = a?.groups || []; if (!g.length) return "";
    return `<details class="ready-block"><summary><b>Group strength</b> <span class="muted small">median RS rating of each group's stocks. Buy leaders in the top groups.</span></summary>
      <div class="table-wrap" style="margin-top:10px"><table><thead><tr><th class="num">Rank</th><th>Group</th><th class="num">Median RS</th><th class="num">Stocks</th></tr></thead><tbody>
      ${g.map(r => `<tr><td class="num">${r.rank}</td><td>${esc(r.group)}</td><td class="num">${r.rs}</td><td class="num">${r.members}</td></tr>`).join("")}</tbody></table></div></details>`;
  }

  /* ---------- Act today: the market gate and trade cards ---------- */
  const GATE_TONE = { green: "up", yellow: "warn", red: "down" };
  function gateBanner(g) {
    if (!g) return "";
    return `<div class="card mkt-gate mkt-gate-${esc(g.color)}">
      <div class="chips">${chip(`Market gate: ${g.color}`, GATE_TONE[g.color] || "warn")}</div>
      <p style="margin:8px 0 4px"><b>${esc(g.text)}</b></p>
      <p class="small muted" style="margin:0">${(g.why || []).map(esc).join(" ")}</p>
      <div class="grid g2" style="margin-top:10px">${(g.indexes || []).map(ix => `<div class="small"><b>${esc(ix.index)}</b> ${esc(ix.price)} · ${esc(ix.trend || "")}${ix.from_high_pct != null ? ` · ${esc(ix.from_high_pct)}% from its high` : ""}
        <ul class="checks">${(ix.watch || []).map(w => `<li>${esc(w)}</li>`).join("")}</ul></div>`).join("")}</div></div>`;
  }
  function planLevels(c) {
    const cell = (n, v) => v == null ? "" : `<div class="level"><div class="n">${esc(n)}</div><div class="v">${esc(v)}</div></div>`;
    if (c.kind === "long") return `<div class="levels">${cell("Buy point", c.trigger)}${cell("Zone", `${c.zone_low} to ${c.zone_high}`)}${cell("Thesis breaks under", c.stop)}${cell("Price", c.price)}</div>`;
    return `<div class="levels">${cell("Trigger", c.trigger)}${cell("Stop", c.stop != null ? `${c.stop} (${c.risk_pct}%${c.stop_atr != null ? `, ${c.stop_atr} ATR` : ""})` : null)}${cell("Target 2R", c.target_2r)}${cell("Target 3R", c.target_3r)}${cell("Hold", c.hold)}${cell("Price", c.price)}</div>`;
  }
  const DECISION_TONE = { "Take it": "up", "Pass": "down", "Wait": "warn" };
  function deskNote(n) {
    if (!n) return "";
    return `<div class="for-you" style="margin:8px 0"><b>Desk check${n.decision ? `: ${esc(n.decision)}` : ""}.</b> ${esc(n.why || "")}
      ${n.chart_read ? `<div class="small" style="margin-top:4px"><b>Chart read:</b> ${esc(n.chart_read)}</div>` : ""}
      ${n.earnings ? `<div class="small muted">Earnings: ${esc(n.earnings)}</div>` : ""}</div>`;
  }
  function tradeCard(c, tier, notes = {}) {
    if (c.kind === "alert") return `<div class="card trade"><div class="chips">${chip("Act", "down")} ${chip(c.setup, "accent")}</div>
      <p style="margin:8px 0 0"><b>${tk(c.ticker)}</b> ${esc(c.action)}</p></div>`;
    const blocked = (c.blocked || []).length;
    const n = notes[c.ticker];
    const hidden = ownerMode && tier === "act" && callDay && c.kind !== "alert" && !findCall(callDay, c.ticker);
    const state = (blocked ? chip("Blocked", "down") : tier === "act" ? chip("Act today", "up") : chip("Get ready", "warn"))
      + (n?.decision && !hidden ? ` ${chip(n.decision, DECISION_TONE[n.decision] || "warn")}` : "");
    const f = c.fundamentals || {};
    const fl = (f.lines || []).map(x => `<li>${x.ok === null ? "?" : x.ok ? "✓" : "✗"} ${esc(x.name)}: <span class="muted">${esc(x.value ?? "unknown")}</span></li>`).join("");
    return `<div class="card trade${blocked ? " is-blocked" : ""}">
      <div class="chips">${state} ${chip(c.setup, "accent")}${(c.also_fits || []).length ? ` <span class="small muted">also fits: ${esc(c.also_fits.join(", "))}</span>` : ""}</div>
      <h3 style="margin:8px 0 4px">${tk(c.ticker)} ${tvLink(c.ticker)} <span class="small muted">${c.verdict ? `Long term verdict: ${esc(c.verdict)}` : ""}</span></h3>
      <p style="margin:0 0 6px"><b>${esc(c.action)}</b></p>
      ${(() => { const cb = tier === "act" ? callBox(c, notes[c.ticker]) : null; return cb ? cb.html + (cb.reveal ? deskNote(notes[c.ticker]) : "") : deskNote(notes[c.ticker]); })()}
      ${blocked ? `<div class="note" style="margin:6px 0"><b>Why not today:</b> ${c.blocked.map(esc).join(" ")}</div>` : ""}
      <p class="small" style="margin:4px 0"><b>Why this setup:</b> ${esc(c.evidence)} <span class="muted">${esc(c.status)}</span></p>
      ${planLevels(c)}
      ${c.stop_note ? `<p class="small muted" style="margin:6px 0 0"><b>Stop rule:</b> 2 to 3 ATR under the entry. ${esc(c.stop_note)} Shares are sized so a stop out loses your set risk per trade. Past 12% away the trade is skipped.</p>` : ""}
      ${sizingLine(c)}
      ${c.history ? `<p class="small muted" style="margin:8px 0 0">${esc(c.history)}</p>` : ""}
      <p class="small" style="margin:10px 0 2px"><b>Option version:</b> ${esc(c.option?.put)}${c.option?.cc ? ` ${esc(c.option.cc)}` : ""}</p>
      ${MARKET_NOW && MARKET_NOW[c.ticker]?.rs_rating ? `<p class="small" style="margin:2px 0"><b>Strength:</b> RS ${MARKET_NOW[c.ticker].rs_rating} of 99${MARKET_NOW[c.ticker].group ? ` · ${esc(MARKET_NOW[c.ticker].group)}, group #${MARKET_NOW[c.ticker].group_rank} of ${MARKET_NOW[c.ticker].groups}` : ""}</p>` : ""}
      <p class="small muted" style="margin:2px 0">Earnings: ${c.earnings ? `${esc(c.earnings)} (${esc(c.earnings_days)} days)` : "no date found, check before trading"}${c.rs_3m != null ? ` · vs S&P 500 over 3 months: ${pct(c.rs_3m)}` : ""}</p>
      ${c.thesis_broken_if ? `<p class="small muted" style="margin:2px 0">Thesis breaks if: ${esc(c.thesis_broken_if)}</p>` : ""}
      ${f.warning ? `<div class="note" style="margin:6px 0">${esc(f.warning)}</div>` : ""}
      <details class="small"><summary>Fundamentals: ${esc(f.summary || "n/a")}</summary><ul class="checks">${fl}</ul></details>
    </div>`;
  }
  function actionsBlock(a, brief) {
    if (!a) return "";
    callDay = a.as_of;
    const notes = Object.fromEntries((brief?.trade_cards || []).map(n => [n.ticker, n]));
    const act = a.act || [], ready = a.ready || [];
    return `
      <div class="section-head"><div><h2>Act today</h2><span class="muted small">${esc(a.summary)} Data as of ${esc(a.as_of || "n/a")} close.</span></div></div>
      ${act.length ? `<div class="grid g2">${act.map(c => tradeCard(c, "act", notes)).join("")}</div>` : `<div class="card"><p class="muted" style="margin:0">Nothing to act on today. That is a fine answer: no setup fired on the last close.</p></div>`}
      ${(a.more_triggered || []).length ? `<p class="small muted">Also triggered, lower ranked: ${tkList(a.more_triggered)}</p>` : ""}
      ${ready.length ? `<details class="ready-block" ${act.length ? "" : "open"}><summary><b>Get ready (${ready.length})</b> <span class="muted small">within 2% of a trigger. Set alerts, no action yet.</span></summary>
        <div class="grid g2" style="margin-top:10px">${ready.map(c => tradeCard(c, "ready", notes)).join("")}</div>
        ${(a.more_ready || []).length ? `<p class="small muted">Also close: ${tkList(a.more_ready)}</p>` : ""}</details>` : ""}
      <p class="small muted">Watching ${esc(a.watching)} other setups that are not close. <a href="#/setups">All setups</a> · <a href="#/scorecard">Scorecard</a></p>`;
  }

  /* ---------- TradingView links, to-do list, breakouts holding ---------- */
  const tvLink = t => t ? `<a class="tv-link" href="https://www.tradingview.com/chart/?symbol=${encodeURIComponent(t)}" target="_blank" rel="noopener" title="Open ${esc(t)} in TradingView">Chart ↗</a>` : "";
  const TODO_KEY = d => `moneytrail.todo.${d}`;
  const todoDone = d => { try { return new Set(JSON.parse(localStorage.getItem(TODO_KEY(d)) || "[]")); } catch { return new Set(); } };
  const hashText = t => { let h = 0; for (const c of t) h = (h * 31 + c.charCodeAt(0)) | 0; return String(h); };
  const TODO_LABEL = { market: ["Market", "warn"], decide: ["Decide", "up"], position: ["Your position", "down"], check: ["Check", "warn"], chart: ["Open chart", "accent"], alert: ["Set alert", ""] };
  function todoBlock(a, brief, jctx) {
    if (!a?.todo) return "";
    const notes = Object.fromEntries((brief?.trade_cards || []).map(n => [n.ticker, n]));
    const items = [];
    if (ownerMode && jctx) {
      loadJournal().trades.filter(t => !t.closed).forEach(t => {
        coach(t, jctx.market[t.ticker]?.price, jctx).filter(c => c.tone).forEach(c => items.push({ kind: "position", ticker: t.ticker, text: `${t.ticker}: ${c.text}` }));
      });
    }
    const dow = new Date().getDay();
    if (ownerMode && (dow === 6 || dow === 0)) items.push({ kind: "check", ticker: null, text: "Weekly review, 30 minutes: your calls against the desk (Journal), each closed trade's lesson, the scorecard by setup, and one rule to keep or change." });
    a.todo.forEach(i => {
      const n = i.kind === "decide" && notes[i.ticker] && !(ownerMode && !findCall(a.as_of, i.ticker)) && notes[i.ticker];
      items.push(n ? { ...i, text: `${i.ticker}: the desk check says ${n.decision}. ${n.why}` } : i);
    });
    const done = todoDone(a.as_of);
    return `<div class="card todo" data-todo-day="${esc(a.as_of)}" style="margin-bottom:16px">
      <h3 style="margin:0 0 4px">Today's to-do</h3>
      <p class="small muted" style="margin:0 0 10px">In order. Tick each one off as you go (saved in this browser). "Chart ↗" opens the stock in TradingView: add the Money Trail Setup Levels indicator to see the levels.</p>
      <ol class="todo-list">${items.map(i => { const h = hashText(i.text); const [lab, tone] = TODO_LABEL[i.kind] || ["", ""]; return `
        <li class="${done.has(h) ? "done" : ""}"><label><input type="checkbox" data-todo="${h}" ${done.has(h) ? "checked" : ""}>
          ${chip(lab, tone)} <span>${esc(i.text)}</span></label> ${tvLink(i.ticker)}</li>`; }).join("")}</ol></div>`;
  }
  function wireTodo() {
    const box = view.querySelector(".todo"); if (!box) return;
    box.addEventListener("change", e => {
      const h = e.target.dataset.todo; if (!h) return;
      const d = box.dataset.todoDay, done = todoDone(d);
      e.target.checked ? done.add(h) : done.delete(h);
      try { localStorage.setItem(TODO_KEY(d), JSON.stringify([...done])); } catch { /* private mode */ }
      e.target.closest("li").classList.toggle("done", e.target.checked);
    });
  }
  function screensBlock(a) {
    const sc = a?.screens; if (!sc) return "";
    const names = Object.keys(sc); if (!names.length) return "";
    const total = names.reduce((n, k) => n + sc[k].length, 0);
    return `<details class="ready-block"><summary><b>From your screens (${total})</b> <span class="muted small">your TradingView screens, checked against the exact rules. A match is a candidate only: it is a trade only when its card says so.</span></summary>
      ${names.map(k => `<h4 style="margin:12px 0 6px">${esc(k)} <span class="small muted">(${sc[k].length})</span></h4>
        ${sc[k].length ? `<div class="table-wrap"><table><thead><tr><th>Ticker</th><th class="num">Price</th><th>Where it stands</th><th>Why it matched</th><th></th></tr></thead><tbody>
        ${sc[k].slice(0, 40).map(r => `<tr><td>${tk(r.ticker)}${r.tradingview ? "" : ` <span class="small muted">dashboard only</span>`}</td><td class="num">${esc(r.price ?? "")}</td>
          <td class="wrap small">${r.tier ? chip(r.tier, r.tier === "Act today" ? "up" : "accent") + " " : ""}${esc(r.status)}${r.liquid ? "" : ` ${chip("Thin or under $15", "down")}`}</td>
          <td class="wrap small muted">${esc(r.why)}</td><td>${tvLink(r.ticker)}</td></tr>`).join("")}</tbody></table></div>` : `<p class="small muted">No matches today.</p>`}`).join("")}</details>`;
  }
  function volumeBlock(a) {
    const ev = a?.volume_events || [], sm = a?.volume_summary;
    if (!ev.length && !sm?.done) return "";
    return `<details class="ready-block"><summary><b>High volume tracker (${ev.length} open)</b> <span class="muted small">Stage 2 names that traded 2x+ their average volume on an up day, followed for 50 sessions against the S&amp;P 500. A live test of the high volume return premium (Gervais, Kaniel and Mingelgrin, 2001).</span></summary>
      <p class="small" style="margin:8px 0">${sm?.done ? `<b>Record so far:</b> ${sm.done} finished, ${sm.beat_spy} beat the S&amp;P 500, average ${sm.avg_vs_spy_pct > 0 ? "+" : ""}${sm.avg_vs_spy_pct}% versus it. ${sm.done < 20 ? "Under 20 is too few to judge." : ""}` : "No events have finished their 50 sessions yet."}</p>
      ${ev.length ? `<div class="table-wrap"><table><thead><tr><th>Ticker</th><th>Volume day</th><th class="num">Volume</th><th class="num">Sessions</th><th class="num">Since</th><th class="num">Vs S&amp;P 500</th><th></th></tr></thead><tbody>
      ${ev.map(e => `<tr><td>${tk(e.ticker)}</td><td>${esc(e.date)}</td><td class="num">${e.volume_ratio}x</td><td class="num">${e.sessions ?? 0} of 50</td><td class="num">${e.return_pct != null ? pct(e.return_pct) : ""}</td><td class="num">${e.vs_spy_pct != null ? pct(e.vs_spy_pct) : ""}</td><td>${tvLink(e.ticker)}</td></tr>`).join("")}</tbody></table></div>` : ""}
      <p class="small muted">A volume day is a reason to watch, not a buy. It becomes a trade only through a card, with the gate and every rule.</p></details>`;
  }
  function holdingBlock(a) {
    const h = a?.holding || [];
    if (!h.length) return "";
    return `<details class="ready-block" open><summary><b>Breakouts holding (${h.length})</b> <span class="muted small">closed over a box or range and still holding above the old ceiling, which should now be support. Buy idea: a pullback that holds the level.</span></summary>
      <div class="table-wrap" style="margin-top:10px"><table><thead><tr><th>Ticker</th><th class="num">Price</th><th class="num">New floor</th><th class="num">Above it</th><th class="num">Stop</th><th>Breakout</th><th>Fundamentals</th><th>Verdict</th><th></th></tr></thead>
      <tbody>${h.map(r => `<tr><td>${tk(r.ticker)}</td><td class="num">${esc(r.price)}</td><td class="num"><b>${esc(r.level)}</b></td><td class="num">${r.above_pct}%</td><td class="num">${esc(r.stop)}</td>
        <td class="wrap small">${esc(r.broke_on)}, ${esc(r.rvol)}x volume ${r.confirmed ? chip("Confirmed", "up") : chip("Light volume", "warn")}${r.after_drop ? ` <span class="muted">after a big drop</span>` : ""}</td>
        <td class="small">${esc(r.quality || "n/a")}</td><td class="small">${esc(r.verdict || "")}</td><td>${tvLink(r.ticker)}</td></tr>`).join("")}</tbody></table></div>
      <p class="small muted">Light volume breakouts fail more often: the safer entry is the pullback that holds the floor. The backtest for range breakouts is +0.16R a trade; for boxes after a big drop it has not paid (too few trades to judge). Weak businesses (Avoid, or under 4 of 5 checks) are listed but left off the to-do list.</p></details>`;
  }

  /* ---------- Position size, Heads up, Turning ---------- */
  function sizingLine(c) {
    if (c.kind !== "swing" || c.trigger == null || c.stop == null) return "";
    const a = getAcct();
    const sh = sizeShares({ entry: c.trigger, risk_per_share: c.trigger - c.stop }, a);
    if (!sh) return "";
    const half = Math.floor(sh / 2);
    const warn = riskWarnings(c.ticker, a.risk, MARKET_NOW || {});
    return `<p class="small" style="margin:8px 0 0"><b>Size:</b> ${sh} shares (${money(Math.round(sh * c.trigger))}), risking ${money(Math.round(sh * (c.trigger - c.stop)))} at the stop.
      ${half ? `Half size in a yellow market: ${half} shares.` : ""} ${c.risk_pct > 6 ? "The stop is wide, so the share count is smaller for the same dollar risk." : ""} <a href="#/setups" class="muted">Your account settings</a></p>
      ${warn.length ? `<div class="note" style="margin:6px 0"><b>Your limits:</b> ${warn.map(esc).join(" ")}</div>` : ""}`;
  }
  function headsUpBox(a) {
    const items = a?.heads_up || [];
    if (!items.length) return "";
    return `<div class="card" style="margin-bottom:16px"><h4 style="margin-top:0">Heads up</h4>
      <div class="stack">${items.map(x => `<div class="small">${chip(x.kind === "gate" ? "Market" : x.kind === "earnings" ? "Earnings" : x.kind === "news" ? "Check news" : "Break down", x.tone)} ${esc(x.text)}</div>`).join("")}</div></div>`;
  }
  function turningBlock(a) {
    const t = a?.turning || [];
    if (!t.length) return "";
    return `<details class="ready-block"><summary><b>Turning (${t.length})</b> <span class="muted small">quality businesses one step from a buyable chart. This is where long term buys at good prices start.</span></summary>
      <div class="table-wrap" style="margin-top:10px"><table><thead><tr><th>Ticker</th><th class="num">Price</th><th class="num">Level to clear</th><th class="num">Away</th><th>Blocked by</th><th>What turns it</th><th>Fundamentals</th><th>Verdict</th></tr></thead>
      <tbody>${t.map(r => `<tr><td>${tk(r.ticker)} ${tvLink(r.ticker)}</td><td class="num">${esc(r.price)}</td><td class="num">${r.level ?? ""}</td><td class="num">${r.dist_pct}%</td><td class="wrap small">${esc(r.blocked_by)}</td><td class="wrap small">${esc(r.needs)}</td><td>${esc(r.quality)}</td><td class="small">${esc(r.verdict || "")}</td></tr>`).join("")}</tbody></table></div></details>`;
  }
  /* Small chart for a bottom retest: candles, the first low, the retest and the neckline. */
  function retestChart(r) {
    const ch = r.chart; if (!ch || !ch.c?.length) return "";
    const n = ch.c.length, w = 320, h = 150, pad = 8;
    const lo = Math.min(...ch.l, r.stop) * 0.99, hi = Math.max(...ch.h, r.neckline) * 1.01, span = hi - lo || 1;
    const y = v => (h - pad - (v - lo) / span * (h - 2 * pad)).toFixed(1), cw = w / n;
    const candles = ch.c.map((c, i) => {
      const up = c >= ch.o[i], x = (i * cw + cw / 2).toFixed(1), col = up ? "var(--up)" : "var(--down)";
      return `<line x1="${x}" x2="${x}" y1="${y(ch.h[i])}" y2="${y(ch.l[i])}" stroke="${col}" stroke-width="${Math.max(0.6, cw * 0.15).toFixed(1)}"/>` +
        `<rect x="${(i * cw + cw * 0.15).toFixed(1)}" y="${Math.min(y(ch.o[i]), y(c))}" width="${(cw * 0.7).toFixed(1)}" height="${Math.max(0.8, Math.abs(y(ch.o[i]) - y(c))).toFixed(1)}" fill="${col}"/>`;
    }).join("");
    const dot = (i, v, label, anchor) => i >= 0 && i < n ? `<circle cx="${(i * cw + cw / 2).toFixed(1)}" cy="${y(v)}" r="4" fill="none" stroke="var(--accent)" stroke-width="2"/>` +
      `<text x="${(i * cw + cw / 2).toFixed(1)}" y="${Math.min(h + 12, +y(v) + 16)}" font-size="10" text-anchor="${anchor}" fill="var(--accent)">${label}</text>` : "";
    const hline = (v, color, label) => `<line x1="0" x2="${w}" y1="${y(v)}" y2="${y(v)}" stroke="${color}" stroke-dasharray="4 3"/><text x="2" y="${+y(v) - 3}" font-size="10" fill="${color}">${label} ${v}</text>`;
    return `<svg viewBox="0 0 ${w} ${h + 16}" style="width:100%;height:auto" role="img" aria-label="${esc(r.ticker)} bottom retest chart">
      ${candles}${hline(r.neckline, "var(--accent)", "Neckline")}${hline(r.stop, "var(--down)", "Stop")}
      ${dot(ch.bottom_i, ch.l[ch.bottom_i], "First low", "start")}${dot(ch.retest_i, ch.l[ch.retest_i], "Retest", "middle")}</svg>`;
  }
  function bottomsSection(a) {
    const t = a?.retests || [];
    if (!t.length) return "";
    const bt = a?.retest_backtest?.all;
    const proof = bt ? `Backtest (2023 to 2026): ${bt.trades} trades, ${Math.round(bt.win_rate * 100)}% made money, ${bt.avg_r}R average.` : "";
    const charted = t.filter(r => r.chart);
    return `<div class="card" style="margin-bottom:16px"><h3 style="margin-top:0">Bottomed and turning (${t.length})</h3>
      <p class="small muted" style="margin-top:0">Stocks that fell 20% or more, bounced, came back to test the low, held it, and are turning up. The buy is a close over the neckline (blue line) on 1.5x volume. The stop goes under the retest low (red line). Names whose stop would be more than 12% away are listed below but not charted: skip them or wait for a tighter base. ${esc(proof)} Check the market gate first.</p>
      <div class="grid" style="display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:12px">
      ${charted.map(r => `<div class="card" style="padding:10px"><div><b>${tk(r.ticker)}</b> ${tvLink(r.ticker)} <span class="small muted">${esc(r.state)}</span></div>
        ${retestChart(r)}
        <div class="small">Price ${esc(r.price)}. Neckline ${esc(r.neckline)} (${r.to_neckline_pct > 0 ? r.to_neckline_pct + "% away" : "cleared"}). Stop ${esc(r.stop)} (${esc(r.risk_pct)}% risk). Down ${esc(r.drop_pct)}% at the low.${r.quality ? ` Business ${esc(r.quality)}.` : ""}</div></div>`).join("")}
      </div>${retestBlock(a)}</div>`;
  }
  function retestBlock(a) {
    const t = a?.retests || [];
    if (!t.length) return "";
    const bt = a?.retest_backtest?.all;
    const proof = bt ? `Backtest (2023 to 2026): ${bt.trades} trades, ${Math.round(bt.win_rate * 100)}% winners, ${bt.avg_r}R average${bt.enough ? "" : " (too few to trust)"}.` : "Not backtested yet.";
    return `<details class="ready-block" style="margin-top:12px"><summary><b>The full list (${t.length})</b> <span class="muted small">fell 20% or more, bounced, came back to test the low, held it and are turning up. Buy a close over the neckline on 1.5x volume; stop under the retest low. Watch list, not trade cards. ${esc(proof)}</span></summary>
      <div class="table-wrap" style="margin-top:10px"><table><thead><tr><th>Ticker</th><th>State</th><th class="num">Price</th><th class="num">Neckline</th><th class="num">Away</th><th class="num">Stop</th><th class="num">Risk</th><th>Bottom, then retest</th><th>Fundamentals</th><th>Verdict</th></tr></thead>
      <tbody>${t.map(r => `<tr><td>${tk(r.ticker)} ${tvLink(r.ticker)}</td><td class="small">${esc(r.state)}</td><td class="num">${esc(r.price)}</td><td class="num">${esc(r.neckline)}</td><td class="num">${r.to_neckline_pct > 0 ? r.to_neckline_pct + "%" : "cleared"}</td><td class="num">${esc(r.stop)}</td><td class="num">${esc(r.risk_pct)}%${r.too_wide ? ` <span class="small" style="color:var(--down)">too wide</span>` : ""}</td><td class="wrap small">${esc(r.bottom)} (${esc(r.bottom_date)}), down ${esc(r.drop_pct)}%; ${esc(r.retest)} (${esc(r.retest_date)})</td><td>${esc(r.quality)}</td><td class="small">${esc(r.verdict || "")}</td></tr>`).join("")}</tbody></table></div></details>`;
  }

  /* ---------- Candle chart for the Learn page ---------- */
  function candleChart(ex) {
    const b = ex.bars, n = b.t.length, w = 640, h = 220, pad = 6;
    const lo = Math.min(...b.l, ex.stop) * 0.995, hi = Math.max(...b.h, ex.target) * 1.005, span = hi - lo || 1;
    const y = v => (h - pad - (v - lo) / span * (h - 2 * pad)).toFixed(1), cw = w / n;
    const vmax = Math.max(...b.v) || 1;
    const entry = b.t.indexOf(ex.date);
    const exit = entry >= 0 ? entry + ex.days : -1;
    const line = (v, color, label) => `<line x1="0" x2="${w}" y1="${y(v)}" y2="${y(v)}" stroke="${color}" stroke-dasharray="4 3" stroke-width="1"/><text x="4" y="${+y(v) - 3}" font-size="11" fill="${color}">${label} ${v}</text>`;
    const candles = b.t.map((t, i) => {
      const up = b.c[i] >= b.o[i], x = i * cw + cw / 2, col = up ? "var(--up)" : "var(--down)";
      return `<line x1="${x}" x2="${x}" y1="${y(b.h[i])}" y2="${y(b.l[i])}" stroke="${col}"/><rect x="${x - cw * 0.35}" y="${Math.min(y(b.o[i]), y(b.c[i]))}" width="${cw * 0.7}" height="${Math.max(1, Math.abs(y(b.o[i]) - y(b.c[i])))}" fill="${col}"/>
        <rect x="${x - cw * 0.35}" y="${h + 40 - b.v[i] / vmax * 36}" width="${cw * 0.7}" height="${b.v[i] / vmax * 36}" fill="${i === entry ? "var(--accent)" : "var(--line)"}"/>`;
    }).join("");
    const mark = (i, label) => i >= 0 && i < n ? `<line x1="${i * cw + cw / 2}" x2="${i * cw + cw / 2}" y1="0" y2="${h + 40}" stroke="var(--accent)" stroke-width="1" opacity=".5"/><text x="${i * cw + cw / 2 + 3}" y="12" font-size="11" fill="var(--accent)">${label}</text>` : "";
    return `<svg viewBox="0 0 ${w} ${h + 44}" style="width:100%;height:auto" role="img" aria-label="${esc(ex.ticker)} ${esc(ex.setup)} example chart">
      ${candles}${line(ex.target, "var(--up)", "Target")}${line(ex.trigger, "var(--accent)", "Trigger")}${line(ex.stop, "var(--down)", "Stop")}
      ${mark(entry, "Entry")}${mark(exit, ex.result === "win" ? "Target hit" : ex.result === "loss" ? "Stopped" : "Exit")}</svg>`;
  }

  const SETUP_GUIDE = {
    "Base breakout": { what: "A stock near its highs moves sideways for weeks in a tight range (3 to 15% deep) while volume dries up. Sellers are exhausted. The buy is the first close over the top of that range on at least 1.5x normal volume.", look: "Tight closes near the top of the range, quiet volume inside the base, then one big volume day through the top.", fails: "Breakouts on light volume, breakouts in a weak market, and bases that are loose and deep (more than 15%).", hold: "2 to 8 weeks." },
    "Range breakout": { what: "A tight 20 day range anywhere in an uptrend. Same idea as a base breakout, shorter and smaller.", look: "A range under 12% deep with shrinking daily ranges, then a close over the top on 1.5x volume.", fails: "Ranges in a downtrend, or a pop over the top that closes back inside the range.", hold: "2 to 6 weeks." },
    "Drop base breakout": { what: "After a one day drop of 8% or more, the stock builds a box. A close over the box top can start a recovery.", look: "A box of at least 5 sessions, no deeper than 15%, then a close over the top on volume.", fails: "Most of these are bounces inside a downtrend. The backtest says this one has not paid.", hold: "2 to 6 weeks." },
    "Pullback to support": { what: "A stock in a clear uptrend dips back to its 21 day or 50 day average on light volume. The buy is the first day that closes over the prior day's high.", look: "Rising 50 and 200 day averages, a calm pullback (quiet volume), and a strong close that turns up.", fails: "Pullbacks on heavy selling volume, a third or fourth test of the 50 day, or a market that is not green.", hold: "1 to 3 weeks." },
    "Bull flag": { what: "A sharp run up (the pole, 15% or more) followed by a short, quiet drift down (the flag). The buy is a close over the flag's top.", look: "The flag gives back less than 12% on volume well under the pole's.", fails: "Most of them. In the backtest flags show no real edge (about breakeven), so the cards block them. Watch, do not trade.", hold: "1 to 4 weeks." },
    "Gap hold": { what: "A stock gaps up 4% or more on earnings with heavy volume and then holds the gap. Big buyers stepped in on news. The buy is a close over the highest high since the gap.", look: "The gap day closes in the upper half of its range on 2x volume, and no close under the gap day's low since.", fails: "A close under the gap day's low: the news is being sold. Also gaps that have already run far.", hold: "2 to 8 weeks." },
    "Bottom retest": { what: "A stock falls 20% or more to a low, bounces at least 8%, then comes back down to test that low and holds it (no more than 3% under it). The high of the bounce is the neckline. A close over the neckline on 1.5x volume says the bottom is in.", look: "A retest on lighter selling than the first low, then rising closes back toward the neckline. Stronger when the 200 day is flat or rising.", fails: "A retest that breaks the first low, a bounce under a still falling 200 day, and buying far over the neckline, where the stop under the retest low is too far away.", hold: "2 to 6 weeks." },
    "Shakeout reclaim": { what: "In an uptrend, the price dips 1 to 8% under a clear prior low, scaring out weak holders, then closes back over that low on an up day with normal or better volume. The strongest setup in the backtest.", look: "A close in the top 40% of the day's range, back over the old low, on rising volume. The stop sits just under the shakeout low, so the risk is small.", fails: "A dip that keeps going (more than 8% is a break down, not a shakeout), or a weak close.", hold: "1 to 3 weeks." },
  };

  function lessonCandles(bars, marks) {
    if (!bars?.length) return "";
    const n = bars.length, w = 320, h = 150, pad = 8, cw = w / n;
    const lo = Math.min(...bars.map(b => b.l)), hi = Math.max(...bars.map(b => b.h)), span = hi - lo || 1;
    const y = v => (h - pad - (v - lo) / span * (h - 2 * pad)).toFixed(1);
    const body = bars.map((b, i) => {
      const x = i * cw + cw / 2, col = b.c >= b.o ? "var(--up)" : "var(--down)";
      return `<line x1="${x}" x2="${x}" y1="${y(b.h)}" y2="${y(b.l)}" stroke="${col}"/><rect x="${x - cw * 0.3}" y="${Math.min(y(b.o), y(b.c))}" width="${cw * 0.6}" height="${Math.max(1.5, Math.abs(y(b.o) - y(b.c)))}" fill="${col}"/>`;
    }).join("");
    const lab = (marks || []).filter(m => m.bar >= 0 && m.bar < n).map((m, k) => {
      const x = m.bar * cw + cw / 2, anchor = x < 50 ? "start" : x > w - 50 ? "end" : "middle";
      return `<line x1="${x}" x2="${x}" y1="${h + 2}" y2="${y(bars[m.bar].l)}" stroke="var(--accent)" stroke-dasharray="2 2" opacity=".5"/><text x="${x}" y="${h + 14 + (k % 2) * 12}" font-size="11" text-anchor="${anchor}" fill="var(--accent)">${esc(m.label)}</text>`;
    }).join("");
    return `<svg viewBox="0 0 ${w} ${h + 32}" style="width:100%;max-width:360px;height:auto" role="img" aria-label="Example chart">${body}${lab}</svg>`;
  }
  function lessonCard(x, open) {
    const list = (t, xs) => xs?.length ? `<p class="small"><b>${t}</b></p><ul class="small">${xs.map(v => `<li>${esc(v)}</li>`).join("")}</ul>` : "";
    return `<details class="card lesson" data-topic="${esc(x.topic)}" style="margin-bottom:10px" ${open ? "open" : ""}><summary><b>${esc(x.title)}</b> ${chip(x.topic, "accent")} ${x.level ? chip(x.level) : ""} <span class="muted small">${esc(x.date)} · ${esc(x.summary || "")}</span></summary>
      <div class="grid g2" style="margin-top:10px"><div>${(x.body || []).map(t => `<p>${esc(t)}</p>`).join("")}</div>
        <div>${lessonCandles(x.candles, x.marks)}${list("What to look for", x.look_for)}${list("Common mistakes", x.mistakes)}</div></div>
      ${x.how_we_use_it ? `<p class="small"><b>How this dashboard uses it:</b> ${esc(x.how_we_use_it)}</p>` : ""}
      ${x.sources?.length ? `<p class="small muted">Sources: ${x.sources.map(s => `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.title)}</a>`).join(" · ")}</p>` : ""}</details>`;
  }
  function lessonsBlock(L) {
    const ls = L?.lessons || [];
    if (!ls.length) return "";
    const topics = (L.topics || []).filter(t => ls.some(x => x.topic === t));
    return `<div class="section-head"><div><h2>Today's lesson</h2><p class="muted">A new lesson every day. Older ones stay in the library below.</p></div></div>
      ${lessonCard(ls[0], true)}
      <div class="section-head" style="margin-top:20px"><div><h2>Lesson library (${ls.length})</h2></div></div>
      <div class="filters" id="lesson-topics"><a href="#/learn" data-topic="" class="active">All</a>${topics.map(t => `<a href="#/learn" data-topic="${esc(t)}">${esc(t)} (${ls.filter(x => x.topic === t).length})</a>`).join("")}</div>
      <div id="lesson-list">${ls.slice(1).map(x => lessonCard(x, false)).join("")}</div>`;
  }

  async function renderLearn() {
    const [bt, sc, L] = await Promise.all([load("setup_backtests.json", {}), load("scorecard.json", {}), load("lessons.json", {})]);
    const live = {};
    (sc.by_setup || []).forEach(r => { (live[r.setup] ||= []).push(r); });
    const stat = x => x ? `${x.trades} trades, ${Math.round(100 * x.win_rate)}% made money, average ${x.avg_r}R${x.profit_factor != null ? `, profit factor ${x.profit_factor}` : ""}${x.enough ? "" : " (too few to trust)"}` : "no trades";
    const setups = Object.keys(SETUP_GUIDE);
    view.innerHTML = `${lessonsBlock(L)}
      <div class="section-head" style="margin-top:24px"><div><h2>Learn the setups</h2>
        <p class="muted">Every trade card names one of these setups. Here is what each one is, what to look for on the chart, how it fails, and how it has actually done: over 5 years of history (${esc(bt.universe || "?")} stocks, ${esc(bt.since || "")} to ${esc(bt.until || "")}) and live on this dashboard. A small edge, taken the same way every time with the stop respected, is how this works.</p>
        <p class="small muted">${esc(bt.rules || "")} ${esc(bt.caveats || "")} R is the result measured in units of risk: +2R means you made twice what you risked, -1R means the stop was hit.</p></div></div>
      <div class="filters" id="learn-nav">${setups.map(k => `<a href="#/learn" data-jump="${esc(k)}">${esc(k)}</a>`).join("")}</div>
      ${setups.map(k => {
        const g = SETUP_GUIDE[k], h = (bt.by_setup || {})[k] || {}, ex = (bt.examples || {})[k] || [];
        return `<section class="card" id="learn-${esc(k.replace(/\\s+/g, "-"))}" style="margin-bottom:16px">
          <h3 style="margin-top:0">${esc(k)} ${chip(`Typical hold: ${g.hold}`, "accent")}</h3>
          <p>${esc(g.what)}</p>
          <p class="small"><b>What to look for:</b> ${esc(g.look)}</p>
          <p class="small"><b>How it fails:</b> ${esc(g.fails)}</p>
          <p class="small"><b>Backtest (2023 to 2026):</b> ${esc(stat(h.all))}. <b>Green markets:</b> ${esc(stat(h.green))}. <b>Red markets:</b> ${esc(stat(h.red))}.</p>
          <p class="small"><b>Live on this dashboard:</b> ${(live[k] || []).map(r => `${r.allowed ? "allowed" : "blocked"}: ${r.calls} cards, ${r.finished ? `${r.wins} of ${r.finished} hit the target, average ${r.avg_r}R` : "none finished yet"}`).join("; ") || "no cards yet"}.</p>
          <div class="grid g2">${ex.map(e => `<div><div class="small"><b>${e.result === "win" ? "Worked" : "Failed"}: ${esc(e.ticker)}, ${esc(e.date)}</b> · ${e.r > 0 ? "+" : ""}${e.r}R in ${e.days} sessions · market gate ${esc(e.gate)}</div>
            ${candleChart(e)}<div class="small muted">${esc(e.why || "")} Fill ${e.fill}, stop ${e.stop}, target ${e.target}.</div></div>`).join("")}</div>
        </section>`;
      }).join("")}`;
    const lt = $("#lesson-topics");
    if (lt) lt.onclick = ev => {
      const a = ev.target.closest("[data-topic]"); if (!a) return;
      ev.preventDefault();
      lt.querySelectorAll("a").forEach(x => x.classList.toggle("active", x === a));
      document.querySelectorAll("#lesson-list .lesson").forEach(d => { d.style.display = !a.dataset.topic || d.dataset.topic === a.dataset.topic ? "" : "none"; });
    };
    $("#learn-nav").onclick = ev => {
      const a = ev.target.closest("[data-jump]"); if (!a) return;
      ev.preventDefault();
      document.getElementById(`learn-${a.dataset.jump.replace(/\\s+/g, "-")}`)?.scrollIntoView({ behavior: "smooth" });
    };
  }

  /* ---------- Journal: private, stored only in this browser ---------- */
  const JOURNAL_KEY = "moneytrail.journal";
  const loadJournal = () => { try { return JSON.parse(localStorage.getItem(JOURNAL_KEY) || '{"trades":[]}'); } catch { return { trades: [] }; } };
  const saveJournal = j => { try { localStorage.setItem(JOURNAL_KEY, JSON.stringify(j)); return true; } catch { return false; } };
  const daysBetween = (a, b) => Math.round((new Date(b) - new Date(a)) / 864e5);
  const sessionsSince = d => { let n = 0; const x = new Date(d), end = new Date(); while (x < end) { x.setDate(x.getDate() + 1); if (x.getDay() % 6) n++; } return n; };
  function coach(tr, px, ctx) {
    // Exit rules from the playbook, section 6, and the put and call rules from section 4.
    const out = [], e = ctx.earnings[tr.ticker], eDays = e ? daysBetween(new Date().toISOString().slice(0, 10), e) : null;
    if (px == null) return [{ tone: "warn", text: "No price for this ticker on the dashboard. Check it yourself." }];
    if (tr.kind === "stock") {
      const risk = tr.entry - tr.stop;
      if (!(risk > 0)) return [{ tone: "warn", text: "Set a stop under your entry so the coach can work." }];
      const r = (px - tr.entry) / risk, held = sessionsSince(tr.opened);
      if (px <= tr.stop) out.push({ tone: "down", text: `Closed at ${px}, at or under your stop (${tr.stop}). The plan says exit. Do not hope.` });
      else {
        if (r >= 3) out.push({ tone: "up", text: `At +${r.toFixed(1)}R. Sell another third at 3R and trail the rest under the 21 day average. Raise the stop to at least +1R (${(tr.entry + risk).toFixed(2)}).` });
        else if (r >= 2) out.push({ tone: "up", text: `At +${r.toFixed(1)}R. Sell a third at 2R (${(tr.entry + 2 * risk).toFixed(2)}) and keep the stop at breakeven or better.` });
        else if (r >= 1.5 && tr.stop < tr.entry) out.push({ tone: "up", text: `At +${r.toFixed(1)}R. Move your stop up to breakeven (${tr.entry}). A winner should never turn into a loser.` });
        if (held >= 40) out.push({ tone: "warn", text: `${held} sessions in. The playbook's hard limit is 40: exit or turn it into a long term holding on purpose.` });
        else if (held >= 15 && r < 1) out.push({ tone: "warn", text: `${held} sessions and not yet +1R. Time stop: the money is better used elsewhere.` });
        if (ctx.gate === "red" && r < 3) out.push({ tone: "warn", text: "The market gate is red: tighten the stop to the 21 day average minus 1 ATR." });
        if (!out.length) out.push({ tone: "", text: `Hold. ${r >= 0 ? "+" : ""}${r.toFixed(2)}R now. Stop ${tr.stop}. Next step: breakeven stop at +1.5R (${(tr.entry + 1.5 * risk).toFixed(2)}).` });
      }
      if (eDays != null && eDays >= 0 && eDays <= 10) out.push({ tone: "warn", text: `Earnings in ${eDays} days (${e}). Decide before the report: take some off, or hold only with a profit cushion.` });
    } else {
      const dte = tr.expiry ? daysBetween(new Date().toISOString().slice(0, 10), tr.expiry) : null;
      if (tr.kind === "put") {
        if (px < tr.strike) out.push({ tone: "down", text: `The stock (${px}) is under your ${tr.strike} strike. Roll out for a net credit only if the business still passes, or take assignment as planned.` });
        if (tr.premium) out.push({ tone: "", text: `Take profit at 50%: buy it back near ${(tr.premium / 2).toFixed(2)} per share.` });
      } else if (tr.kind === "call") {
        if (px > tr.strike) out.push({ tone: "warn", text: `The stock (${px}) is over your ${tr.strike} call. Expect the shares to be called away, or roll up and out for a credit.` });
        else if (tr.premium) out.push({ tone: "", text: `Take profit at 50%: buy it back near ${(tr.premium / 2).toFixed(2)} and sell the next month.` });
      }
      if (dte != null && dte <= 21 && dte >= 0) out.push({ tone: "warn", text: `${dte} days to expiry. At 21 days the playbook closes or rolls, whatever the profit.` });
      if (eDays != null && tr.expiry && eDays >= 0 && e <= tr.expiry) out.push({ tone: "down", text: `Earnings (${e}) land before your ${tr.expiry} expiry. Close or roll before the report.` });
      if (!out.length) out.push({ tone: "", text: `Hold. ${dte != null ? `${dte} days to expiry.` : ""}` });
    }
    return out;
  }
  function proofBox(closed, rOf) {
    const stats = list => { const rs = list.map(rOf).filter(x => x != null); return rs.length ? { n: rs.length, wins: rs.filter(x => x > 0).length, avg: (rs.reduce((a, b) => a + b, 0) / rs.length).toFixed(2) } : null; };
    const paper = stats(closed.filter(t => t.paper)), real = stats(closed.filter(t => !t.paper));
    const n = paper?.n || 0;
    return `<div class="card" style="margin-bottom:16px"><h4 style="margin-top:0">Prove it before sizing up</h4>
      <p class="small" style="margin:0 0 6px">Paper-trade the first 20 cards at full discipline (log your call, enter as the card says, follow the coach), then compare with the backtest (+0.1R to +0.2R a trade). Size up only if your record holds.</p>
      <div class="bar" style="width:100%;max-width:320px"><span style="width:${Math.min(100, 5 * n)}%"></span></div>
      <p class="small" style="margin:6px 0 0"><b>Paper:</b> ${n} of 20${paper ? `, ${paper.wins} winners, average ${paper.avg}R` : ""}. ${real ? `<b>Real:</b> ${real.n} closed, ${real.wins} winners, average ${real.avg}R.` : ""} ${n >= 20 ? (paper.avg > 0 ? "Your paper record is positive: you can start small with real money." : "Your paper record is not positive yet: keep paper trading and review the losers.") : ""}</p></div>`;
  }
  async function journalContext() {
    const [market, acts] = await Promise.all([load("market.json", {}), load("actions.json", null)]);
    return { market, earnings: acts?.earnings || {}, gate: acts?.gate?.color };
  }
  function journalSummary(j, ctx) {
    const open = j.trades.filter(t => !t.closed);
    if (!open.length) return "";
    const need = open.filter(t => coach(t, ctx.market[t.ticker]?.price, ctx).some(c => c.tone && c.tone !== "up" || /Sell|Move/.test(c.text)));
    return `<div class="card" style="margin-bottom:16px"><h4 style="margin-top:0">Your positions</h4>
      <p class="small" style="margin:0">${open.length} open. ${need.length ? `<b>${need.length} need a decision:</b> ${need.map(t => esc(t.ticker)).join(", ")}.` : "Nothing needs a decision today."} <a href="#/journal">Open the journal</a></p>
      <p class="small muted" style="margin:4px 0 0">Private: stored only in this browser, never on the site.</p></div>`;
  }
  async function renderJournal() {
    if (!ownerMode) { view.innerHTML = `<div class="empty">The journal is on your private link only.</div>`; return; }
    const ctx = await journalContext();
    const j = loadJournal();
    const open = j.trades.filter(t => !t.closed), closed = j.trades.filter(t => t.closed);
    const rOf = t => t.kind === "stock" && t.entry > t.stop ? (t.closed.price - t.entry) / (t.entry - t.stop) : null;
    const done = closed.map(rOf).filter(x => x != null);
    const avg = done.length ? (done.reduce((a, b) => a + b, 0) / done.length).toFixed(2) : null;
    view.innerHTML = `
      <div class="section-head"><div><h2>Trade journal</h2>
        <p class="muted">Log every trade. The coach checks each open one against the playbook's exit rules every day: breakeven stop at +1.5R, sell a third at 2R and 3R, time stop at 15 sessions, earnings before the report, and for options the 50% profit and 21 day rules. <b>Private:</b> this lives only in this browser. Use Export to back it up or move it to another device.</p></div></div>
      ${proofBox(closed, rOf)}
      <div class="card" style="margin-bottom:16px"><p class="small" style="margin:0"><b>Exit alerts on your phone:</b> tap Export, then save the file in your Money Trail Google Drive folder as <b>Money Trail positions.json</b> (replace the old one). Each morning the 6am run reads it and sets TradingView alerts at every open trade's stop, +1.5R (move the stop to breakeven), 2R and 3R. The file stays in your private Drive and TradingView account: never on the site or in the repo.</p></div>
      <div class="section-head"><h3>Open (${open.length})</h3></div>
      ${open.length ? `<div class="grid g2">${open.map(t => {
        const px = ctx.market[t.ticker]?.price;
        return `<div class="card"><div class="chips">${chip(t.kind === "stock" ? "Shares" : t.kind === "put" ? "Cash secured put" : "Covered call", "accent")} ${t.setup ? chip(t.setup) : ""}</div>
          <h3 style="margin:8px 0 4px">${tk(t.ticker)} <span class="small muted">now ${px ?? "n/a"} · opened ${esc(t.opened)}</span></h3>
          <p class="small muted" style="margin:0">${t.paper ? chip("Paper", "warn") + " " : ""}${t.kind === "stock" ? `${t.shares} shares at ${t.entry}, stop ${t.stop}` : `${t.contracts || 1} contract(s), ${t.strike} strike, expires ${esc(t.expiry)}, premium ${t.premium ?? "?"}`}${t.notes ? ` · ${esc(t.notes)}` : ""}</p>
          ${t.kind === "stock" && t.entry > t.stop ? `<p class="small" style="margin:6px 0 0"><b>Exit alerts:</b> stop ${t.stop} (cross down), breakeven move at ${(t.entry + 1.5 * (t.entry - t.stop)).toFixed(2)} (+1.5R), sell a third at ${(t.entry + 2 * (t.entry - t.stop)).toFixed(2)} (2R), and at ${(t.entry + 3 * (t.entry - t.stop)).toFixed(2)} (3R).</p>` : ""}
          <div class="stack" style="margin-top:8px">${coach(t, px, ctx).map(c => `<div class="small">${c.tone ? chip(c.tone === "up" ? "Act" : c.tone === "down" ? "Now" : "Watch", c.tone) : ""} ${esc(c.text)}</div>`).join("")}</div>
          <div class="filters" style="margin-top:10px"><button data-close="${t.id}">Close trade</button>${t.kind === "stock" ? `<button data-stop="${t.id}">Move stop</button>` : ""}<button data-del="${t.id}">Delete</button></div></div>`;
      }).join("")}</div>` : `<p class="muted">No open trades. Add one below when you take a trade.</p>`}
      <div class="section-head"><h3>Add a trade</h3></div>
      <form id="jform" class="card filters" style="align-items:flex-end">
        <label class="small">Type <select name="kind"><option value="stock">Shares</option><option value="put">Cash secured put</option><option value="call">Covered call</option></select></label>
        <label class="small">Ticker <input name="ticker" required maxlength="10" style="width:80px"></label>
        <label class="small">Setup <select name="setup"><option value="">None</option>${Object.keys(SETUP_GUIDE).concat(["Long term buy point"]).map(k => `<option>${esc(k)}</option>`).join("")}</select></label>
        <label class="small">Date <input name="opened" type="date" value="${new Date().toISOString().slice(0, 10)}"></label>
        <label class="small">Entry <input name="entry" type="number" step="0.01" style="width:90px"></label>
        <label class="small">Stop <input name="stop" type="number" step="0.01" style="width:90px"></label>
        <label class="small">Shares <input name="shares" type="number" step="1" style="width:80px"></label>
        <label class="small">Strike <input name="strike" type="number" step="0.5" style="width:80px"></label>
        <label class="small">Expiry <input name="expiry" type="date"></label>
        <label class="small">Premium / share <input name="premium" type="number" step="0.01" style="width:80px"></label>
        <label class="small">Contracts <input name="contracts" type="number" step="1" value="1" style="width:60px"></label>
        <label class="small"><input name="paper" type="checkbox" checked> Paper trade</label>
        <label class="small" style="flex:1 1 200px">Why I took it <input name="notes" maxlength="300" style="width:100%"></label>
        <button type="submit">Add</button></form>
      ${closed.length ? `<div class="section-head"><h3>Closed (${closed.length})</h3></div>
        <div class="table-wrap"><table><thead><tr><th>Ticker</th><th>Type</th><th>Setup</th><th>Opened</th><th>Closed</th><th class="num">Entry</th><th class="num">Exit</th><th class="num">R</th><th>Notes</th></tr></thead><tbody>
        ${closed.map(t => `<tr><td>${esc(t.ticker)}</td><td>${esc(t.kind)}</td><td class="small">${esc(t.setup || "")}</td><td>${esc(t.opened)}</td><td>${esc(t.closed.date)}</td><td class="num">${t.entry ?? t.strike ?? ""}</td><td class="num">${t.closed.price}</td><td class="num">${rOf(t) != null ? rOf(t).toFixed(2) : ""}</td><td class="wrap small">${esc(t.closed.lesson || "")}</td></tr>`).join("")}</tbody></table></div>` : ""}
      ${await callsSection()}
      <div class="filters" style="margin-top:16px"><button id="jexport">Export (backup)</button><label class="small">Import <input id="jimport" type="file" accept="application/json"></label></div>`;
    const redraw = () => renderJournal();
    $("#jform").onsubmit = ev => {
      ev.preventDefault();
      const f = Object.fromEntries(new FormData(ev.target));
      const num = k => f[k] === "" ? null : +f[k];
      j.trades.push({ id: Date.now().toString(36), kind: f.kind, ticker: f.ticker.trim().toUpperCase(), setup: f.setup, opened: f.opened,
        entry: num("entry"), stop: num("stop"), shares: num("shares"), strike: num("strike"), expiry: f.expiry || null,
        premium: num("premium"), contracts: num("contracts"), notes: f.notes, paper: !!f.paper, closed: null });
      saveJournal(j); redraw();
    };
    view.onclick = ev => {
      const id = ev.target.dataset?.close || ev.target.dataset?.stop || ev.target.dataset?.del; if (!id) return;
      const t = j.trades.find(x => x.id === id); if (!t) return;
      if (ev.target.dataset.del) { if (!confirm(`Delete ${t.ticker}?`)) return; j.trades = j.trades.filter(x => x.id !== id); }
      else if (ev.target.dataset.stop) { const v = prompt(`New stop for ${t.ticker}`, t.stop); if (v === null || isNaN(+v)) return; t.stop = +v; }
      else { const price = prompt(`Exit price for ${t.ticker}`, ctx.market[t.ticker]?.price ?? ""); if (price === null || isNaN(+price)) return;
        const lesson = prompt("One line: what did this trade teach you?", "") || "";
        t.closed = { date: new Date().toISOString().slice(0, 10), price: +price, lesson }; }
      saveJournal(j); redraw();
    };
    $("#jexport").onclick = () => {
      const blob = new Blob([JSON.stringify({ ...j, calls: loadCalls() }, null, 1)], { type: "application/json" });
      const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = `money-trail-journal-${new Date().toISOString().slice(0, 10)}.json`; a.click();
    };
    $("#jimport").onchange = async ev => {
      const file = ev.target.files[0]; if (!file) return;
      try { const data = JSON.parse(await file.text()); if (!Array.isArray(data.trades)) throw new Error("no trades");
        if (Array.isArray(data.calls)) saveCalls(data.calls); delete data.calls; saveJournal(data); redraw(); }
      catch { alert("That file is not a Money Trail journal export."); }
    };
  }

  async function renderToday(date) {
    const meta = await load("meta.json", { briefs: [] });
    const dates = meta.briefs || [];
    if (!dates.length) { view.innerHTML = `<div class="empty">No brief yet. The first one arrives at 6am Pacific.</div>`; return; }
    const d = date && dates.includes(date) ? date : dates[0];
    const b = await load(`briefs/${d}.json`, null);
    const vix = await load("vix.json", {});
    const changes = d === dates[0] ? await load("changes.json", null) : null;
    const prevDate = dates[dates.indexOf(d) + 1];
    const prev = prevDate ? await load(`briefs/${prevDate}.json`, null) : null;
    const acts = d === dates[0] ? await load("actions.json", null) : null;
    const jctx = ownerMode && d === dates[0] ? await journalContext() : null;
    MARKET_NOW = d === dates[0] ? await load("market.json", {}) : null;
    if (!b) { view.innerHTML = `<div class="empty">Could not load the brief for ${esc(d)}.</div>`; return; }
    const cats = [...new Set(b.signals.map(s => s.category))];
    const stanceTone = { "risk on": "up", "risk off": "down" }[b.regime?.stance] || "warn";

    view.innerHTML = `
      ${(meta.errors || []).length ? `<div class="note"><b>Data problems on the last refresh:</b> ${meta.errors.map(esc).join(" · ")}</div>` : ""}
      ${acts && unlocked() ? todoBlock(acts, b, jctx) : ""}
      ${acts ? gateBanner(acts.gate) : ""}
      ${acts && unlocked() ? headsUpBox(acts) : ""}
      ${ownerMode && jctx ? journalSummary(loadJournal(), jctx) : ""}
      ${acts && unlocked() ? riskBox(MARKET_NOW) : ""}
      ${acts && unlocked() ? topBlock(acts, b) : ""}
      ${acts && unlocked() ? bottomsSection(acts) : ""}
      ${acts && unlocked() ? `<details class="more-ideas"><summary><b>More: every list</b> <span class="muted small">Act today, Get ready, Breakouts holding, Turning, your screens, the volume tracker and group strength</span></summary>
        ${actionsBlock(acts, b)}${holdingBlock(acts)}${turningBlock(acts)}${screensBlock(acts)}${volumeBlock(acts)}${groupsBlock(acts)}</details>` : ""}
      <div class="section-head"><div><h2>Daily brief</h2><span class="muted small">${esc(d)}</span></div>
        <div class="filters">${dates.slice(0, 7).map(x => `<button data-date="${x}" class="${x === d ? "on" : ""}">${x.slice(5)}</button>`).join("")}</div></div>
      ${whatsNew(changes)}
      ${d === dates[0] ? `<p class="small" style="margin:-8px 0 16px"><a href="#/scorecard">Scorecard: how the dashboard's calls actually did</a></p>` : ""}
      <div class="card hero">
        <div class="chips" style="margin-bottom:10px">${chip(`Market: ${b.regime?.stance || "n/a"}`, stanceTone)}</div>
        <div class="headline">${esc(b.headline)}</div>
        <p class="muted">${esc(b.summary)}</p>
        <p class="small muted">${esc(b.regime?.why || "")}</p>
        <div class="levels">${(b.regime?.levels || []).map(l => `
          <div class="level" title="${esc(l.as_of)}${l.note ? " · " + esc(l.note) : ""}"><div class="n">${esc(l.name)}</div><div class="v">${esc(l.value)}</div>
          <div class="c ${String(l.change_1w).trim().startsWith("-") ? "down" : String(l.change_1w).trim().startsWith("+") ? "up" : "muted"}">${esc(l.change_1w)}</div></div>`).join("")}</div>
      </div>


      ${b.inbox ? `
      <div class="section-head"><div><h2>Your alerts, filtered</h2>
        <span class="muted small">${esc(b.inbox.kept ?? (b.inbox.items || []).length)} of ${esc(b.inbox.scanned ?? "?")} market emails mattered</span></div></div>
      <div class="card stack">${(b.inbox.items || []).map(i => `
        <div><div class="chips">${chip(i.priority === "act" ? "Act" : "Watch", i.priority === "act" ? "up" : "warn")} ${chip(i.source || "")}</div>
          <p style="margin:6px 0 2px"><b>${tkList(i.tickers || [])}</b> ${esc(i.what)}</p>
          <p class="small"><b>Do:</b> ${esc(i.action)}</p></div>`).join("") || "<p class='muted'>Nothing in your inbox needed action today.</p>"}
        ${b.inbox.skipped ? `<p class="small muted">${esc(b.inbox.skipped)}</p>` : ""}</div>` : ""}

      ${vixCard(vix)}
      ${cycleCard(b.cycle)}

      <div class="section-head"><h2>What it means for you</h2></div>
      <div class="grid g3">
        <div class="card"><h4>Swing trades</h4><p>${esc(b.actions?.swing)}</p></div>
        <div class="card"><h4>Puts and covered calls</h4><p>${esc(b.actions?.options)}</p></div>
        <div class="card"><h4>Long term</h4><p>${esc(b.actions?.long_term)}</p></div>
      </div>

      <div class="section-head"><h2>Signals and second order effects</h2>
        <div class="filters" id="cat-filter"><button class="on" data-cat="">All</button>${cats.map(c => `<button data-cat="${esc(c)}">${esc(c)}</button>`).join("")}</div></div>
      <div class="grid g2" id="signals">${b.signals.map(s => `
        <article class="card signal ${isNewSignal(s, prev) ? "is-new" : ""}" data-cat="${esc(s.category)}">
          <div class="chips cat">${isNewSignal(s, prev) ? NEW : prev ? chip("Follow up", "") : ""}${chip(s.category, "accent")} ${chip(`Confidence: ${s.confidence}`, s.confidence === "high" ? "up" : s.confidence === "low" ? "down" : "warn")} ${chip(s.timeframe)}</div>
          <h3>${esc(s.title)}</h3>
          ${!isNewSignal(s, prev) && s.since_yesterday ? `<p class="small since"><b>What is different today:</b> ${esc(s.since_yesterday)}</p>` : ""}
          <p class="muted small">${esc(s.what_happened)}</p>
          <div class="sowhat">${esc(s.so_what)}</div>
          ${s.for_you ? `<div class="for-you"><b>Why it matters to you:</b> ${esc(s.for_you)}</div>` : ""}
          <div class="who"><span>${BULL}</span><span>${tkList(s.beneficiaries) || "<span class='muted'>none named</span>"}</span>
          <span>${BEAR}</span><span>${tkList(s.hurt) || "<span class='muted'>none named</span>"}</span></div>
          ${sources(s.sources)}
        </article>`).join("")}</div>

      <div class="grid g2" style="margin-top:28px">
        <div><div class="section-head"><h2>Smart money notes</h2></div>
          <div class="card stack">${(b.smart_money || []).map(m => `
            <div>${prev && !sameNote(m, prev, "smart_money") ? NEW : ""}<b>${esc(m.who)}</b> <span class="muted small">${esc(m.when)}</span><p style="margin:2px 0">${esc(m.what)}</p>
            <p class="small muted">${esc(m.why_it_matters)}</p>${m.source ? sources([m.source]) : ""}</div>`).join("") || "<p class='muted'>None today.</p>"}</div></div>
        <div><div class="section-head"><h2>Calendar</h2></div>
          <div class="card cal">${(b.calendar || []).map(c => `<div class="d">${esc(c.date)}</div><div>${prev && !sameNote(c, prev, "calendar") ? NEW : ""}<b>${esc(c.event)}</b><div class="small muted">${esc(c.why_it_matters)}</div></div>`).join("")}</div></div>
      </div>`;

    if (!unlocked()) {
      // Free preview: the market take, what it means, and the first signals. The rest waits for an email.
      const more = b.signals.length - FREE_SIGNALS;
      view.querySelectorAll("#signals .signal").forEach((card, i) => { if (i >= FREE_SIGNALS) card.remove(); });
      view.querySelector("#cat-filter")?.remove();
      [...view.querySelectorAll(".section-head")].find(h => h.textContent.includes("Your alerts"))?.nextElementSibling?.remove();
      [...view.querySelectorAll(".section-head")].find(h => h.textContent.includes("Your alerts"))?.remove();
      view.querySelector("#signals").nextElementSibling?.remove();
      view.insertAdjacentHTML("beforeend", gateCard(more > 0
        ? `${more} more signals, plus the smart money notes and calendar, are one step away`
        : "Unlock the smart money notes, calendar and every tab"));
      wireGate();
      view.querySelectorAll("[data-date]").forEach(btn => btn.onclick = () => { location.hash = `#/today/${btn.dataset.date}`; });
      return;
    }
    view.querySelectorAll("[data-date]").forEach(btn => btn.onclick = () => { location.hash = `#/today/${btn.dataset.date}`; });
    wireTodo();
    if (ownerMode) wireCalls(b);
    $("#cat-filter").onclick = e => {
      const btn = e.target.closest("button"); if (!btn) return;
      $("#cat-filter").querySelectorAll("button").forEach(x => x.classList.toggle("on", x === btn));
      view.querySelectorAll("#signals .signal").forEach(card => { card.style.display = !btn.dataset.cat || card.dataset.cat === btn.dataset.cat ? "" : "none"; });
    };
  }

  /* ---------- Themes ---------- */
  async function renderThemes() {
    const themes = await load("themes.json", []);
    view.innerHTML = `
      <div class="section-head"><div><h2>Themes</h2><p class="muted">Follow the money: who is spending big, where it flows, and who sits at the chokepoints. Click a theme to see its supply chain.</p></div></div>
      <div class="grid g3">${themes.map(t => `
        <article class="card theme-card ${t.new ? "is-new" : ""}" data-theme="${esc(t.id)}" tabindex="0">
          <div class="chips">${t.new ? NEW : ""}${t.verified === false ? chip("Not yet verified", "down") : ""}${t.emerging ? chip("Emerging", "warn") : ""}${chip(`${t.layers} layers`)}${chip(`${t.companies} companies`)}${t.chokepoints ? chip(`${t.chokepoints} chokepoints`, "warn") : ""}</div>
          <h3>${esc(t.name)}</h3>
          ${t.latest_change ? `<p class="small theme-change"><b>${t.new ? "Just changed" : "Last change"} (${esc(t.latest_change.date)}):</b> ${esc(t.latest_change.what)}</p>` : ""}
          ${t.new && t.latest_change?.for_you ? `<p class="small for-you"><b>For you:</b> ${esc(t.latest_change.for_you)}</p>` : ""}
          <p class="small muted">${esc(t.thesis)}</p>
          <div class="stats"><span>Uptrend <b>${t.pct_uptrend ?? "n/a"}${t.pct_uptrend != null ? "%" : ""}</b></span><span>Median 3 month ${pct(t.median_3m)}</span><span>Updated <b>${esc(t.updated)}</b></span></div>
        </article>`).join("")}</div>`;
    view.querySelectorAll("[data-theme]").forEach(c => {
      const go = () => { location.hash = `#/theme/${c.dataset.theme}`; };
      c.onclick = go; c.onkeydown = e => { if (e.key === "Enter") go(); };
    });
  }

  async function renderTheme(id) {
    const [th, market, insiders, congress, cards] = await Promise.all([
      load(`themes/${id}.json`, null), load("market.json", {}), load("insiders.json", { by_ticker: [] }), load("congress.json", { by_ticker: [] }),
      load("themes.json", []),
    ]);
    const isNew = !!cards.find(c => c.id === id)?.new;
    const latest = [...(th.changes || [])].sort((a, b) => String(b.date).localeCompare(String(a.date)))[0];
    const newTk = new Set(isNew && latest ? (latest.tickers || []).map(x => String(x).toUpperCase()) : []);
    const changeLog = t => {
      const log = [...(t.changes || [])].sort((a, b) => String(b.date).localeCompare(String(a.date))).slice(0, 6);
      if (!log.length) return "";
      return `<div class="change-log"><h4>What changed</h4>${log.map((c, i) => `<div class="wn-row"><div class="wn-label">${i === 0 && isNew ? NEW : ""}<span class="mono small">${esc(c.date)}</span></div><div class="small">${esc(c.what)}${c.for_you ? `<div class="for-you"><b>For you:</b> ${esc(c.for_you)}</div>` : ""}</div></div>`).join("")}</div>`;
    };
    if (!th) { view.innerHTML = `<div class="empty">Theme not found.</div>`; return; }
    const ins = new Set((insiders.by_ticker || []).map(r => r.ticker));
    const con = new Set((congress.by_ticker || []).filter(r => r.net_buyers > 0 || r.leaders?.length).map(r => r.ticker));

    const tile = c => {
      const t = (c.ticker || "").toUpperCase(), m = market[t];
      if (!t) return `<div class="co" style="cursor:default"><div class="row1"><b class="small">${esc(c.name)}</b>${chip("Private")}</div>
        <div class="role">${esc(c.role)}</div><div class="flags">${c.chokepoint ? chip("Chokepoint", "warn") : ""}</div></div>`;
      return `<button class="co ${c.chokepoint ? "choke" : ""}" data-tk="${esc(t)}">
        <div class="row1"><span class="mono">${newTk.has(t) ? NEW : ""}<span class="dot ${m ? m.trend : ""}"></span> <b>${esc(t)}</b></span>${m ? pct(m.chg_3m) : `<span class="small muted">${c.us_tradable === false ? "foreign" : ""}</span>`}</div>
        <div class="name">${esc(c.name)}${c.listing ? ` <span class="muted">· ${esc(c.listing)}</span>` : ""}</div><div class="role">${esc(c.role)}</div>
        <div class="flags">${c.buyout ? chip("Buyout pending", "down") : ""}${c.chokepoint ? chip("Chokepoint", "warn") : ""}${c.exposure ? chip(c.exposure) : ""}${ins.has(t) ? chip("Insider buy", "up") : ""}${con.has(t) ? chip("Congress buy", "up") : ""}${m?.breakout_setup ? chip("Setup", "accent") : ""}</div>
      </button>`;
    };

    view.innerHTML = `
      <a href="#/themes" class="back">← All themes</a>
      <div class="card hero">
        <div class="chips" style="margin-bottom:8px">${th.verified === false ? chip("Not yet verified: numbers from older data, check before acting", "down") : ""}${th.emerging ? chip("Emerging", "warn") : ""}${chip(`Updated ${th.updated}`)}</div>
        <h2>${esc(th.name)}</h2>
        <p style="margin-top:8px">${esc(th.thesis)}</p>
        ${th.money_source ? `<p class="small"><b>Where the money comes from:</b> ${esc(th.money_source)}</p>` : ""}
        ${changeLog(th)}
        ${th.anchor ? `<h4 style="margin-top:14px">Anchor: ${tk(th.anchor.ticker)}</h4><ul class="small">${(th.anchor.facts || []).map(f => `<li>${esc(f)}</li>`).join("")}</ul>` : ""}
      </div>

      ${(th.pipeline || []).length ? `<div class="section-head"><h2>What's coming</h2></div>
      <div class="card timeline">${th.pipeline.map(p => `<div class="t">${esc(p.timing)}</div><div><b>${esc(p.product)}</b><div class="small muted">${esc(p.what_changes_for_suppliers)}</div></div>`).join("")}</div>` : ""}

      <div class="section-head"><h2>The chain</h2>
        <div class="legend"><span><span class="dot uptrend"></span> uptrend</span><span><span class="dot mixed"></span> mixed</span><span><span class="dot downtrend"></span> downtrend</span><span>${chip("Chokepoint", "warn")} sole or dominant supplier</span><span>% = 3 month change</span></div></div>
      <div class="card chain">${th.layers.map(l => `
        <div class="layer">
          <div><div class="lname">${esc(l.name)}</div><div class="why">${esc(l.why)}</div>
            <div class="bneck">${chip(`Bottleneck: ${l.bottleneck}`, l.bottleneck === "high" ? "down" : l.bottleneck === "medium" ? "warn" : "")}</div>
            <div class="small muted" style="margin-top:4px">${esc(l.bottleneck_reason || "")}</div></div>
          <div class="cos">${(l.companies || []).map(tile).join("")}</div>
        </div>`).join("")}</div>

      <div class="grid g2" style="margin-top:28px">
        <div><div class="section-head"><h2>Second order ideas</h2></div><div class="card stack">${(th.second_order || []).map(s => `
          <div><b>${esc(s.idea)}</b><div style="margin:4px 0">${tkList(s.tickers)}</div><p class="small muted">${esc(s.why)}</p></div>`).join("")}</div></div>
        <div><div class="section-head"><h2>Risks</h2></div><div class="card stack">${(th.risks || []).map(r => `
          <div><b>${esc(r.risk)}</b><div style="margin:4px 0">${tkList(r.who_gets_hurt)}</div><p class="small muted">Watch for: ${esc(r.signal)}</p></div>`).join("")}</div></div>
      </div>
      <div class="section-head"><h2>Leading indicators</h2></div>
      ${table([{ key: "name", label: "Indicator" }, { key: "why", label: "Why it matters", wrap: true }, { key: "cadence", label: "How often" }], th.indicators || [])}
      ${sources(th.sources)}`;
  }

  /* ---------- Lineup ---------- */
  async function renderLineup() {
    const [rows, market, themes] = await Promise.all([load("lineup.json", []), load("market.json", {}), load("themes.json", [])]);
    const max = Math.max(1, ...rows.map(r => r.score));
    const enrich = rows.map(r => ({ ...r, chg_3m: market[r.ticker]?.chg_3m ?? null, from_high: market[r.ticker]?.from_52w_high ?? null, trend: market[r.ticker]?.trend || "" }));
    const draw = theme => {
      const list = enrich.filter(r => !theme || r.themes.includes(theme)).slice(0, 200);
      $("#lineup-table").innerHTML = table([
        { key: "score", label: "Score", num: true, render: r => `<div style="display:flex;gap:8px;align-items:center;justify-content:flex-end"><div class="bar"><span style="width:${Math.max(0, r.score) / max * 100}%"></span></div><span class="mono">${r.score}</span></div>` },
        { key: "ticker", label: "Ticker", render: r => tk(r.ticker) },
        { key: "name", label: "Company", render: r => `<span class="small">${esc(r.name)}</span>` },
        { key: "reasons", label: "Why it lines up", wrap: true, render: r => `<div class="reasons">${r.reasons.map(x => chip(x.text, x.tone)).join("")}</div>` },
        { key: "verdict", label: "Verdict", render: r => `${r.verdict_was ? NEW : ""}${chip(r.verdict, VERDICT_TONE[r.verdict] || "")}${r.verdict_was ? `<div class="small muted">was ${esc(r.verdict_was)}</div>` : ""}` },
        { key: "quality", label: "Fundamentals", wrap: true, render: r => qualityCell(r.quality) },
        { key: "chg_3m", label: "3 mo", num: true, render: r => pct(r.chg_3m) },
        { key: "from_high", label: "From 52w high", num: true, render: r => pct(r.from_high) },
        { key: "themes", label: "Themes", wrap: true, render: r => `<span class="small muted">${esc(r.themes.join(", "))}</span>` },
      ], list, { sortKey: "score", filter: "lineup", verdictFilter: true });
    };
    view.innerHTML = `
      <div class="section-head"><div><h2>Lineup</h2>
        <p class="muted">Where the story, the smart money and the chart agree. Every stock in every theme gets points for being a chokepoint or pure play, insider buying, Congress leader buying, a healthy trend or breakout setup, and buyers' volume (more volume on up days than down days). Downtrends and sellers' volume lose points. High score means look closer, not buy.</p>
        <details class="small" style="margin-top:6px"><summary><b>How the Score is counted</b></summary>
          <p>Points from the money trail:</p>
          <ul class="checks"><li><b>Chokepoint supplier:</b> +3 (owns something the theme cannot do without).</li>
          <li><b>Pure play:</b> +2, major exposure +1.</li>
          <li><b>In more than one theme:</b> +1 per extra theme, up to +2.</li>
          <li><b>Insider buying:</b> +3 for a cluster (2 or more), +1.5 for one insider, and +1 more when the CEO or CFO bought.</li>
          <li><b>Congress:</b> +2 for a party leader buying, otherwise +0.5 per net buyer, up to +1.5.</li>
          <li><b>Great investors (13F):</b> +1 per buyer, up to +2. Minus 0.5 per seller, up to -1.</li></ul>
          <p>Points from the chart:</p>
          <ul class="checks"><li><b>Uptrend:</b> +2. <b>Downtrend:</b> -2.</li>
          <li><b>Beating the S&amp;P 500 over 3 months:</b> +1.</li>
          <li><b>Buyers' volume</b> (up day volume 1.2x down day volume or more): +1. <b>Sellers' volume</b> (under 0.8x): -1.</li>
          <li><b>Breakout setup now:</b> +2.</li></ul>
          <p>A score around 10 or more means the story, the smart money and the chart all agree. Around 4 to 6 is one or two of them. The score says where to look. The verdict and the chart say whether to buy.</p></details></div></div>
      <div class="filters" id="lineup-filter"><button class="on" data-theme="">All themes</button>${themes.map(t => `<button data-theme="${esc(t.name)}">${esc(t.name)}</button>`).join("")}</div>
      <div id="lineup-table"></div>`;
    draw("");
    $("#lineup-filter").onclick = e => {
      const btn = e.target.closest("button"); if (!btn) return;
      $("#lineup-filter").querySelectorAll("button").forEach(x => x.classList.toggle("on", x === btn));
      draw(btn.dataset.theme);
    };
  }

  /* ---------- Smart money ---------- */
  async function renderSmart() {
    const [insiders, congress] = await Promise.all([load("insiders.json", { by_ticker: [] }), load("congress.json", { by_ticker: [], trades: [], sources: [] })]);
    const ins = insiders.by_ticker || [];
    const conBy = congress.by_ticker || [];
    const trades = (congress.trades || []).slice(0, 150);
    view.innerHTML = `
      <div class="filters" style="margin-bottom:12px"><a class="on" href="#/smart">Insiders and Congress</a><a href="#/legends">Great minds (Buffett, Dalio and more)</a></div>
      <div class="section-head"><div><h2>Insider buying</h2>
        <p class="muted">Executives and directors buying their own stock with their own cash in the last 30 days, $50K or more. Clusters (2 or more insiders) and CEO or CFO buys carry the most weight. This has the strongest research behind it of anything on this page.</p>
        <details class="small" style="margin-top:6px"><summary><b>What the Score means</b></summary>
          <p>The score ranks how strong each company's insider buying is. It adds three things:</p>
          <ul class="checks"><li><b>How many insiders bought:</b> 2 points each, up to 5 people (10 points). Several insiders buying together (a cluster) is the strongest signal.</li>
          <li><b>The most senior buyer:</b> CEO 3 points; CFO, President, COO or Chair 2; a director or 10% owner 1. The CEO knows the most.</li>
          <li><b>Money spent:</b> 1 point per $1 million bought, up to 5.</li></ul>
          <p>So 3 insiders led by the CEO, buying $2 million in total, score 6 + 3 + 2 = 11. Above about 10 is strong. Under 5 is one person with a small buy: worth noting, not acting on alone.</p></details></div>
        <span class="small muted">As of ${esc(insiders.as_of || "n/a")}</span></div>
      <div class="filters" id="ins-filter"><button class="on" data-f="all">All</button><button data-f="cluster">Clusters only</button><button data-f="theme">In my themes</button></div>
      <div id="ins-table"></div>

      <div class="section-head"><div><h2>Congress</h2>
        <p class="muted">Disclosed trades filed in the last 60 days. Members can report up to 45 days late, so check the lag column. Copying Congress as a whole has shown no reliable edge. Party leaders are the exception, so they are flagged. Use this as a clue about where policy is heading, not as a buy signal.</p></div>
        <span class="small muted">Source: ${esc((congress.sources || []).join(", ") || "none worked on the last run")}</span></div>
      ${table([
        { key: "ticker", label: "Ticker", render: r => tk(r.ticker) },
        { key: "net_buyers", label: "Net buyers", num: true },
        { key: "buyers", label: "Bought", wrap: true, render: r => `<span class="small">${esc(r.buyers.join(", "))}</span>` },
        { key: "sellers", label: "Sold", wrap: true, render: r => `<span class="small muted">${esc(r.sellers.join(", "))}</span>` },
        { key: "leaders", label: "Leader", wrap: true, render: r => r.leaders.length ? chip(r.leaders.join(", "), "warn") : "" },
        { key: "buy_amount_min", label: "Bought at least", num: true, render: r => money(r.buy_amount_min) },
        { key: "themes", label: "Themes", wrap: true, render: r => `<span class="small muted">${esc((r.themes || []).join(", "))}</span>` },
      ], conBy, { sortKey: "net_buyers", empty: "No Congress data on the last run." })}
      <div class="section-head"><h3>Recent filings</h3></div>
      ${table([
        { key: "filed", label: "Filed" }, { key: "traded", label: "Traded" },
        { key: "lag_days", label: "Lag (days)", num: true },
        { key: "person", label: "Member", render: r => `${esc(r.person)} ${r.leader ? chip(r.leader, "warn") : ""}` },
        { key: "chamber", label: "Chamber" },
        { key: "type", label: "Type", render: r => chip(r.type, r.type === "buy" ? "up" : r.type === "sell" ? "down" : "") },
        { key: "ticker", label: "Ticker", render: r => tk(r.ticker) },
        { key: "amount", label: "Amount" },
      ], trades, { sortKey: "filed", empty: "No filings on the last run." })}`;

    const drawIns = f => {
      const list = ins.filter(r => f === "all" || (f === "cluster" && r.cluster) || (f === "theme" && r.themes?.length));
      $("#ins-table").innerHTML = table([
        { key: "score", label: "Score", num: true },
        { key: "ticker", label: "Ticker", render: r => tk(r.ticker) },
        { key: "company", label: "Company", render: r => `<span class="small">${esc(r.company)}</span>` },
        { key: "insiders", label: "Insiders", num: true, render: r => `${r.insiders} ${r.cluster ? chip("Cluster", "up") : ""}` },
        { key: "top_role", label: "Most senior" },
        { key: "total_value", label: "Total bought", num: true, render: r => money(r.total_value) },
        { key: "avg_price", label: "Avg price", num: true, render: r => r.avg_price ? `$${r.avg_price}` : "" },
        { key: "last_trade", label: "Last trade" },
        { key: "themes", label: "Themes", wrap: true, render: r => `<span class="small muted">${esc((r.themes || []).join(", "))}</span>` },
      ], list, { sortKey: "score", empty: "No insider data on the last run." });
    };
    drawIns("all");
    $("#ins-filter").onclick = e => {
      const btn = e.target.closest("button"); if (!btn) return;
      $("#ins-filter").querySelectorAll("button").forEach(x => x.classList.toggle("on", x === btn));
      drawIns(btn.dataset.f);
    };
  }

  /* ---------- Setups ---------- */
  /* Account settings live only in this browser, never in the public repo. */
  const ACCT_KEY = "moneytrail.account";
  const getAcct = () => {
    try { return { size: 50000, risk: 1, maxPos: 20, ...JSON.parse(localStorage.getItem(ACCT_KEY) || "{}"), ...(renderSetups.override || {}) }; }
    catch { return { size: 50000, risk: 1, maxPos: 20 }; }
  };
  const sizeShares = (r, a) => {
    if (!r.risk_per_share || !r.entry) return 0;
    const byRisk = Math.floor((a.size * a.risk / 100) / r.risk_per_share);
    const byCap = Math.floor((a.size * a.maxPos / 100) / r.entry);
    return Math.max(0, Math.min(byRisk, byCap));
  };

  function decisionCard(c) {
    const p = c.plan || {};
    const checks = (c.checks || []).map(x => `<span class="chip ${x.ok === true ? "up" : x.ok === false ? "down" : ""}">${x.ok === true ? "✓" : x.ok === false ? "✗" : "?"} ${esc(x.name)}</span>`).join("");
    const plan = c.kind === "Swing"
      ? `<div><div class="k">Entry</div><div class="v">$${p.entry}</div></div><div><div class="k">Stop</div><div class="v">$${p.stop} <span class="small muted">(${p.risk_pct}%)</span></div></div>
         <div><div class="k">Target</div><div class="v">$${p.target}</div></div><div><div class="k">Reward for risk</div><div class="v">${p.reward_risk == null ? "n/a" : p.reward_risk + " to 1"}</div></div>`
      : `<div><div class="k">Strike</div><div class="v">$${p.strike}</div></div><div><div class="k">Expiry</div><div class="v">${esc(p.expiration || "")}</div></div>
         <div><div class="k">Premium</div><div class="v">${p.premium == null ? "n/a" : "$" + p.premium}</div></div><div><div class="k">Annualized</div><div class="v">${p.annualized_pct == null ? "n/a" : p.annualized_pct + "%"}</div></div>`;
    const smart = (c.smart || []).length ? c.smart.map(x => `<span class="${x.tone === "up" ? "up" : "down"}">${x.tone === "up" ? "▲" : "▼"} ${esc(x.text)}</span>`).join(" · ") : `<span class="muted">None found</span>`;
    const a = c.analyst;
    const analyst = a ? `${esc(a.rating || "")}${a.target ? `, target $${a.target}` : ""}${a.as_of ? ` <span class="muted">(${esc(a.as_of)}, ${esc(a.source || "analysts")})</span>` : ""}` : `<span class="muted">Not checked yet</span>`;
    const alerts = (c.alerts || []).length ? c.alerts.map(x => `$${x.level} ${esc(x.kind || "")}`).join(", ") : `<span class="muted">None set</span>`;
    return `<div class="card decision">
      <div class="chips" style="margin-bottom:6px">${tk(c.ticker)} ${chip(c.kind)} ${c.verdict ? chip(c.verdict, VERDICT_TONE[c.verdict] || "") : chip("No verdict")}<span class="small muted">$${c.price}</span></div>
      <div class="kv" style="margin:8px 0">${plan}</div>
      ${c.kind === "Swing" && p.confirm ? `<p class="small"><b>Confirm:</b> ${esc(p.confirm)}</p>` : ""}
      ${c.kind !== "Swing" && p.status ? `<p class="small"><b>Quote:</b> ${esc(p.status)}</p>` : ""}
      <p class="small"><b>Earnings:</b> ${c.earnings ? `${esc(c.earnings)} <span class="muted">(${c.earnings_days} days)</span>` : `<span class="down">Not found</span>`}
        · <b>Smart money:</b> ${smart}</p>
      <p class="small"><b>Analysts:</b> ${analyst} · <b>Phone alerts:</b> ${alerts}</p>
      ${checks ? `<div class="small"><b>Chart check:</b> ${checks}</div>` : ""}
      <p class="reason-not"><b>Reason not to:</b> ${esc(c.top_reason_not)}</p>
      ${(c.against || []).length > 1 ? `<details class="small"><summary>${c.against.length - 1} more</summary><ul>${c.against.slice(1).map(x => `<li>${esc(x)}</li>`).join("")}</ul></details>` : ""}
    </div>`;
  }

  async function renderSetups() {
    const s = await load("setups.json", { swing: [], csp: [] });
    const cardData = await load("cards.json", { cards: [] });
    const vix = await load("vix.json", {});
    const rng = await load("ranges.json", { breaks_up: [], breaks_down: [], watch_up: [], watch_down: [] });
    const bpData = await load("buypoints.json", { by_ticker: {} });
    const bt = await load("backtests.json", {});
    const a = getAcct();
    const smartCol = { key: "smart", label: "Smart money", wrap: true, render: r => (r.smart || []).length
      ? (r.smart || []).map(x => `<div class="smart-tag ${x.tone === "up" ? "bull" : "bear"}">${x.tone === "up" ? "▲" : "▼"} ${esc(x.text)}</div>`).join("")
      : `<span class="small muted">None found</span>` };
    const backed = r => (r.smart || []).some(x => x.tone === "up");
    const smartRows = [...(s.swing || []).map(r => ({ ...r, kind: "Swing" })), ...(s.csp || []).map(r => ({ ...r, kind: "Put" })), ...(s.csp_ideas || []).map(r => ({ ...r, kind: "Put idea" }))].filter(backed);
    const themeCol = { key: "themes", label: "Themes", wrap: true, render: r => { const t = r.themes || [];
      return `<span class="small muted" title="${esc(t.join(", "))}">${esc(t.slice(0, 2).join(", "))}${t.length > 2 ? ` +${t.length - 2} more` : ""}</span>`; } };
    const volShort = n => n == null ? "" : n >= 1e6 ? `${(n / 1e6).toFixed(1)}M` : `${Math.round(n / 1e3)}K`;
    const breakCols = [
      { key: "ticker", label: "Ticker", render: r => tk(r.ticker) },
      { key: "note", label: "Volume check", wrap: true, render: r => `<span class="small ${!r.holding ? "muted" : r.confirmed ? (r.side === "up" ? "up" : "down") : "warn"}">${esc(r.note)}</span>` },
      { key: "rvol", label: "Break day vol", num: true, render: r => r.rvol == null ? "" : `<b class="${r.rvol >= 1.5 ? (r.side === "up" ? "up" : "down") : ""}">${r.rvol}x</b>` },
      { key: "level", label: "Level", num: true }, { key: "price", label: "Price", num: true },
      { key: "range_low", label: "Range low", num: true }, { key: "range_high", label: "Range high", num: true },
      { key: "date", label: "Broke on" }, themeCol,
    ];
    const ad = rng.after_drop || {};
    const ctx = r => r.context ? `<div class="small warn">${esc(r.context)}</div>` : `<div class="small up">Not in a downtrend</div>`;
    const dropCol = { key: "drop_pct", label: "The drop", num: true, render: r => `<span class="down">${r.drop_pct}%</span> <span class="small muted">${esc(r.drop_date)}</span>` };
    const dropBreakCols = [
      { key: "ticker", label: "Ticker", render: r => tk(r.ticker) },
      { key: "note", label: "Volume check", wrap: true, render: r => `<span class="small ${!r.holding ? "muted" : r.confirmed ? (r.side === "up" ? "up" : "down") : "warn"}">${esc(r.note)}</span>${ctx(r)}` },
      { key: "rvol", label: "Break day vol", num: true, render: r => r.rvol == null ? "" : `<b class="${r.rvol >= 1.5 ? (r.side === "up" ? "up" : "down") : ""}">${r.rvol}x</b>` },
      { key: "level", label: "Level", num: true }, { key: "price", label: "Price", num: true }, dropCol,
      { key: "date", label: "Broke on" }, themeCol,
    ];
    const baseCols = [
      { key: "ticker", label: "Ticker", render: r => tk(r.ticker) }, dropCol,
      { key: "base_days", label: "Days in box", num: true }, { key: "price", label: "Price", num: true },
      { key: "low", label: "Box bottom", num: true }, { key: "high", label: "Box top", num: true },
      { key: "to_high_pct", label: "To top", num: true, render: r => `${r.to_high_pct}%` },
      { key: "to_low_pct", label: "To bottom", num: true, render: r => `${r.to_low_pct}%` },
      { key: "volume_needed", label: "Break needs", num: true, render: r => volShort(r.volume_needed) },
      { key: "context", label: "Trend", wrap: true, render: ctx }, themeCol,
    ];
    const bpRows = Object.entries(bpData.by_ticker || {}).flatMap(([t, b]) => (b.points || []).map(p => ({ ticker: t, price: b.price, themes: b.themes, ...p })));
    const nearRows = bpRows.filter(r => r.ready || (r.distance_pct != null && r.distance_pct <= 3));
    const blocked = new Set([...(s.swing || []), ...(s.csp_ideas || [])].map(r => r.ticker));
    (await load("longterm.json", { buy: [] })).buy.forEach(r => blocked.add(r.ticker));
    const noneRows = [...blocked].filter(t => bpData.by_ticker?.[t]?.none?.level).map(t => ({ ticker: t, price: bpData.by_ticker[t].price, ...bpData.by_ticker[t].none }));
    const btCell = r => { const x = (bt[r.ticker] || {})[r.kind]; return x ? `<span class="small ${x.profit_factor < 1.1 ? "down" : x.profit_factor >= 1.4 ? "up" : ""}">${Math.round(100 * x.win_rate)}% wins, wins ${x.win_loss}x losses, PF ${x.profit_factor}${x.profit_factor < 1 ? " (lost money)" : ""}<br><span class="muted">${x.trades} trades since ${esc(x.since || "")}</span></span>` : `<span class="small muted">Not tested</span>`; };
    const bpCols = [
      { key: "ticker", label: "Ticker", render: r => tk(r.ticker) },
      { key: "kind", label: "Kind", render: r => chip(r.kind, r.kind === "Long term" ? "up" : "") },
      { key: "status", label: "Status", wrap: true, render: r => `<span class="small ${r.ready ? "up" : ""}">${esc(r.status)}</span><div class="small muted">${esc(r.why)}</div>` },
      { key: "price", label: "Price", num: true },
      { key: "level", label: "Buy point", num: true, render: r => r.zone_low !== r.zone_high ? `<b>${r.level}</b><div class="small muted">${r.zone_low} to ${r.zone_high}</div>` : `<b>${r.level}</b>` },
      { key: "stop", label: "Stop", num: true, render: r => `${r.stop}${r.kind === "Long term" ? `<div class="small muted">rethink under</div>` : r.risk_pct != null ? `<div class="small ${r.risk_pct > 6 ? "warn" : "muted"}">${r.risk_pct}%</div>` : ""}` },
      { key: "distance_pct", label: "Away", num: true, render: r => r.distance_pct == null ? "" : `${r.distance_pct}%` },
      { key: "confirm", label: "Confirm", wrap: true, render: r => `<span class="small">${esc(r.confirm)}</span>` },
      { key: "bt", label: "Backtest (TradingView)", wrap: true, render: btCell }, themeCol,
    ];
    const watchCols = (key, label) => [
      { key: "ticker", label: "Ticker", render: r => tk(r.ticker) }, { key: "price", label: "Price", num: true },
      { key: "high", label: "Top", num: true }, { key: "low", label: "Bottom", num: true },
      { key, label, num: true, render: r => `${r[key]}%` },
      { key: "volume_needed", label: "Break needs", num: true, render: r => volShort(r.volume_needed) }, themeCol,
    ];
    const swing = (s.swing || []).map(r => { const sh = sizeShares(r, a); return { ...r, my_shares: sh, my_cost: Math.round(sh * r.entry), my_loss: Math.round(sh * r.risk_per_share) }; });
    const csp = (s.csp || []).map(r => ({ ...r, pct_of_acct: r.strike ? Math.round(1000 * r.strike * 100 / a.size) / 10 : null }));
    const ideas = (s.csp_ideas || []).map(r => ({ ...r, pct_of_acct: r.strike ? Math.round(1000 * r.strike * 100 / a.size) / 10 : null }));
    view.innerHTML = `
      <div class="section-head"><div><h2>Decision cards</h2>
        <p class="muted">One card per live idea, with everything needed to decide. The reason not to comes from the rules, so read it first. A card is not a buy: a swing still needs a close over the entry on 1.5 times normal volume, and a put needs a live bid.</p></div>
        <span class="small muted">Prices as of ${esc(cardData.as_of || s.as_of || "n/a")}</span></div>
      ${(cardData.cards || []).length ? `<div class="grid g2">${cardData.cards.map(decisionCard).join("")}</div>` : `<div class="card small muted">No live ideas today. Sitting in cash is a position.</div>`}
      ${smartRows.length ? `<div class="card smart-banner"><h3>${impact("helped")} Smart money is buying ${smartRows.length === 1 ? "this setup" : "these setups"}</h3>
        ${smartRows.map(r => `<div class="wn-row"><div class="wn-label">${tk(r.ticker)} <span class="small muted">${esc(r.kind)}</span></div><div class="small">${r.smart.filter(x => x.tone === "up").map(x => esc(x.text)).join(" · ")}</div></div>`).join("")}
        <p class="small muted" style="margin:8px 0 0">Insider buys are the strongest clue. Congress and great investor filings are older (up to 45 days and 4 months), so treat them as confirmation, not a trigger. The chart and volume still decide the entry.</p></div>`
        : `<div class="card smart-banner quiet small muted">No smart money buying on today's setups. They stand on the chart alone.</div>`}
      <div class="card" style="margin-bottom:20px">
        <h4>Your account (saved only in this browser, never uploaded)</h4>
        <form id="acct" class="filters" style="align-items:center;margin:0">
          <label class="small">Account size $ <input name="size" type="number" min="1000" step="1000" value="${a.size}" class="acct-in"></label>
          <label class="small">Risk per trade % <input name="risk" type="number" min="0.1" max="5" step="0.1" value="${a.risk}" class="acct-in"></label>
          <label class="small">Max position % <input name="maxPos" type="number" min="1" max="100" step="1" value="${a.maxPos}" class="acct-in"></label>
          <button type="submit" class="on">Update sizes</button>
        </form>
      </div>
      <div class="section-head"><div><h2>Swing breakouts</h2>
        <p class="muted">Above a rising 50 and 200 day, tight base near the high, volume drying up, beating SPY, earnings at least 2 weeks away. Entry is a buy stop over the pivot. The stop sits 2 to 3 times the average daily range (ATR) under the entry, starting from the base low; setups with a stop past 12% are skipped. Targets are 2 to 1 (minimum) and 3 to 1. Shares are sized so a stop out loses ${a.risk}% of your account.</p>
        <p class="muted"><b>Volume is the confirmation.</b> Up/down vol is volume on up days divided by volume on down days over 50 days: above 1.2 means buyers are accumulating, below 1 means sellers are in control and the name is filtered out. Quiet volume while the base forms is good. On breakout day you want at least 1.5 times normal volume ("Breakout needs"). A breakout on light volume fails often, so wait or skip.</p></div>
        <span class="small muted">Prices as of ${esc(s.as_of || "n/a")}</span></div>
      ${table([
        { key: "ticker", label: "Ticker", render: r => tk(r.ticker) }, smartCol,
        { key: "volume_note", label: "Volume check", wrap: true, render: r => r.volume_note ? `<span class="small">${esc(r.volume_note)}</span>` : `<span class="small muted">Volume loads with the next price refresh</span>` },
        { key: "up_down_vol", label: "Up/down vol", num: true, render: r => r.up_down_vol == null ? "" : `<b class="${r.up_down_vol >= 1.2 ? "up" : r.up_down_vol < 1 ? "down" : ""}">${r.up_down_vol}</b>` },
        { key: "breakout_volume", label: "Breakout needs", num: true, render: r => r.breakout_volume ? (r.breakout_volume >= 1e6 ? `${(r.breakout_volume / 1e6).toFixed(1)}M` : `${Math.round(r.breakout_volume / 1e3)}K`) : "" },
        { key: "rvol", label: "Last day vol", num: true, render: r => r.rvol == null ? "" : `<span class="${r.rvol >= 1.5 ? "up" : ""}">${r.rvol}x</span>` },
        { key: "score", label: "Score", num: true },
        { key: "price", label: "Price", num: true }, { key: "entry", label: "Entry", num: true }, { key: "stop", label: "Stop", num: true },
        { key: "risk_pct", label: "Risk %", num: true }, { key: "target_2r", label: "Target 2R", num: true }, { key: "target_3r", label: "Target 3R", num: true },
        { key: "my_shares", label: "Shares", num: true }, { key: "my_cost", label: "Cost", num: true, render: r => money(r.my_cost) },
        { key: "my_loss", label: "Loss if stopped", num: true, render: r => money(r.my_loss) },
        { key: "vs_spy_3mo_pct", label: "vs SPY 3mo", num: true, render: r => pct(r.vs_spy_3mo_pct) },
        { key: "chg_1m", label: "1 mo", num: true, render: r => pct(r.chg_1m) },
        { key: "chg_6m", label: "6 mo", num: true, render: r => pct(r.chg_6m) },
        { key: "earnings", label: "Earnings" }, themeCol,
      ], swing, { sortKey: "score", empty: "No breakouts passed every rule. Sitting in cash is a position." })}

      <div class="section-head"><div><h2>Buy points</h2>
        <p class="muted">Where a buy would make sense on the chart, the stop, and what has to happen first. <b>Breakout:</b> the top of a tight base, range or post-drop box; it counts only on a close over it on 1.5 times volume, and more than 5% over is extended. <b>Pullback:</b> stocks already in an uptrend, from the 21 day average down to the 50 day; buy on a close over the prior day's high with quiet selling. <b>Long term:</b> where the buy zone meets real support (the 50 day, the 200 day or a swing low); buy in pieces, and it doubles as a put strike. Stocks making lower highs and lower lows, or under a falling 200 day, get <b>no buy point</b>, only what would change that. The backtest column tests the same rule on that stock's own history in TradingView. A buy point is a level to watch, not a buy.</p></div>
        <span class="small muted">Prices as of ${esc(bpData.as_of || "n/a")}</span></div>
      <h4>Ready or within 3%</h4>
      ${table(bpCols, nearRows, { sortKey: "distance_pct", desc: false, empty: "No buy point is ready or within 3% today." })}
      <details class="card" style="margin:8px 0 16px"><summary>All buy points (${bpRows.length})</summary>${table(bpCols, bpRows, { sortKey: "distance_pct", desc: false })}</details>
      <h4>No buy point: on your lists but the chart says no</h4>
      ${table([
        { key: "ticker", label: "Ticker", render: r => tk(r.ticker) }, { key: "price", label: "Price", num: true },
        { key: "why", label: "Why not", wrap: true, render: r => `<span class="small">${esc(r.why)}</span>` },
        { key: "change", label: "What would change it", wrap: true, render: r => `<span class="small">${esc(r.change)}</span>` },
      ], noneRows, { empty: "Every name on your lists has a chart that allows a buy point." })}

      <div class="section-head"><div><h2>Breaking out / breaking down</h2>
        <p class="muted">Stocks that closed out of a tight range in the last 3 sessions. A range is the last 20 days, no deeper than 12%, with the Bollinger width under its 50 day average. <b>Volume is the confirmation:</b> a break counts only on at least 1.5 times the 50 day volume. On light volume it is weak, so wait. A break down is a warning, not a short: do not sell puts there, and wait before any long term buy.</p></div>
        <span class="small muted">Prices as of ${esc(rng.as_of || "n/a")}</span></div>
      <div class="grid g2">
        <div><h3 class="up">▲ Breaking up</h3>${table(breakCols, rng.breaks_up || [], { sortKey: "rvol", empty: "No range breaks up in the last 3 sessions." })}</div>
        <div><h3 class="down">▼ Breaking down</h3>${table(breakCols, rng.breaks_down || [], { sortKey: "rvol", empty: "No range breaks down in the last 3 sessions." })}</div>
      </div>
      <div class="section-head"><div><h3>Still in a range: the alert levels</h3>
        <p class="muted">The names closest to the top and the bottom of a tight range. Phone alerts sit at these edges. An alert means look at the chart and the volume. It is never a buy or sell by itself, because the alert fires on a touch and the rule needs a close.</p></div></div>
      <div class="grid g2">
        <div><h4>Near the top</h4>${table(watchCols("to_high_pct", "To top"), rng.watch_up || [], { sortKey: "to_high_pct", desc: false, empty: "No tight ranges near the top." })}</div>
        <div><h4>Near the bottom</h4>${table(watchCols("to_low_pct", "To bottom"), rng.watch_down || [], { sortKey: "to_low_pct", desc: false, empty: "No tight ranges near the bottom." })}</div>
      </div>

      <div class="section-head"><div><h2>Bases after a big drop</h2>
        <p class="muted">A stock that fell 8% or more in one day never looks quiet to the range test above, because the crash stays in the window. This scan finds the box it builds after the drop (at least 5 days, no deeper than 15%) and watches both edges. Normal volume leaves the crash day out, and a break still needs a close on 1.5 times that. Most of these are bounces inside a downtrend: a reason to check the chart, never a buy or a put by itself.</p></div>
        <span class="small muted">Prices as of ${esc(rng.as_of || "n/a")}</span></div>
      <div class="grid g2">
        <div><h3 class="up">▲ Broke up out of the box</h3>${table(dropBreakCols, ad.breaks_up || [], { sortKey: "rvol", empty: "No breaks up out of a post-drop box in the last 3 sessions." })}</div>
        <div><h3 class="down">▼ Broke down out of the box</h3>${table(dropBreakCols, ad.breaks_down || [], { sortKey: "rvol", empty: "No breaks down out of a post-drop box in the last 3 sessions." })}</div>
      </div>
      <h4>Building a box now</h4>
      ${table(baseCols, ad.bases || [], { sortKey: "drop_date", empty: "No stock is building a box after a big drop." })}

      ${vixCard(vix, "puts")}
      <div class="section-head"><div><h2>Cash secured puts</h2>
        <p class="muted">Strike at or below real support, 25 to 50 days out, no earnings before expiration. IV/HV above 1 means option premium is rich compared with how much the stock actually moves. Keep any one put under about 10% of your account.</p></div></div>
      ${table([
        { key: "ticker", label: "Ticker", render: r => tk(r.ticker) }, smartCol, { key: "price", label: "Price", num: true },
        { key: "support", label: "Support", num: true }, { key: "expiration", label: "Expiry" }, { key: "strike", label: "Strike", num: true },
        { key: "premium", label: "Premium", num: true }, { key: "annualized_pct", label: "Annualized %", num: true },
        { key: "breakeven", label: "Breakeven", num: true }, { key: "cushion_pct", label: "Cushion %", num: true },
        { key: "pct_of_acct", label: "% of acct per contract", num: true, render: r => r.pct_of_acct == null ? "" : `<span class="${r.pct_of_acct > 10 ? "down" : ""}">${r.pct_of_acct}%</span>` },
        { key: "iv_to_hv", label: "IV/HV", num: true }, { key: "earnings", label: "Earnings" }, themeCol,
      ], csp, { sortKey: "annualized_pct", empty: "No puts passed every rule on the last run." })}

      <div class="section-head"><div><h2>Put ideas from the daily brief</h2>
        <p class="muted">Every put the brief suggests shows up here with a real quote from the last price refresh, even when it breaks one of the rules above. The status says which rule, so you can decide. Ideas drop off after two weeks.</p></div></div>
      ${table([
        { key: "ticker", label: "Ticker", render: r => tk(r.ticker) }, smartCol, { key: "status", label: "Status", wrap: true,
          render: r => `<span class="${String(r.status).startsWith("Passes") ? "up" : String(r.status).startsWith("Check") ? "warn" : "muted"}">${esc(r.status)}</span>` },
        { key: "price", label: "Price", num: true }, { key: "idea_strike", label: "Brief strike", num: true },
        { key: "expiration", label: "Expiry" }, { key: "strike", label: "Strike", num: true }, { key: "premium", label: "Premium", num: true },
        { key: "annualized_pct", label: "Annualized %", num: true }, { key: "breakeven", label: "Breakeven", num: true },
        { key: "pct_of_acct", label: "% of acct per contract", num: true, render: r => r.pct_of_acct == null ? "" : `<span class="${r.pct_of_acct > 10 ? "down" : ""}">${r.pct_of_acct}%</span>` },
        { key: "earnings", label: "Earnings" }, { key: "why", label: "Why", wrap: true, render: r => `<span class="small muted">${esc(r.why)}</span>` },
        { key: "quoted", label: "Quoted" },
      ], ideas, { sortKey: "annualized_pct", empty: "The brief has no put ideas right now." })}`;
    $("#acct").onsubmit = e => {
      e.preventDefault();
      const f = new FormData(e.target);
      const next = { size: +f.get("size") || 50000, risk: +f.get("risk") || 1, maxPos: +f.get("maxPos") || 20 };
      try { localStorage.setItem(ACCT_KEY, JSON.stringify(next)); } catch { /* private window: sizes still update for this view */ }
      Object.assign(a, next);
      renderSetups.override = next;
      renderSetups();
    };
  }

  /* ---------- Verdicts ---------- */
  const qualityCell = q => !q ? `<span class="small muted">n/a</span>`
    : `<span class="chip ${q.passed === q.known && q.known >= 4 ? "up" : q.passed >= 4 ? "accent" : q.passed >= 3 ? "warn" : "down"}" title="${esc(q.failed.length ? "Fails: " + q.failed.join(", ") : "Passes every known check")}">${q.passed} of ${q.known}</span>${q.failed.length ? `<div class="small muted">${esc(q.failed.join(", "))}</div>` : ""}`;
  const VERDICT_TONE = { "Buy zone now": "up", "Buy zone, wait for the chart": "warn", "Accumulate on pullback": "accent", "Wait": "warn", "Avoid": "down", "Buyout pending": "down" };
  const vchip = v => v ? chip(v.verdict, VERDICT_TONE[v.verdict] || "") : chip("No verdict");
  const zoneText = v => v && v.zone ? `$${v.zone.low} to $${v.zone.high}` : "";
  function verdictCard(v) {
    if (!v) return "";
    const q = v.quality ? Object.entries(v.quality.checks).map(([k, ok]) =>
      `<span class="chip ${ok === true ? "up" : ok === false ? "down" : ""}">${ok === true ? "✓" : ok === false ? "✗" : "?"} ${esc(k)}</span>`).join("") : "";
    return `<div class="card verdict" style="margin:12px 0">
      <div class="chips" style="margin-bottom:6px">${v.new ? NEW : ""}${vchip(v)}${v.new && v.was ? `<span class="small muted">was ${esc(v.was)}</span>` : ""}${v.fair ? chip(v.fair.stage === "early" ? "Early stage" : "Profitable") : ""}</div>
      ${v.zone ? `<div class="kv" style="margin:8px 0">
        <div><div class="k">Buy zone</div><div class="v">$${v.zone.low} to $${v.zone.high}</div></div>
        <div><div class="k">Fair value</div><div class="v">$${v.fair.low} to $${v.fair.high}</div></div></div>` : ""}
      <p class="small">${(v.reasons || []).map(esc).join(" ")}</p>
      ${v.chart ? `<div class="small" style="margin-top:6px"><b>Chart check:</b> ${Object.entries(v.chart.checks).map(([k, ok]) => `<span class="chip ${ok === true ? "up" : ok === false ? "down" : ""}">${ok === true ? "✓" : ok === false ? "✗" : "?"} ${esc(k)}</span>`).join("")}</div>` : ""}
      ${v.thesis_broken_if ? `<p class="small muted"><b>Thesis broken if:</b> ${esc(v.thesis_broken_if)}</p>` : ""}
      ${q ? `<div class="chips">${q}</div>` : ""}
      ${v.fair ? `<p class="small muted" style="margin-top:8px">${esc(v.fair.method)}. <a href="#/method">How verdicts work</a></p>` : ""}
    </div>`;
  }

  /* ---------- Innovation radar ---------- */
  const STAGES = ["lab", "pilot", "early adoption", "mass market"];
  const stageBar = stage => {
    const i = STAGES.indexOf(stage);
    return `<div class="stagebar" title="${esc(stage)}">${STAGES.map((st, j) => `<span class="${j <= i ? "on" : ""}">${esc(st)}</span>`).join("")}</div>`;
  };
  const ROLES = [["pure play", "Pure plays"], ["picks and shovels", "Picks and shovels"], ["adopter", "Big adopters"], ["at risk", "At risk"]];

  async function renderInnovation() {
    const cards = await load("innovations.json", []);
    view.innerHTML = `
      <div class="section-head"><div><h2>Innovation radar</h2>
        <p class="muted">Every industry, same depth. Each innovation shows how far along adoption is, the evidence it is moving, where it spreads, the bottleneck, and the stocks lined up behind it with a long term verdict. <a href="#/method">How verdicts work</a></p></div></div>
      ${cards.length ? "" : `<div class="empty">The radar is being researched. Check back after the next refresh.</div>`}
      <div class="grid g3">${cards.map(c => `
        <article class="card theme-card ${c.new ? "is-new" : ""}" data-ind="${esc(c.id)}" tabindex="0">
          <div class="chips">${c.new ? NEW : ""}${chip(`${c.innovations.length} innovations`)}${chip(`${c.stocks} stocks`)}${c.buy_zone_now.length ? chip(`${c.buy_zone_now.length} in buy zone`, "up") : ""}</div>
          <h3>${esc(c.industry)}</h3>
          ${c.new && c.latest_change ? `<p class="small theme-change"><b>Just changed (${esc(c.latest_change.date)}):</b> ${esc(c.latest_change.what)}</p>` : ""}
          <p class="small muted">${esc(c.summary)}</p>
          <div class="stack" style="margin-top:4px">${c.innovations.map(i => `<div class="small"><b>${esc(i.name)}</b> ${chip(i.stage, i.stage === "early adoption" ? "up" : i.stage === "mass market" ? "accent" : "")}</div>`).join("")}</div>
        </article>`).join("")}</div>`;
    view.querySelectorAll("[data-ind]").forEach(c => {
      const go = () => { location.hash = `#/industry/${c.dataset.ind}`; };
      c.onclick = go; c.onkeydown = e => { if (e.key === "Enter") go(); };
    });
  }

  async function renderIndustry(id) {
    const [ind, verdicts, market, cards] = await Promise.all([load(`innovations/${id}.json`, null), load("verdicts.json", {}), load("market.json", {}), load("innovations.json", [])]);
    if (!ind) { view.innerHTML = `<div class="empty">Industry not found.</div>`; return; }
    const card = cards.find(c => c.id === id) || {};
    const latest = card.new ? card.latest_change : null;
    const newTk = new Set((latest?.tickers || []).map(x => String(x).toUpperCase()));
    const stockTile = c => {
      const t = (c.ticker || "").toUpperCase();
      if (!t) return `<div class="co" style="cursor:default"><div class="row1"><b class="small">${esc(c.name)}</b>${chip("Private")}</div><div class="role">${esc(c.why)}</div></div>`;
      const v = verdicts[t], m = market[t];
      return `<button class="co" data-tk="${esc(t)}">
        <div class="row1"><span class="mono">${newTk.has(t) ? NEW : ""}<span class="dot ${m ? m.trend : ""}"></span> <b>${esc(t)}</b></span>${m ? pct(m.chg_3m) : `<span class="small muted">${c.us_tradable === false ? "foreign" : ""}</span>`}</div>
        <div class="name">${esc(c.name)}</div><div class="role">${esc(c.why)}</div>
        <div class="flags">${v?.new && c.role !== "at risk" ? NEW : ""}${c.role === "at risk" ? chip("Disruption risk", "down") : vchip(v)}${v && v.zone && c.role !== "at risk" ? `<span class="small muted">${zoneText(v)}</span>` : ""}</div>
      </button>`;
    };
    const ev = (label, text) => text ? `<div><div class="k">${label}</div><div class="small">${esc(text)}</div></div>` : "";
    view.innerHTML = `
      <a href="#/innovation" class="back">← All industries</a>
      <div class="card hero"><div class="chips" style="margin-bottom:8px">${chip(`Updated ${ind.updated}`)}</div>
        <h2>${esc(ind.industry)}</h2><p style="margin-top:8px">${esc(ind.summary)}</p>
        ${latest ? `<p class="small theme-change">${NEW}<b>${esc(latest.date)}:</b> ${esc(latest.what)}</p>` : ""}</div>
      ${ind.innovations.map(inn => `
        <section class="card innovation ${latest?.innovation === inn.id ? "is-new" : ""}" style="margin-top:20px">
          <div class="section-head" style="margin:0 0 8px"><h3 style="font-size:19px;margin:0">${latest?.innovation === inn.id ? NEW : ""}${esc(inn.name)}</h3>${stageBar(inn.stage)}</div>
          <p>${esc(inn.what)}</p>
          <p class="small muted"><b>Why this stage:</b> ${esc(inn.stage_why)}</p>
          <div class="evidence">${ev("Cost", inn.evidence?.cost)}${ev("Approvals", inn.evidence?.approvals)}${ev("Money committed", inn.evidence?.money)}${ev("Real revenue", inn.evidence?.revenue)}</div>
          ${(inn.spreads_to || []).length ? `<h4 style="margin-top:14px">Where it spreads</h4><div class="chips">${inn.spreads_to.map(x => `<span class="chip accent" title="${esc(x.use)}">${esc(x.industry)}: ${esc(x.use)}</span>`).join("")}</div>` : ""}
          <div class="grid g2" style="margin-top:14px">
            <div><h4>Bottleneck</h4><p class="small">${esc(inn.bottleneck)}</p></div>
            <div><h4>Next milestone</h4><p class="small">${esc(inn.next_milestone?.event || "")} <span class="muted">${esc(inn.next_milestone?.timing || "")}</span></p>
              <h4 style="margin-top:10px">Thesis broken if</h4><p class="small">${esc(inn.thesis_broken_if || "")}</p></div>
          </div>
          ${ROLES.map(([role, label]) => {
            const list = (inn.stocks || []).filter(c => c.role === role);
            return list.length ? `<h4 style="margin-top:14px">${label}</h4><div class="cos">${list.map(c => stockTile({ ...c, role })).join("")}</div>` : "";
          }).join("")}
          ${sources(inn.sources)}
        </section>`).join("")}`;
  }

  function renderMethod() {
    view.innerHTML = `
      <div class="card hero stack">
        <h2>How verdicts work</h2>
        <p>Every stock gets the same rules, so you can always see why it got its verdict. This is a rules based screen, not a prediction and not advice.</p>
        <div><h3>1. Is it a business worth owning?</h3>
          <p>Five checks: revenue growing more than 5%, healthy margins (operating margin above 10% or gross margin above 50%), free cash flow positive, debt manageable (under 3 times yearly cash earnings), and earnings growing. Profitable companies need 3 of 5. Early stage companies with no forward earnings need revenue growth above 25% and gross margins above 40% instead.</p></div>
        <div><h3>2. What is a fair price?</h3>
          <p>Profitable companies: next year's expected earnings per share times a fair P/E. The fair P/E is about 1.5 times the growth rate, using the lower of revenue and earnings growth so one hot year does not set the price, kept between 12 and 35. Early stage companies: a fair price to sales multiple from the growth rate, kept between 2 and 15, turned back into a share price. Chokepoint suppliers and pure plays, the core of the follow the money thesis, get a 20% premium. Fair value is shown as a range, not one number.</p></div>
        <div><h3>3. When to buy?</h3>
          <p>The buy zone is where fair value meets chart support: no higher than about 3% above the 50 day average and no lower than about 3% below the 200 day average. For put sellers, the bottom of the buy zone is a natural strike: selling a put there pays you to wait for a price you already want.</p></div>
        <div><h3>4. The verdict</h3>
          <p>${vchip({ verdict: "Buy zone now" })} Quality business, fair price, near support, and the chart is ready: not in a downtrend, buyers outweigh sellers on volume, not sliding (down less than 8% in a month), and the long term trend is rising.</p>
          <p>${vchip({ verdict: "Buy zone, wait for the chart" })} The price is right but the chart is not ready yet. Put it on watch; it becomes Buy zone now when the chart checks pass.</p>
          <p>${vchip({ verdict: "Accumulate on pullback" })} Good business, but the price is stretched above its 50 day average or the buy zone. Wait for the zone.</p>
          <p>${vchip({ verdict: "Wait" })} Price is more than 25% above fair value, or the chart is in a downtrend. Let it build a base.</p>
          <p>${vchip({ verdict: "Avoid" })} Fails the quality checks.</p>
          <p>Thesis broken if: the price closes about 10% below its 200 day average, or revenue growth turns negative.</p></div>
        <div><h3>Reading the cycle: Ray Dalio's framework</h3>
          <p><b>Four seasons.</b> Markets behave differently depending on whether growth and inflation are rising or falling. Rising growth favors stocks. Rising inflation favors commodities, energy and real assets and hurts long duration growth stocks and bonds. Falling growth favors high quality bonds and defensive names. The brief names the current season every day.</p>
          <p><b>Short term debt cycle (about 5 to 8 years).</b> Credit expands, spending and prices rise, the central bank tightens, and the expansion ends in a slowdown. Then rates fall and it starts again. Late in the cycle, breakouts fail more often and drawdowns are deeper.</p>
          <p><b>Long term debt cycle (about 75 to 100 years).</b> Each short cycle ends with more debt than the last. When debt is very high and rates cannot fall much further, policy makers run out of room and print money, which matters for currencies, gold and real assets.</p>
          <p><b>The big cycle.</b> Five forces drive the long arc of countries: debt and money, internal order (politics and inequality), external order (great power rivalry and war), acts of nature, and technology. When several push at once, expect bigger swings.</p>
          <p><b>History rhymes.</b> Each brief compares today with past episodes (the 1970s oil shocks, the 1990 Gulf War, 2022) and says what is different this time.</p></div>
        <div><h3>Principles we trade by</h3>
          <ul>
            <li><b>Be a hyperrealist.</b> Deal with the market as it is, not as you want it to be. The data comes first.</li>
            <li><b>Weigh second and third order consequences.</b> Every signal asks who pays, who gets paid, and what happens next.</li>
            <li><b>Balance risk to keep the big upside while cutting the downside.</b> Stops, position caps and cash on hand.</li>
            <li><b>Believability weight your sources.</b> Insider cluster buys and company filings count more than headlines or stock promotions.</li>
            <li><b>Pain plus reflection equals progress.</b> When a trade fails, find the root cause and change the rule, not just the trade.</li>
            <li><b>Knowing how to react matters more than predicting.</b> The dashboard does not forecast; it tells you what to do if a setup triggers or a risk shows up.</li>
          </ul></div>
        <div><h3>Limits</h3>
          <p>Free fundamental data has gaps and can be stale, so some stocks show "Not enough data" instead of a guess. Analyst earnings estimates can be wrong. Foreign listings use local currency. Always read the latest filings before you buy.</p></div>
      </div>`;
  }

  /* ---------- Scorecard ---------- */
  const STATUS = { win: ["Hit target", "up"], loss: ["Stopped out", "down"], never_triggered: ["Never triggered", ""], waiting: ["Waiting to trigger", ""],
    open: ["Open", "accent"], assigned: ["Assigned", "down"], done: ["Done", ""], skipped: ["Skipped", ""], no_data: ["No data", ""] };
  const st = (c) => { const [t, tone] = STATUS[c.status] || [c.status, ""]; return chip(c.type === "put" && c.status === "win" ? "Kept premium" : t, tone); };
  const rate = x => x ? `${x.right} of ${x.of}` : `<span class="muted">not yet</span>`;
  const sgn = v => v == null ? `<span class="muted">not yet</span>` : pct(v);
  async function renderScorecard() {
    const sc = await load("scorecard.json", { calls: [], summary: null });
    const s = sc.summary || {};
    const by = t => (sc.calls || []).filter(c => c.type === t).sort((a, b) => String(b.date).localeCompare(String(a.date)));
    view.innerHTML = `
      <div class="section-head"><div><h2>Scorecard</h2>
        <p class="muted">Did the dashboard's calls work? Every swing setup, put, long term buy and brief signal is logged the first day it appears and graded against real prices. Bad calls stay on the record. Early results are a small sample: give it a few months before trusting any number.</p></div>
        <span class="small muted">Calls since ${esc(sc.since || "n/a")}. Last graded ${esc(sc.graded || "on the next full price refresh")}.</span></div>
      <div class="card" style="margin-bottom:16px"><h4>By setup type (trade cards)</h4>
        ${(sc.by_setup || []).length ? `<div class="table-wrap"><table><thead><tr><th>Setup</th><th>Gate allowed it?</th><th>Cards</th><th>Finished</th><th>Hit target</th><th>Average R</th><th>Open</th><th>Never triggered</th></tr></thead><tbody>
          ${sc.by_setup.map(r => `<tr><td>${esc(r.setup)}</td><td>${r.allowed ? "Yes" : "No (blocked)"}</td><td>${r.calls}</td><td>${r.finished}</td><td>${r.finished ? `${r.wins} of ${r.finished}` : "n/a"}</td><td>${r.avg_r ?? "n/a"}</td><td>${r.open}</td><td>${r.never_triggered}</td></tr>`).join("")}
          </tbody></table></div><p class="small muted">Blocked cards are graded too, so you can see whether the gate kept you out of losers.</p>`
          : `<p class="small muted">Trade cards started on Dec 2, 2026. Results show here as they finish.</p>`}</div>
      <div class="grid g2">
        <div class="card"><h4>Swing setups</h4>
          <p class="big">${s.swing?.finished ? `${s.swing.wins} of ${s.swing.finished} hit the target` : "No finished trades yet"}</p>
          <p class="small muted">${s.swing?.calls || 0} setups logged · ${s.swing?.open || 0} open · ${s.swing?.never_triggered || 0} never triggered · average result ${s.swing?.avg_r ?? "n/a"}R (R is measured from the fill, the close that confirmed the breakout, so a win is often well under +2R; a stop is about -1R; above 0 makes money)</p></div>
        <div class="card"><h4>Cash secured puts</h4>
          <p class="big">${s.put?.finished ? `${s.put.kept_premium} of ${s.put.finished} kept the premium` : "No expired puts yet"}</p>
          <p class="small muted">${s.put?.calls || 0} puts logged · ${s.put?.open || 0} open · average result ${s.put?.avg_pct ?? "n/a"}% of the strike</p></div>
        <div class="card"><h4>Long term "buy now"</h4>
          <p class="small">Beat the S&amp;P 500 after 1 week: <b>${rate(s.long?.beat_spy_5d)}</b> (average ${sgn(s.long?.avg_vs_spy_5d)})</p>
          <p class="small">After 4 weeks: <b>${rate(s.long?.beat_spy_20d)}</b> (average ${sgn(s.long?.avg_vs_spy_20d)})</p>
          <p class="small">After 12 weeks: <b>${rate(s.long?.beat_spy_60d)}</b> (average ${sgn(s.long?.avg_vs_spy_60d)})</p>
          <p class="small muted">${s.long?.calls || 0} buy calls logged. Calls before Oct 12 used the old rule, without the chart check.</p></div>
        <div class="card"><h4>Brief signals</h4>
          <p class="small">Right after 1 week: <b>${rate(s.signal?.right_5d)}</b> (average edge ${sgn(s.signal?.avg_vs_spy_5d)})</p>
          <p class="small">Right after 4 weeks: <b>${rate(s.signal?.right_20d)}</b> (average edge ${sgn(s.signal?.avg_vs_spy_20d)})</p>
          <p class="small muted">${s.signal?.calls || 0} calls. "Right" means a bullish name beat the S&amp;P 500, or a bearish name lagged it.</p></div>
      </div>

      <div class="section-head"><h2>Swing setups</h2></div>
      ${table([
        { key: "date", label: "Called" }, { key: "ticker", label: "Ticker", render: r => tk(r.ticker) },
        { key: "status", label: "Result", render: st }, { key: "entry", label: "Entry", num: true }, { key: "stop", label: "Stop", num: true },
        { key: "target_2r", label: "Target", num: true }, { key: "result_r", label: "R", num: true }, { key: "closed", label: "Closed" },
      ], by("swing"), { empty: "No swing setups logged yet." })}

      <div class="section-head"><h2>Puts</h2></div>
      ${table([
        { key: "date", label: "Called" }, { key: "ticker", label: "Ticker", render: r => tk(r.ticker) }, { key: "source", label: "From" },
        { key: "status", label: "Result", render: st }, { key: "strike", label: "Strike", num: true }, { key: "expiration", label: "Expiry" },
        { key: "premium", label: "Premium", num: true }, { key: "result_pct", label: "Result %", num: true }, { key: "cushion_pct", label: "Cushion now %", num: true },
      ], by("put"), { empty: "No puts logged yet." })}

      <div class="section-head"><h2>Long term buys</h2></div>
      ${table([
        { key: "date", label: "Called" }, { key: "ticker", label: "Ticker", render: r => tk(r.ticker) }, { key: "price", label: "Price then", num: true },
        { key: "vs_spy_5d", label: "vs S&P 1 wk", num: true, render: r => sgn(r.vs_spy_5d) },
        { key: "vs_spy_20d", label: "vs S&P 4 wk", num: true, render: r => sgn(r.vs_spy_20d) },
        { key: "vs_spy_60d", label: "vs S&P 12 wk", num: true, render: r => sgn(r.vs_spy_60d) },
      ], by("long"), { empty: "No long term buys logged yet." })}

      <div class="section-head"><h2>Brief signals</h2></div>
      ${table([
        { key: "date", label: "Called" }, { key: "ticker", label: "Ticker", render: r => tk(r.ticker) },
        { key: "side", label: "Call", render: r => impact(r.side === "bearish" ? "hurt" : "helped") },
        { key: "title", label: "Signal", wrap: true, render: r => `<span class="small muted">${esc(r.title || "")}</span>` },
        { key: "vs_spy_5d", label: "Edge 1 wk", num: true, render: r => sgn(r.vs_spy_5d) },
        { key: "vs_spy_20d", label: "Edge 4 wk", num: true, render: r => sgn(r.vs_spy_20d) },
      ], by("signal"), { empty: "No signals logged yet." })}`;
  }

  /* ---------- Long term ---------- */
  async function renderLongterm() {
    const lt = await load("longterm.json", { buy: [], wait: [], watch: [] });
    const a = getAcct();
    const zone = r => r.zone ? `$${r.zone.low} to $${r.zone.high}` : "";
    const themes = r => `<span class="small muted">${esc((r.themes || []).join(", "))}</span>`;
    const pctAcct = strike => strike ? Math.round(1000 * strike * 100 / a.size) / 10 : null;
    view.innerHTML = `
      <div class="section-head"><div><h2>Long term</h2>
        <p class="muted">Quality businesses to own for years, sorted by Lineup rank. Three lanes: buy now when both the price and the chart are ready; get paid to wait when the price is right but the chart is not; and a watch list of good businesses that cost too much today. US listings only.</p></div>
        <span class="small muted">Prices as of ${esc(lt.as_of || "n/a")}. <a href="#/method">How verdicts work</a></span></div>

      <div class="section-head"><div><h2>${impact("helped")} Buy now: price and chart both ready</h2>
        <p class="muted">Quality, a fair price near support, and the chart checks pass: not in a downtrend, buyers outweigh sellers, not sliding, long term trend rising. Buy in two or three tranches, not all at once.</p></div></div>
      ${table([
        { key: "ticker", label: "Ticker", render: r => tk(r.ticker) },
        { key: "name", label: "Company", render: r => `<span class="small">${esc(r.name)}</span>` },
        { key: "rank", label: "Lineup rank", num: true },
        { key: "price", label: "Price", num: true },
        { key: "quality", label: "Fundamentals", wrap: true, render: r => qualityCell(r.quality) },
        { key: "zone", label: "Buy zone", render: r => `<span class="small">${zone(r)}</span>` },
        { key: "fair", label: "Fair value", num: true },
        { key: "chg_1m", label: "1 mo", num: true, render: r => pct(r.chg_1m) },
        { key: "themes", label: "Themes", wrap: true, render: themes },
      ], lt.buy, { empty: "Nothing passes every check today. That is a fine answer.", filter: "lt-buy" })}

      <div class="section-head"><div><h2>${impact("mixed")} Right price, chart not ready: get paid to wait</h2>
        <p class="muted">The business and the price are right, but the chart is not ready yet. Instead of waiting with nothing, you can sell a cash secured put at the bottom of the buy zone. If the stock holds, you keep the premium. If it drops, you buy it at an even better price. Only do this on names you truly want to own. The first ${lt.wait.filter(r => r.quote).length || 10} get a live quote on each full price refresh.</p></div></div>
      ${table([
        { key: "ticker", label: "Ticker", render: r => tk(r.ticker) },
        { key: "name", label: "Company", render: r => `<span class="small">${esc(r.name)}</span>` },
        { key: "rank", label: "Lineup rank", num: true },
        { key: "price", label: "Price", num: true },
        { key: "quality", label: "Fundamentals", wrap: true, render: r => qualityCell(r.quality) },
        { key: "failed", label: "Chart not ready because", wrap: true, render: r => `<span class="small">${esc((r.failed || []).map(f => f.startsWith("Buyers") ? "Sellers in control (volume)" : f.startsWith("Long term") ? "Below its 50 day, 200 day not rising" : f.startsWith("Not sliding") ? "Down 8%+ in a month" : f.startsWith("Not in") ? "Downtrend" : f).join("; "))}</span>` },
        { key: "put_strike", label: "Put strike to sell", num: true, render: r => r.put_strike ? `<b>$${r.put_strike}</b>` : "" },
        { key: "quote", label: "Live quote", wrap: true, render: r => r.quote ? `<span class="small">${esc(r.quote.expiration || "")} $${esc(r.quote.strike ?? "")} put, about $${esc(r.quote.premium ?? "?")} (${esc(r.quote.annualized_pct ?? "?")}% a year)<div class="${String(r.quote.status).startsWith("Passes") ? "up" : "muted"}">${esc(r.quote.status || "")}</div></span>` : `<span class="small muted">Next refresh</span>` },
        { key: "cash", label: "Cash per contract", num: true, render: r => r.put_strike ? `${money(r.put_strike * 100)} <span class="small ${pctAcct(r.put_strike) > 10 ? "down" : "muted"}">${pctAcct(r.put_strike)}%</span>` : "" },
      ], lt.wait, { empty: "No names in this lane today.", filter: "lt-wait" })}

      <div class="section-head"><div><h2>Watch list: good business, price too high</h2>
        <p class="muted">Worth owning, but stretched above the buy zone. Set a price alert at the top of the buy zone and let it come to you.</p></div></div>
      ${table([
        { key: "ticker", label: "Ticker", render: r => tk(r.ticker) },
        { key: "name", label: "Company", render: r => `<span class="small">${esc(r.name)}</span>` },
        { key: "rank", label: "Lineup rank", num: true },
        { key: "price", label: "Price", num: true },
        { key: "quality", label: "Fundamentals", wrap: true, render: r => qualityCell(r.quality) },
        { key: "zone", label: "Alert at buy zone", render: r => `<span class="small">${zone(r)}</span>` },
        { key: "themes", label: "Themes", wrap: true, render: themes },
      ], lt.watch, { empty: "Nothing on the watch list.", filter: "lt-watch" })}`;
  }

  /* ---------- Great minds ---------- */
  const daysOld = d => d ? Math.round((Date.now() - new Date(d + "T00:00:00")) / 864e5) : null;
  async function renderLegends() {
    const [legends, sig, lineup, verdicts, model] = await Promise.all([load("legends.json", []), load("legend_signals.json", {}),
      load("lineup.json", []), load("verdicts.json", {}), load("model.json", null)]);
    const onDash = new Map(lineup.map((r, i) => [r.ticker, i + 1]));
    const overlap = Object.entries(sig).map(([t, v]) => ({ ticker: t, ...v, rank: onDash.get(t) ?? null,
      verdict: verdicts[t]?.verdict || "", score: lineup.find(r => r.ticker === t)?.score ?? null,
      net: v.buyers.length - v.sellers.length })).filter(r => r.rank || r.verdict)
      .sort((a, b) => b.buyers.length - a.buyers.length || (a.rank ?? 999) - (b.rank ?? 999));
    const q = legends[0];
    const row = (r, dir) => `<li>${impact(dir)} ${r.ticker ? tk(r.ticker) : ""} <span class="small">${esc(r.name)}</span> <span class="small muted">${esc(r.action === "new" ? "new position" : r.action === "exit" ? "sold it all" : r.action === "put" ? "bet against it with puts" : r.action === "call" ? "bullish bet with calls" : r.action)}${r.note ? ", " + esc(r.note) : ""}</span></li>`;
    view.innerHTML = `
      <div class="filters" style="margin-bottom:12px"><a href="#/smart">Insiders and Congress</a><a class="on" href="#/legends">Great minds (Buffett, Dalio and more)</a></div>
      <div class="section-head"><div><h2>Great minds</h2>
        <p class="muted">What famous investors bought and sold, from the holdings they must file with the SEC every quarter (Form 13F). Use it as confirmation, not as a shopping list: the filings are up to 4 months old by the time we see them, they show only US stocks, and they leave out short bets, bonds and futures.</p></div>
        ${q ? `<span class="small muted">Latest quarter: ${esc(q.quarter)}, filed by ${esc(q.filed)} (${daysOld(q.quarter)} days old). Next filings due about Nov 16.</span>` : ""}</div>

      <div class="section-head"><div><h2>Where they agree with your dashboard</h2>
        <p class="muted">Names on your Lineup or with a verdict that a great investor just bought or sold. Two or more buying is the strongest confirmation. It also adds up to 2 points to the Lineup score.</p></div></div>
      ${table([
        { key: "ticker", label: "Ticker", render: r => tk(r.ticker) },
        { key: "net", label: "Signal", render: r => impact(r.net > 0 ? "helped" : r.net < 0 ? "hurt" : "mixed") },
        { key: "buyers", label: "Buying", wrap: true, render: r => `<span class="small">${esc(r.buyers.join(", "))}</span>` },
        { key: "sellers", label: "Selling", wrap: true, render: r => `<span class="small muted">${esc(r.sellers.join(", "))}</span>` },
        { key: "rank", label: "Lineup rank", num: true },
        { key: "score", label: "Score", num: true },
        { key: "verdict", label: "Verdict", render: r => r.verdict ? chip(r.verdict, VERDICT_TONE[r.verdict] || "") : "" },
      ], overlap, { empty: "No overlap with your dashboard this quarter." })}

      ${model ? modelCard(model) : ""}

      <div class="section-head"><h2>The investors</h2></div>
      <div class="grid g2">${legends.map(lg => `
        <article class="card legend">
          <div class="chips">${chip(lg.fund)}${chip(`Quarter ${lg.quarter}`)}${lg.auto ? chip("From the SEC filing", "up") : chip("Checked by hand")}</div>
          <h3>${esc(lg.name)}</h3>
          ${q && lg.quarter < legends.reduce((m, x) => x.quarter > m ? x.quarter : m, "") ? `<div class="note small">Old filing: this is from ${esc(lg.quarter)}. It does not count toward the signals above.</div>` : ""}
          <p class="small">${esc(lg.style)}</p>
          <p class="small muted">${esc(lg.why_follow)}</p>
          ${lg.view && lg.view !== "not found" ? `<p class="small"><b>What they are saying:</b> ${esc(lg.view)}</p>` : ""}
          <div class="grid g2">
            <div><h4>Bought</h4><ul class="plain">${(lg.bought || []).map(r => row(r, "helped")).join("") || "<li class='small muted'>Nothing big</li>"}</ul></div>
            <div><h4>Sold</h4><ul class="plain">${(lg.sold || []).map(r => row(r, "hurt")).join("") || "<li class='small muted'>Nothing big</li>"}</ul></div>
          </div>
          <h4>Top holdings</h4>
          <div class="small">${(lg.top || []).slice(0, 10).map(r => `<span class="hold">${r.ticker ? tk(r.ticker) : esc(r.name)} <span class="muted">${r.pct != null ? r.pct + "%" : ""}</span></span>`).join(" ")}</div>
          ${sources(lg.sources)}
        </article>`).join("")}</div>`;
  }

  const modelCard = m => `
    <div class="section-head"><div><h2>If you invested like Dalio today</h2>
      <p class="muted">${esc(m.what)}</p></div></div>
    <div class="card">
      <div class="chips" style="margin-bottom:8px">${chip(`Season: ${m.season}`, "warn")}${chip("Model, not his actual holdings", "down")}</div>
      ${table([
        { key: "sleeve", label: "Sleeve", render: r => `<b>${esc(r.sleeve)}</b>` },
        { key: "base_pct", label: "Classic", num: true, render: r => `${r.base_pct}%` },
        { key: "tilt_pct", label: "Tilted for now", num: true, render: r => `<b>${r.tilt_pct}%</b> <span class="${r.tilt_pct > r.base_pct ? "up" : r.tilt_pct < r.base_pct ? "down" : "muted"}">${r.tilt_pct > r.base_pct ? "▲" : r.tilt_pct < r.base_pct ? "▼" : ""}</span>` },
        { key: "bar", label: "", render: r => `<div class="bar" style="width:120px"><span style="width:${Math.min(100, r.tilt_pct * 2)}%"></span></div>` },
        { key: "etf", label: "Simple fund", render: r => r.etf ? tk(r.etf) : "" },
        { key: "why", label: "Why", wrap: true, render: r => `<span class="small">${esc(r.why)}</span>` },
        { key: "dashboard_fit", label: "Dashboard names that fit", wrap: true, render: r => `<span class="small muted">${esc(r.dashboard_fit || "")}</span>` },
      ], m.sleeves || [])}
      <p class="small" style="margin-top:10px"><b>Why the tilt:</b> ${esc(m.tilt_why)}</p>
      ${(m.buy_zone_names || []).length ? `<p class="small"><b>Lineup names in the buy zone today, for the stock sleeve:</b> ${tkList(m.buy_zone_names)}</p>` : ""}
      ${m.history ? `<p class="small"><b>Honest history:</b> ${esc(m.history)}</p>` : ""}
      <p class="small muted">${esc(m.caveat)}</p>
      ${sources(m.sources)}
    </div>`;

  /* ---------- Macro view (news cycle, history, recession odds, scenarios) ---------- */
  const host = u => { try { return new URL(u).hostname.replace(/^www\./, ""); } catch { return "source"; } };
  const srcs = arr => (arr || []).length ? `<span class="muted small">Sources: ${arr.map(u => `<a href="${esc(u)}" target="_blank" rel="noopener">${esc(host(u))}</a>`).join(" · ")}</span>` : "";
  const ODDS_TONE = { "most likely": "warn", possible: "", "tail risk": "down", likely: "down", unlikely: "up" };
  const watchRows = (rows, dir) => (rows || []).length ? `<div class="macro-list"><h4>${impact(dir === "up" ? "helped" : "hurt")} ${dir === "up" ? "Likely helped" : "Likely hurt"}</h4>${rows.map(w => `
      <div class="macro-item">${tk(w.ticker)} <span class="muted">1 mo ${pct(w.chg_1m)} · 3 mo ${pct(w.chg_3m)}${w.verdict ? ` · ${esc(w.verdict)}` : ""}</span>
        <div>${esc(w.why)}${w.scenarios?.length ? ` <span class="muted">(${esc(w.scenarios.join(", "))})</span>` : ""}</div></div>`).join("")}</div>` : "";
  const groups = gs => (gs || []).map(g => `${esc(g.group)}${g.move ? ` (${esc(g.move)})` : ""}${g.tickers?.length ? ` ${tkList(g.tickers)}` : ""}`).join("; ");
  const macroSection = m => {
    if (!m || !(m.drivers || []).length) return "";
    const r = m.recession, syn = m.synthesis;
    return `
      <div class="section-head" id="macro"><div><h2>Macro view</h2>
        <p class="muted">The news cycle read through history: what is moving markets, what happened the last times, the odds of a recession and what likely does well next. Updated ${esc(m.updated)}. A watch list, not buy signals: the market gate and chart rules still decide trades.</p></div></div>
      <div class="card hero"><p>${esc(m.summary)}</p>
        ${m.frame ? `<details class="small"><summary><b>The frame: Dalio's big cycle</b></summary><p>${esc(m.frame.dalio)}</p>${m.frame.fourth_turning ? `<p class="muted">${esc(m.frame.fourth_turning)}</p>` : ""}${srcs(m.frame.sources)}</details>` : ""}</div>
      ${r ? `<div class="card"><div class="chips">${chip(`Recession in 12 months: ${r.call}`, ODDS_TONE[r.call] || "warn")}</div>
        <p class="small">${esc(r.why)}</p>
        ${(r.evidence || []).length ? `<div class="macro-list">${r.evidence.map(e => `
          <div class="macro-item"><b>${esc(e.signal)}</b> ${chip(e.reads || "", /up/.test(e.reads || "") ? "down" : /down/.test(e.reads || "") ? "up" : "warn")}
            <div>${esc(e.now)}</div><div class="muted">${esc(e.history)}${e.source ? ` <a href="${esc(e.source)}" target="_blank" rel="noopener">${esc(host(e.source))}</a>` : ""}</div></div>`).join("")}</div>` : ""}
        ${r.base_rates ? `<p class="small"><b>Base rates:</b> ${esc(r.base_rates)}</p>` : ""}</div>` : ""}
      ${syn ? `<div class="card"><h3>Putting it together</h3><p class="small">${esc(syn.big_picture)}</p>
        ${(syn.scenarios || []).map(sc => `<div class="wn-row"><div class="wn-label small">${chip(sc.odds, ODDS_TONE[sc.odds] || "")}</div><div class="small"><b>${esc(sc.name)}.</b> ${esc(sc.what_happens)}
          ${sc.history_like ? ` <span class="muted">Like: ${esc(sc.history_like)}.</span>` : ""}
          ${sc.does_well?.length ? `<div>${impact("helped")} ${groups(sc.does_well)}</div>` : ""}${sc.does_badly?.length ? `<div>${impact("hurt")} ${groups(sc.does_badly)}</div>` : ""}
          ${sc.signposts ? `<div class="muted">Signposts: ${esc(sc.signposts)}</div>` : ""}</div></div>`).join("")}
        ${syn.what_is_new_in_2027 ? `<p class="small"><b>What history cannot tell us in 2027:</b> ${esc(syn.what_is_new_in_2027)}</p>` : ""}
        ${watchRows(syn.watch_list, "up")}</div>` : ""}
      ${m.drivers.map(d => `<details class="card macro-driver"><summary><b>${esc(d.title)}</b> ${chip(d.force || "")} <span class="muted small">${esc(d.stage || "")}</span></summary>
        <p class="small"><b>Now:</b> ${esc(d.now)} ${srcs(d.now_sources)}</p>
        ${(d.history || []).map(h => `<div class="wn-row"><div class="wn-label small">${esc(h.episode)}<br><span class="muted">${esc(h.dates)}</span></div><div class="small">${esc(h.what_happened)} ${esc(h.market)}
          ${h.winners?.length ? `<div>${impact("helped")} ${groups(h.winners)}</div>` : ""}${h.losers?.length ? `<div>${impact("hurt")} ${groups(h.losers)}</div>` : ""}
          <div><b>Lesson:</b> ${esc(h.lesson)} ${srcs(h.sources)}</div></div></div>`).join("")}
        ${d.different_now ? `<p class="small"><b>What is different now:</b> ${esc(d.different_now)}</p>` : ""}
        ${watchRows(d.watch_up, "up")}${watchRows(d.watch_down, "down")}
        ${d.wrong_if ? `<p class="small"><b>This view is wrong if:</b> ${esc(d.wrong_if)}</p>` : ""}</details>`).join("")}`;
  };

  async function renderMacro() {
    const m = await load("macro.json", {});
    view.innerHTML = macroSection(m) || `<div class="empty">The macro view is being researched. Check back after the next refresh.</div>`;
  }

  /* ---------- World ---------- */
  const DIR_TONE = { hurt: "down", helped: "up", mixed: "warn" };
  async function renderWorld() {
    const cards = await load("countries.json", []);
    view.innerHTML = `
      <div class="section-head"><div><h2>World</h2>
        <p class="muted">What is happening outside the US, and which stocks feel it. Each country lists the US tradable names with the most money there, and whether today's news hurts or helps them. The country ETF shows how that market is trading.</p></div></div>
      ${cards.length ? "" : `<div class="empty">The country map is being researched. Check back after the next refresh.</div>`}
      <div class="grid g3">${cards.map(c => `
        <article class="card theme-card ${c.new ? "is-new" : ""}" data-country="${esc(c.id)}" tabindex="0">
          <div class="chips">${c.new ? NEW : ""}${c.proxy ? chip(`${c.proxy} ${c.proxy_3m == null ? "" : (c.proxy_3m > 0 ? "+" : "") + c.proxy_3m + "% 3 mo"}`, c.proxy_trend === "uptrend" ? "up" : c.proxy_trend === "downtrend" ? "down" : "") : ""}${chip(`${c.tickers.length} stocks`)}</div>
          <h3>${esc(c.country)}</h3>
          ${c.latest_change ? `<p class="small theme-change"><b>${c.new ? "Just happened" : "Latest"} (${esc(c.latest_change.date)}):</b> ${esc(c.latest_change.what)}</p>` : ""}
          ${c.for_you ? `<p class="small for-you"><b>For you:</b> ${esc(c.for_you)}</p>` : `<p class="small muted">${esc(c.summary)}</p>`}
          <div class="stats">${c.helped.length ? `<span>${impact("helped")} <b>${esc(c.helped.join(", "))}</b></span>` : ""}${c.hurt.length ? `<span>${impact("hurt")} <b>${esc(c.hurt.join(", "))}</b></span>` : ""}</div>
        </article>`).join("")}</div>`;
    view.querySelectorAll("[data-country]").forEach(c => {
      const go = () => { location.hash = `#/country/${c.dataset.country}`; };
      c.onclick = go; c.onkeydown = e => { if (e.key === "Enter") go(); };
    });
  }

  async function renderCountry(id) {
    const [c, market, verdicts, cards] = await Promise.all([load(`countries/${id}.json`, null), load("market.json", {}), load("verdicts.json", {}), load("countries.json", [])]);
    if (!c) { view.innerHTML = `<div class="empty">Country not found.</div>`; return; }
    const card = cards.find(x => x.id === id) || {};
    const latest = card.new ? card.latest_change : null;
    const newTk = new Set((latest?.tickers || []).map(x => String(x).toUpperCase()));
    const log = [...(c.changes || [])].sort((a, b) => String(b.date).localeCompare(String(a.date)));
    const rows = (c.exposed || []).map(e => ({ ...e, ticker: (e.ticker || "").toUpperCase(), new: newTk.has((e.ticker || "").toUpperCase()),
      chg_1m: market[(e.ticker || "").toUpperCase()]?.chg_1m ?? null, chg_3m: market[(e.ticker || "").toUpperCase()]?.chg_3m ?? null,
      trend: market[(e.ticker || "").toUpperCase()]?.trend || "", verdict: verdicts[(e.ticker || "").toUpperCase()]?.verdict || "" }));
    view.innerHTML = `
      <a href="#/world" class="back">← All countries</a>
      <div class="card hero">
        <div class="chips" style="margin-bottom:8px">${chip(`Updated ${c.updated}`)}${c.proxy ? chip(`Country ETF ${c.proxy}`) : ""}</div>
        <h2>${esc(c.country)}</h2><p style="margin-top:8px">${esc(c.summary)}</p>
        ${c.for_you ? `<div class="for-you"><b>Why it matters to you:</b> ${esc(c.for_you)}</div>` : ""}
        ${(c.watch || []).length ? `<div class="levels">${c.watch.map(w => `<div class="level" title="${esc(w.why || "")}"><div class="n">${esc(w.name)}</div><div class="v">${esc(w.value)}</div><div class="c muted">${esc(w.as_of || "")}</div></div>`).join("")}</div>` : ""}
      </div>
      ${log.length ? `<div class="section-head"><h2>What happened</h2></div>
      <div class="card change-log">${log.slice(0, 6).map((x, i) => `<div class="wn-row"><div class="wn-label">${i === 0 && card.new ? NEW : ""}<span class="mono small">${esc(x.date)}</span></div><div class="small">${esc(x.what)}${x.for_you ? `<div class="for-you"><b>For you:</b> ${esc(x.for_you)}</div>` : ""}${(x.tickers || []).length ? `<div style="margin-top:4px">${tkList(x.tickers)}</div>` : ""}</div></div>`).join("")}</div>` : ""}
      <div class="section-head"><div><h2>Stocks that feel it</h2><p class="muted">Sorted by how directly the news hits them. Click a ticker for the full file.</p></div></div>
      ${table([
        { key: "ticker", label: "Ticker", render: r => tk(r.ticker) },
        { key: "name", label: "Company", render: r => `<span class="small">${esc(r.name)}</span>` },
        { key: "direction", label: "News is", render: r => impact(r.direction) },
        { key: "exposure", label: "Exposure", wrap: true, render: r => `<span class="small">${esc(r.exposure)}</span>` },
        { key: "how", label: "How it hits", wrap: true, render: r => `<span class="small muted">${esc(r.how)}</span>` },
        { key: "chg_1m", label: "1 mo", num: true, render: r => pct(r.chg_1m) },
        { key: "chg_3m", label: "3 mo", num: true, render: r => pct(r.chg_3m) },
        { key: "verdict", label: "Verdict", render: r => r.verdict ? chip(r.verdict, VERDICT_TONE[r.verdict] || "") : "" },
      ], rows, { empty: "No stocks mapped yet." })}
      ${sources(c.sources)}`;
  }

  async function legendsFor(t) {
    const v = (await load("legend_signals.json", {}))[t];
    if (!v) return "";
    return `<h4 style="margin-top:16px">Great minds</h4>
      ${v.buyers.length ? `<div class="small">${impact("helped")} Bought last quarter: ${esc(v.buyers.join(", "))}</div>` : ""}
      ${v.sellers.length ? `<div class="small" style="margin-top:4px">${impact("hurt")} Sold last quarter: ${esc(v.sellers.join(", "))}</div>` : ""}
      <div class="small muted" style="margin-top:4px"><a href="#/legends">From 13F filings</a>, up to 4 months old.</div>`;
  }

  /* Every recent piece of news that names this stock, tagged bullish or bearish. */
  async function newsFor(t) {
    const meta = await load("meta.json", { briefs: [] });
    const items = [];
    for (const d of (meta.briefs || []).slice(0, 5)) {
      const b = await load(`briefs/${d}.json`, null);
      for (const s of b?.signals || []) {
        const dir = (s.beneficiaries || []).includes(t) ? "helped" : (s.hurt || []).includes(t) ? "hurt" : null;
        if (dir) items.push({ date: d, dir, title: s.title, why: s.for_you || s.so_what, link: `#/today/${d}` });
      }
      for (const i of b?.inbox?.items || []) {
        if ((i.tickers || []).includes(t) && i.impact) items.push({ date: d, dir: { bullish: "helped", bearish: "hurt" }[i.impact] || "mixed", title: i.what, why: i.action, link: `#/today/${d}` });
      }
    }
    const pages = [...(await load("themes.json", [])).map(x => ["theme", x]), ...(await load("countries.json", [])).map(x => ["country", x])];
    for (const [kind, x] of pages) {
      const c = x.latest_change;
      if (!c) continue;
      const dir = (c.bullish || []).includes(t) ? "helped" : (c.bearish || []).includes(t) ? "hurt" : null;
      if (dir) items.push({ date: c.date, dir, title: c.what, why: c.for_you, link: `#/${kind}/${x.id}` });
    }
    if (!items.length) return "";
    items.sort((a, b) => String(b.date).localeCompare(String(a.date)));
    return `<h4 style="margin-top:16px">Recent news on ${esc(t)}</h4>${items.slice(0, 6).map(n => `
      <div class="news-item">${impact(n.dir)} <span class="mono small muted">${esc(n.date)}</span>
        <div class="small"><a href="${n.link}">${esc(n.title)}</a></div>
        ${n.why ? `<div class="small muted">${esc(n.why)}</div>` : ""}</div>`).join("")}`;
  }

  const worldFor = (t, cards) => {
    const hits = cards.flatMap(c => (c.exposed || []).filter(e => e.ticker === t).map(e => ({ ...e, id: c.id, country: c.country, isNew: c.new })));
    return hits.length ? `<h4 style="margin-top:16px">Country exposure</h4>${hits.map(h => `<div class="small" style="margin-bottom:6px">${h.isNew ? NEW : ""}<a href="#/country/${esc(h.id)}">${esc(h.country)}</a> ${impact(h.direction)} <span class="muted">${esc(h.exposure)}</span></div>`).join("")}` : "";
  };

  /* ---------- Ticker drawer ---------- */
  async function openTicker(t) {
    t = t.toUpperCase().trim();
    if (!unlocked()) {
      const body = $("#drawer-body");
      body.innerHTML = `<h2 class="mono">${esc(t)}</h2>${gateCard(`See the full ${t} file: verdict, buy zone, insiders and Congress`)}`;
      wireGate(body);
      body.querySelector(".gate-form").addEventListener("submit", () => setTimeout(closeDrawer, 50));
      $("#drawer").classList.add("open"); $("#drawer").setAttribute("aria-hidden", "false"); $("#scrim").classList.add("open");
      return;
    }
    const [market, idx, insiders, congress, lineup, setups] = await Promise.all([
      load("market.json", {}), load("tickers.json", {}), load("insiders.json", { by_ticker: [] }),
      load("congress.json", { by_ticker: [], trades: [] }), load("lineup.json", []), load("setups.json", { swing: [], csp: [] }),
    ]);
    const verdicts = await load("verdicts.json", {});
    const m = market[t], places = idx[t] || [], ins = (insiders.by_ticker || []).find(r => r.ticker === t);
    const conTrades = (congress.trades || []).filter(r => r.ticker === t);
    const lu = lineup.find(r => r.ticker === t);
    const sw = (setups.swing || []).find(r => r.ticker === t), csp = (setups.csp || []).find(r => r.ticker === t);
    const name = places[0]?.name || ins?.company || "";

    $("#drawer-body").innerHTML = `
      <h2 class="mono">${esc(t)}</h2><p class="muted">${esc(name)}</p>
      ${lu ? `<div class="reasons" style="margin:8px 0">${chip(`Lineup score ${lu.score}`, "accent")}${lu.reasons.map(x => chip(x.text, x.tone)).join("")}</div>` : ""}
      ${m ? `${spark(m.spark)}
        <div class="kv">
          <div><div class="k">Price</div><div class="v">$${m.price}</div></div>
          <div><div class="k">1 day</div><div class="v">${pct(m.chg_1d)}</div></div>
          <div><div class="k">1 month</div><div class="v">${pct(m.chg_1m)}</div></div>
          <div><div class="k">3 months</div><div class="v">${pct(m.chg_3m)}</div></div>
          <div><div class="k">1 year</div><div class="v">${pct(m.chg_1y)}</div></div>
          <div><div class="k">From 52w high</div><div class="v">${pct(m.from_52w_high)}</div></div>
          <div><div class="k">vs SPY 3mo</div><div class="v">${pct(m.vs_spy_3m)}</div></div>
          <div><div class="k">Trend</div><div class="v">${esc(m.trend)}</div></div>
          <div><div class="k">20d volatility</div><div class="v">${m.hv20 ?? "n/a"}%</div></div>
        </div>` : `<p class="small muted">No price data for this ticker on the last run.</p>`}
      ${verdictCard(verdicts[t])}
      ${await legendsFor(t)}
      ${await newsFor(t)}
      ${worldFor(t, await load("countries.json", []))}
      ${sw ? `<h4>Swing setup</h4><p class="small">Buy stop ${sw.entry}, stop ${sw.stop} (${sw.risk_pct}% risk), targets ${sw.target_2r} / ${sw.target_3r}, ${sizeShares(sw, getAcct())} shares for your account.</p>` : ""}
      ${csp ? `<h4>Put idea</h4><p class="small">Sell the ${csp.expiration} ${csp.strike} put for about $${csp.premium} (${csp.annualized_pct}% annualized, breakeven ${csp.breakeven}).</p>` : ""}
      ${places.length ? `<h4 style="margin-top:16px">Where it sits in the themes</h4>${places.map(p => `
        <div style="margin-bottom:10px"><a href="#/theme/${esc(p.theme)}">${esc(p.theme_name)}</a> <span class="muted small">· ${esc(p.layer)}</span>
        <div class="small">${esc(p.role)}</div><div class="chips" style="margin-top:4px">${p.chokepoint ? chip("Chokepoint", "warn") : ""}${p.exposure ? chip(p.exposure) : ""}</div></div>`).join("")}` : ""}
      ${ins ? `<h4 style="margin-top:16px">Insider buying, last 30 days</h4>
        ${table([{ key: "traded", label: "Date" }, { key: "insider", label: "Who" }, { key: "title", label: "Title" }, { key: "price", label: "Price", num: true }, { key: "value", label: "Value", num: true, render: r => money(r.value) }], ins.trades || [])}` : ""}
      ${conTrades.length ? `<h4 style="margin-top:16px">Congress</h4>
        ${table([{ key: "traded", label: "Traded" }, { key: "person", label: "Member", render: r => `${esc(r.person)} ${r.leader ? chip("Leader", "warn") : ""}` }, { key: "type", label: "Type" }, { key: "amount", label: "Amount" }, { key: "lag_days", label: "Lag", num: true }], conTrades)}` : ""}
      <h4 style="margin-top:16px">Look deeper</h4>
      <div class="links">
        <a href="https://finance.yahoo.com/quote/${encodeURIComponent(t)}" target="_blank" rel="noopener">Yahoo Finance</a>
        <a href="https://finviz.com/quote.ashx?t=${encodeURIComponent(t)}" target="_blank" rel="noopener">Finviz chart</a>
        <a href="http://openinsider.com/${encodeURIComponent(t)}" target="_blank" rel="noopener">All insider trades</a>
        <a href="https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&ticker=${encodeURIComponent(t)}&type=&dateb=&owner=include&count=40" target="_blank" rel="noopener">SEC filings</a>
      </div>`;
    $("#drawer").classList.add("open"); $("#drawer").setAttribute("aria-hidden", "false"); $("#scrim").classList.add("open");
  }
  const closeDrawer = () => { $("#drawer").classList.remove("open"); $("#drawer").setAttribute("aria-hidden", "true"); $("#scrim").classList.remove("open"); };

  /* ---------- Email signup ---------- */
  let gateId = 0;
  const gateCard = (lead) => {
    const id = `g${++gateId}`;
    return `
    <div class="card gate">
      ${lead ? `<p class="gate-kicker">${esc(lead)}</p>` : ""}
      <h3>Open the Money Trail</h3>
      <p class="gate-sub">Free. Enter your email to get full access right away. Subscribing is optional.</p>
      <form class="gate-form" novalidate>
        <label class="gate-label" for="${id}-name">First name (optional)</label>
        <input id="${id}-name" type="text" name="first_name" autocomplete="given-name" maxlength="60">
        <label class="gate-label" for="${id}-email">Email</label>
        <input id="${id}-email" type="email" name="email" autocomplete="email" required>
        <label class="gate-check"><input type="checkbox" name="subscribe" value="yes">
          <span>Yes, email me the daily Money Trail update. Unsubscribe anytime.</span></label>
        <input type="text" name="website" tabindex="-1" autocomplete="off" class="hp" aria-hidden="true">
        <button type="submit">Open the tool</button>
        <p class="gate-msg" role="status"></p>
      </form>
      ${videoLink("gate-video")}
      <p class="gate-note">Your email goes only to Sandie's list. Never sold or shared.</p>
    </div>`;
  };

  function wireGate(root = view) {
    root.querySelectorAll(".gate-form").forEach(form => form.onsubmit = async e => {
      e.preventDefault();
      const email = form.email.value.trim().toLowerCase();
      const name = form.first_name.value.trim().slice(0, 60);
      const msg = form.querySelector(".gate-msg");
      if (form.website.value) return;
      if (!/^[^\s@=+\-][^\s@]*@[^\s@]+\.[^\s@]{2,}$/.test(email) || email.length > 254) {
        msg.textContent = "That email doesn't look right. Check it and try again."; return;
      }
      const btn = form.querySelector("button");
      btn.disabled = true; btn.textContent = "Opening…";
      try {
        await fetch(SIGNUP_URL, { method: "POST", mode: "no-cors",
          body: new URLSearchParams({ email, first_name: name, subscribe: form.subscribe.checked ? "yes" : "no",
                                      page: currentPage.tab || "", website: "" }) });
      } catch { /* still unlock: never punish a reader for a network hiccup */ }
      try { localStorage.setItem(EMAIL_KEY, email); } catch { /* private mode */ }
      route();
    });
  }

  // Everything except the free part of Today: show the top of the page, faded, with the signup card over it.
  function lockView(lead) {
    view.innerHTML = `<div class="locked-preview" aria-hidden="true">${view.innerHTML}</div>${gateCard(lead)}`;
    wireGate();
  }

  /* ---------- Router ---------- */
  async function route() {
    const [, tab = "today", arg] = location.hash.split("/");
    const active = tab === "theme" ? "themes" : tab === "country" ? "world" : tab === "legends" ? "smart" : (tab === "industry" || tab === "method") ? "innovation" : tab;
    document.querySelectorAll(".tabs a").forEach(a => a.classList.toggle("active", a.dataset.tab === active));
    view.onclick = null;  // page handlers (the journal's buttons) never leak into other pages
    view.innerHTML = `<div class="empty">Loading…</div>`;
    const pages = { today: () => renderToday(arg), themes: renderThemes, theme: () => renderTheme(arg), innovation: renderInnovation, industry: () => renderIndustry(arg), method: async () => renderMethod(), lineup: renderLineup, smart: renderSmart, setups: renderSetups, macro: renderMacro, world: renderWorld, country: () => renderCountry(arg), legends: renderLegends, longterm: renderLongterm, scorecard: renderScorecard, learn: renderLearn, journal: renderJournal };
    await (pages[tab] || pages.today)();
    const open = unlocked();
    if (!open && tab in pages && tab !== "today") {
      lockView({ themes: "See where the money flows in every theme", theme: "See the full supply chain map",
        lineup: "See the stocks where the theme, smart money and the chart line up", smart: "See what insiders and Congress are buying",
        setups: "See today's swing and put setups with entries and stops", innovation: "See the Innovation radar across 12 industries",
        industry: "See every innovation and the stocks that ride it", method: "See how the buy zone verdicts work",
        macro: "The news cycle read through history: recession odds and what likely does well", world: "See what is happening outside the US and which stocks feel it", learn: "A new lesson every day, plus every setup with real examples", journal: "Your private trade journal", legends: "See what Buffett, Dalio and other great investors are buying", longterm: "See the long term buys where the price and the chart are both ready", scorecard: "See how the dashboard's calls actually did", country: "See which stocks this country's news hits" }[tab]);
    }
    $("#pdf-btn").style.display = open ? "" : "none";
    const names = { today: "Daily brief", themes: "Themes", theme: "Theme", innovation: "Innovation radar", industry: "Innovation", method: "How verdicts work", lineup: "Lineup", smart: "Smart money", setups: "Setups", macro: "Macro", world: "World", country: "Country", legends: "Great minds", longterm: "Long term", scorecard: "Scorecard", learn: "Learn", journal: "Journal" };
    const title = (tab === "theme" || tab === "industry" || tab === "country") ? ($("#view h2")?.textContent || "Theme") : (names[tab] || "Daily brief");
    currentPage = { tab: tab in pages ? tab : "today", title, arg };
    $("#page-title").textContent = `${title} · ${new Date().toLocaleDateString([], { dateStyle: "medium" })}`;
    window.scrollTo(0, 0);
  }

  /* ---------- PDF of the current page ---------- */
  let currentPage = { tab: "today", title: "Daily brief" };
  async function downloadPdf() {
    const btn = $("#pdf-btn");
    const day = new Date().toISOString().slice(0, 10);
    const slug = (currentPage.tab === "theme" ? `theme-${currentPage.arg}` : currentPage.tab === "industry" ? `innovation-${currentPage.arg}` : currentPage.tab === "country" ? `country-${currentPage.arg}` : currentPage.tab === "today" && currentPage.arg ? `brief-${currentPage.arg}` : currentPage.tab);
    const filename = `money-trail-${slug}-${day}.pdf`;

    // Build a print copy: page header, the page itself, and the disclaimer. Always light, never cut off.
    const wrap = document.createElement("div");
    wrap.className = "pdf-doc";
    wrap.innerHTML = `<div class="pdf-head"><b>Money Trail</b> · ${esc(currentPage.title)} · ${esc(day)}<br>
      <span>${esc(location.href)}</span></div>`;
    const copy = view.cloneNode(true);
    copy.removeAttribute("id");
    copy.querySelectorAll(".filters, .acct-in, #acct button").forEach(el => el.remove());
    copy.querySelectorAll(".table-wrap").forEach(el => { el.style.overflow = "visible"; });
    wrap.appendChild(copy);
    wrap.appendChild($(".disclaimer").cloneNode(true));

    if (!window.html2pdf) { window.print(); return; }
    // Letter paper minus margins: about 740px wide in portrait, 990px in landscape.
    const landscape = ["smart", "setups", "lineup"].includes(currentPage.tab);
    const width = landscape ? 990 : 740;
    wrap.style.width = `${width}px`;
    const root = document.documentElement, prevTheme = root.getAttribute("data-theme");
    root.setAttribute("data-theme", "light");
    const scrollPos = window.scrollY;
    window.scrollTo(0, 0);
    btn.disabled = true; btn.textContent = "Making PDF…";
    try {
      await window.html2pdf().set({
        margin: [8, 8, 10, 8],
        filename,
        image: { type: "jpeg", quality: 0.85 },
        html2canvas: { scale: 1.6, useCORS: true, windowWidth: document.documentElement.clientWidth, scrollX: 0, scrollY: 0, backgroundColor: "#ffffff" },
        jsPDF: { unit: "mm", format: "letter", orientation: landscape ? "landscape" : "portrait" },
        pagebreak: { mode: ["css", "legacy"], avoid: ["tr", ".signal", ".layer", ".theme-card", ".level"] },
      }).from(wrap).save();
    } catch (err) {
      window.print();
    } finally {
      window.scrollTo(0, scrollPos);
      prevTheme ? root.setAttribute("data-theme", prevTheme) : root.removeAttribute("data-theme");
      btn.disabled = false; btn.textContent = "Download PDF";
    }
  }
  $("#pdf-btn").onclick = downloadPdf;

  document.addEventListener("click", e => {
    const b = e.target.closest("[data-tk]");
    if (b) { e.preventDefault(); e.stopPropagation(); openTicker(b.dataset.tk); }
  });
  $("#drawer-close").onclick = closeDrawer;
  $("#scrim").onclick = closeDrawer;
  document.addEventListener("keydown", e => { if (e.key === "Escape") closeDrawer(); });
  $("#search").onsubmit = e => { e.preventDefault(); const v = $("#search-input").value.trim(); if (v) openTicker(v); };

  load("meta.json", {}).then(meta => {
    const when = meta?.generated ? new Date(meta.generated).toLocaleString([], { dateStyle: "medium", timeStyle: "short" }) : "never";
    $("#updated").textContent = `Updated ${when}`;
    if (YOUTUBE_URL) $("#updated").parentElement.insertAdjacentHTML("beforeend", ` · ${videoLink()}`);
  });
  window.addEventListener("hashchange", route);
  ownerUnlock().finally(route);
})();
