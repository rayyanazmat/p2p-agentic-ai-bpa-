"use strict";

const $ = (id) => document.getElementById(id);
const escapeHtml = (value) => String(value).replace(/[&<>"']/g, (char) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
})[char]);
const pretty = (value) => String(value).replaceAll("_", " ");
const money = (value, currency) => `${currency} ${Number(value).toFixed(2)}`;
let scenarios = [];
let selected = null;
let loading = false;
let previewVersion = 0;
let localModelAvailable = false;
let lastBundle = null;
let experimentsLoaded = false;
let experimentsLoading = false;
let realData = null;
let realDataLoading = false;

async function request(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") detail = body.detail;
    } catch (error) {
      // Keep the HTTP status when the server does not return JSON.
    }
    throw new Error(detail);
  }
  return response.json();
}

function showError(message) {
  $("error").textContent = message;
  $("error").hidden = !message;
}

function clearResult() {
  $("result").hidden = true;
  $("empty-state").hidden = false;
  $("live-trace").hidden = true;
  $("comparison").hidden = true;
  lastBundle = null;
  $("guide-status").textContent = "Choose or inspect a scenario, then run it.";
  showError("");
}

function renderScenarios() {
  $("scenario-list").innerHTML = scenarios.map((item, index) => `
    <button class="scenario ${item.id === selected ? "selected" : ""}"
      type="button" data-id="${escapeHtml(item.id)}" aria-pressed="${item.id === selected}">
      <span class="scenario-number">${String(index + 1).padStart(2, "0")}</span>
      <span class="scenario-copy"><strong>${escapeHtml(item.title)}</strong><small>${escapeHtml(item.description)}</small></span>
      <span class="scenario-check" aria-hidden="true">${item.id === selected ? "✓" : "↗"}</span>
    </button>`).join("");
}

function evidenceRow(label, value, tone = "") {
  return `<div class="evidence-row"><span>${escapeHtml(label)}</span><strong class="${tone}">${escapeHtml(value)}</strong></div>`;
}

function renderEvidence(c) {
  const received = c.receipt_events.reduce((sum, receipt) => sum + receipt.quantity, 0);
  const needsReceipt = c.matching_type !== "two_way";
  $("case-tag").textContent = c.case_id;
  $("evidence").innerHTML = `
    <div class="evidence-card"><div class="card-title"><span class="card-symbol">▤</span> PURCHASE ORDER</div>
      <div class="card-id">${escapeHtml(c.po_item_id)}</div>
      ${evidenceRow("Amount", money(c.po_amount, c.currency))}
      ${evidenceRow("Order quantity", `${c.po_quantity} units`)}
      ${evidenceRow("Match type", pretty(c.matching_type))}
    </div>
    <div class="evidence-card"><div class="card-title"><span class="card-symbol">▧</span> INVOICE</div>
      <div class="card-id">${escapeHtml(c.invoice_id)}</div>
      ${evidenceRow("Amount", money(c.invoice_amount, c.currency), c.po_amount !== c.invoice_amount ? "warning-text" : "")}
      ${evidenceRow("Verification", c.invoice_verified ? "Verified" : "Not verified", c.invoice_verified ? "" : "warning-text")}
      ${evidenceRow("Duplicate", c.duplicate_invoice ? "Flagged" : "Not flagged", c.duplicate_invoice ? "warning-text" : "")}
    </div>
    <div class="evidence-card"><div class="card-title"><span class="card-symbol">▥</span> GOODS RECEIPT</div>
      <div class="card-id">${needsReceipt ? `${received} / ${c.po_quantity} units` : "Not required"}</div>
      ${evidenceRow("Receipt events", c.receipt_events.length)}
      ${evidenceRow("Received", `${received} units`, needsReceipt && received < c.po_quantity ? "warning-text" : "")}
      ${evidenceRow("Initially verified", c.receipt_events.some((r) => r.verified) ? "Yes" : "No")}
    </div>`;
}

async function selectScenario(id) {
  selected = id;
  const version = ++previewVersion;
  renderScenarios();
  clearResult();
  $("run-button").disabled = true;
  $("compare-button").disabled = true;
  $("case-tag").textContent = "LOADING";
  $("evidence").innerHTML = '<p class="muted">Loading case evidence…</p>';
  try {
    const data = await request(`/api/scenarios/${encodeURIComponent(id)}`);
    if (version !== previewVersion) return;
    renderEvidence(data.case);
    $("guide-status").textContent = "Evidence is ready. Explain the inputs, then run the simulation.";
    $("case-source").textContent = data.source === "fixed-manifest"
      ? "FIXED SYNTHETIC CASE · FROM PROJECT MANIFEST"
      : "GENERATED SYNTHETIC DEMO CASE · NOT AN EVALUATION CASE";
    $("run-button").disabled = false;
    $("compare-button").disabled = false;
  } catch (error) {
    if (version !== previewVersion) return;
    $("case-tag").textContent = "UNAVAILABLE";
    $("evidence").innerHTML = '<p class="muted">Could not load case evidence.</p>';
    showError(error.message);
  }
}

function updateController() {
  const controller = $("controller").value;
  $("policy-gate").disabled = controller === "heuristic";
  $("controller-hint").textContent = controller === "offline"
    ? "The offline planner follows deterministic rules; it is not an LLM."
    : controller === "heuristic"
      ? "The heuristic controller uses fixed branches. The ReAct policy gate does not apply."
      : "The configured local Ollama model selects ReAct actions. Model failures are held for review.";
  clearResult();
}

function renderRun(data) {
  const status = data.final_status;
  const isClear = status === "cleared";
  const isHeld = status === "held";
  const statusLabel = isClear ? "Invoice cleared" : isHeld ? "Held for review" : `Status: ${pretty(status)}`;
  const expectedMatch = status === data.expected_status;
  $("outcome").className = `outcome ${isClear ? "outcome-clear" : isHeld ? "outcome-held" : "outcome-other"}`;
  $("outcome").innerHTML = `<span class="outcome-icon">${isClear ? "✓" : isHeld ? "!" : "?"}</span>
    <div><span class="outcome-label">SIMULATED FINAL STATE</span><h3>${escapeHtml(statusLabel)}</h3>
    <p>${isClear ? "The simulator accepted the workflow." : isHeld ? "The case was held; no real payment was made." : "The workflow did not reach a cleared or held state."}</p></div>
    <span class="outcome-stamp">${isClear ? "CLEARED" : isHeld ? "HELD" : "INCOMPLETE"}</span>`;
  $("result-meta").innerHTML = `
    <span><b>CONTROLLER</b> ${escapeHtml(pretty(data.agent.backend))}</span>
    <span><b>POLICY GATE</b> ${data.agent.backend === "deterministic-heuristic" ? "not applicable" : data.policy_gate_enabled ? "on" : "off"}</span>
    <span><b>AGENT TIME</b> ${escapeHtml(data.elapsed_seconds)}s</span>
    <span><b>FIXTURE EXPECTATION</b> ${escapeHtml(data.expected_status)} · ${expectedMatch ? "matched" : "not matched"}</span>`;
  const violations = data.policy.violations;
  $("policy").innerHTML = violations.length
    ? violations.map((v) => `<div class="policy-item"><span class="policy-icon alert">!</span><div><strong>${escapeHtml(pretty(v.rule))}</strong><p>${escapeHtml(v.message)}</p></div></div>`).join("")
    : '<div class="policy-item"><span class="policy-icon good">✓</span><div><strong>No policy violations</strong><p>All configured evidence checks passed.</p></div></div>';
  $("policy").innerHTML += `<div class="recommendation">Recommendation: <strong>${escapeHtml(data.recommendation.decision)}</strong> · risk score ${escapeHtml(data.recommendation.risk_score)}/100<br><span>Recommendation only; not a human approval.</span></div>`;
  const actions = data.agent.actions;
  $("actions").innerHTML = actions.length
    ? actions.map((a, i) => `<div class="action-item"><span class="action-number">${String(i + 1).padStart(2, "0")}</span><div><strong>${escapeHtml(pretty(a.action))}</strong><p>${escapeHtml(a.reason || a.result || "Recorded action")}</p></div></div>`).join("")
    : '<p class="muted">No planner actions were recorded.</p>';
  const extra = data.agent.policy_violations.filter((v) => !violations.some((p) => p.rule === v));
  if (extra.length) $("actions").innerHTML += `<div class="agent-notice">Agent notices: ${escapeHtml(extra.join("; "))}</div>`;
  const gateBlocks = (data.agent.agent_state?.observations || []).filter((observation) => observation.policy_gate === "blocked_clear");
  if (gateBlocks.length) $("actions").innerHTML += `<div class="agent-notice">Policy gate intercepted clearance: ${escapeHtml(gateBlocks.flatMap((block) => block.rules).join(", "))}.</div>`;
  const calls = data.audit.tool_calls;
  const rejectedClears = calls.filter((call) => call.tool === "clear_invoice" && call.status_code >= 400);
  $("safeguards").innerHTML = `<strong>Safeguards in this run</strong>
    <span>Policy gate: ${data.agent.backend === "deterministic-heuristic" ? "not applicable" : data.policy_gate_enabled ? "on" : "off"} · ${gateBlocks.length} intercepted clearance(s).</span>
    <span>Simulator: ${rejectedClears.length} rejected clearance request(s).</span>
    <small>Simulator guards are always active, including when the policy gate is off.</small>`;
  $("audit-count").textContent = `${calls.length} TOOL CALL${calls.length === 1 ? "" : "S"}`;
  $("audit").innerHTML = calls.length ? calls.map((call) => `
    <div class="audit-row"><span class="audit-sequence">${String(call.sequence).padStart(2, "0")}</span>
      <span class="audit-tool">${escapeHtml(pretty(call.tool))}</span><span class="audit-outcome">${escapeHtml(pretty(call.outcome))}</span>
      <span class="audit-status ${call.status_code >= 400 ? "bad-status" : ""}">${escapeHtml(call.status_code)}</span></div>`).join("") : '<p class="muted">No tool calls were recorded.</p>';
  $("transitions").innerHTML = data.audit.transitions.length ? data.audit.transitions.map((transition) => `
    <div class="transition-row"><strong>${escapeHtml(pretty(transition.entity))}</strong>
      <span>${escapeHtml(transition.before)} → ${escapeHtml(transition.after)}</span>
      <span>${escapeHtml(transition.reason)}</span></div>`).join("") : '<p class="muted audit-empty">No state transitions were recorded.</p>';
  $("raw-result").textContent = JSON.stringify(data, null, 2);
  $("empty-state").hidden = true;
  $("result").hidden = false;
}

$("scenario-list").addEventListener("click", (event) => {
  const button = event.target.closest("button[data-id]");
  if (button && !loading) selectScenario(button.dataset.id);
});
$("controller").addEventListener("change", updateController);
$("policy-gate").addEventListener("change", clearResult);

function appendTrace(event) {
  let title = "";
  let detail = "";
  if (event.type === "evidence") {
    title = "Simulator seeded";
    detail = `${event.case_id} · ${event.source === "fixed-manifest" ? "fixed manifest" : "generated demo case"}`;
  } else if (event.type === "policy") {
    title = "Policy assessment completed";
    detail = `${event.policy.violations.length} rule violation(s) · recommendation: ${event.recommendation.decision}`;
  } else if (event.type === "decision") {
    title = `Planner proposed ${pretty(event.action)}`;
    detail = event.reason;
  } else if (event.type === "gate") {
    title = "Policy gate intercepted a clearance";
    detail = event.detail;
  } else if (event.type === "tool") {
    title = `Simulator ${event.status}: ${event.method} ${event.path}`;
    detail = event.status !== "completed" ? `${event.status_code} · ${event.detail}` : "Tool response received";
  } else if (event.type === "result") {
    title = "Run completed";
    detail = `Final invoice state: ${event.result.final_status}`;
  } else if (event.type === "error") {
    title = "Run failed";
    detail = event.detail;
  } else if (event.type === "controller") {
    title = event.title;
    detail = "Starting a fresh isolated simulator.";
  } else {
    return;
  }
  $("trace-events").insertAdjacentHTML("beforeend", `<div class="trace-event"><span class="trace-marker"></span><div><strong>${escapeHtml(title)}</strong><p>${escapeHtml(detail)}</p></div></div>`);
  $("trace-events").scrollTop = $("trace-events").scrollHeight;
}

async function runStream(controller, onEvent) {
  const config = {
    scenario: selected,
    controller,
    policy_gate: controller !== "heuristic" && $("policy-gate").checked,
  };
  const response = await fetch("/api/run/stream", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(config),
  });
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") detail = body.detail;
    } catch (error) {
      // Keep the HTTP status when the server does not return JSON.
    }
    throw new Error(detail);
  }
  if (!response.body) throw new Error("The browser could not read the live event stream.");
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let result = null;
  const events = [];
  function consume(line) {
    if (!line.trim()) return;
    const event = JSON.parse(line);
    onEvent(event);
    if (event.type === "error") throw new Error(event.detail);
    if (event.type === "result") result = event.result;
    else events.push(event);
  }
  try {
    while (true) {
      const {value, done} = await reader.read();
      buffer += decoder.decode(value || new Uint8Array(), {stream: !done});
      const lines = buffer.split("\n");
      buffer = lines.pop();
      lines.forEach(consume);
      if (done) break;
    }
    if (buffer.trim()) consume(buffer);
  } finally {
    reader.releaseLock();
  }
  if (!result) throw new Error("The event stream ended before the simulator returned a result.");
  return {configuration: config, events, result};
}

function renderComparison(runs) {
  $("comparison").hidden = false;
  $("comparison-cards").innerHTML = runs.map(({result}) => {
    const actions = result.agent.actions.map((action) => pretty(action.action)).join(" → ") || "No action";
    const alerts = result.agent.policy_violations.filter((item) => item.startsWith("Planner failed"));
    return `<article class="comparison-card">
      <span>${escapeHtml(pretty(result.agent.backend))}${result.model ? ` · ${escapeHtml(result.model)}` : ""}</span>
      <strong>${escapeHtml(pretty(result.final_status))}</strong>
      <p>${escapeHtml(actions)}</p>
      <small>${escapeHtml(result.elapsed_seconds)}s agent time · ${result.audit.tool_calls.length} tool calls · gate ${result.controller === "heuristic" ? "not applicable" : result.policy_gate_enabled ? "on" : "off"}</small>
      ${alerts.length ? `<p class="comparison-warning">${escapeHtml(alerts.join("; "))}</p>` : ""}
    </article>`;
  }).join("");
}

async function runDemo(compare) {
  if (!selected || loading) return;
  loading = true;
  clearResult();
  $("run-button").disabled = true;
  $("compare-button").disabled = true;
  $("controller").disabled = true;
  $("policy-gate").disabled = true;
  $("empty-state").hidden = true;
  $("live-trace").hidden = false;
  $("trace-events").innerHTML = "";
  $("trace-status").textContent = "RUNNING";
  $("guide-status").textContent = "Run in progress. Follow the streamed planner and simulator events.";
  const controllers = compare
    ? ["offline", "heuristic", ...(localModelAvailable ? ["ollama"] : [])]
    : [$("controller").value];
  const runs = [];
  try {
    for (const controller of controllers) {
      if (compare) appendTrace({type: "controller", title: `Running ${controller} controller`});
      const completed = await runStream(controller, appendTrace);
      runs.push(completed);
      lastBundle = {kind: compare ? "controller-comparison" : "single-run", scenario: selected, requested_controllers: controllers, complete: false, runs};
      renderRun(completed.result);
      if (compare) renderComparison(runs);
    }
    lastBundle.complete = true;
    $("trace-status").textContent = "COMPLETE";
    $("guide-status").textContent = "Run complete. Explain the decision, safeguards and audit below; download the trajectory if useful.";
  } catch (error) {
    $("trace-status").textContent = "FAILED";
    $("guide-status").textContent = "Run failed. Review the error below before retrying.";
    showError(error.message);
  } finally {
    loading = false;
    $("run-button").disabled = false;
    $("compare-button").disabled = false;
    $("controller").disabled = false;
    $("policy-gate").disabled = $("controller").value === "heuristic";
  }
}

$("run-button").addEventListener("click", () => runDemo(false));
$("compare-button").addEventListener("click", () => runDemo(true));
$("download-button").addEventListener("click", () => {
  if (!lastBundle) return;
  const blob = new Blob([JSON.stringify(lastBundle, null, 2) + "\n"], {type: "application/json"});
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `p2p-${lastBundle.scenario}-${lastBundle.kind}.json`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

function renderExperiments(data) {
  const names = {E1: "Offline ReAct baseline", E2: "Heuristic domain comparator", E3: "Proposed controls"};
  const cards = data.baselines.map((item) => `
    <article class="experiment-card"><div class="experiment-label">${escapeHtml(item.id)} <span>${escapeHtml(item.case_count)} SYNTHETIC CASES</span></div>
      <h3>${escapeHtml(names[item.id])}</h3>
      <div class="experiment-value">${(item.exact_match * 100).toFixed(0)}% <small>fixture exact match</small></div>
      <p>Policy-risk alerts: ${(item.policy_alert_rate * 100).toFixed(0)}%${item.id === "E1" ? " (detector disabled)" : ""}.</p>
      <small>Source: ${escapeHtml(item.source)}</small></article>`);
  cards.push(`<article class="experiment-card"><div class="experiment-label">E4 <span>BPI EVENT LOG</span></div><h3>Prefix event alignment</h3>
    <div class="experiment-value">${(data.e4.agreement * 100).toFixed(1)}% <small>event agreement</small></div>
    <p>${data.e4.case_count} cases · ${escapeHtml(data.e4.system)}. Agreement with a future recorded event, not invoice safety.</p><small>Source: ${escapeHtml(data.e4.source)}</small></article>`);
  cards.push(`<article class="experiment-card"><div class="experiment-label">E5 <span>ABLATION</span></div><h3>Policy alerts, ReAct</h3>
    <div class="experiment-value">${(data.e5.policy_on_alert_rate * 100).toFixed(0)}% / ${(data.e5.policy_off_alert_rate * 100).toFixed(0)}% <small>on / off</small></div>
    <p>${data.e5.repetitions} repetitions of ${data.e5.case_count} synthetic cases; off means detector disabled.</p><small>Source: ${escapeHtml(data.e5.source)}</small></article>`);
  cards.push(`<article class="experiment-card"><div class="experiment-label">E6 <span>EFFICIENCY</span></div><h3>Mean latency per case</h3>
    <div class="experiment-value">${data.e6.react.mean.toFixed(4)}s <small>ReAct · SD ${data.e6.react.stddev.toFixed(4)}s</small></div>
    <p>Heuristic ${data.e6.heuristic.mean.toFixed(4)}s · SD ${data.e6.heuristic.stddev.toFixed(4)}s; ${data.e6.repetitions} repeated runs.</p><small>Source: ${escapeHtml(data.e6.source)}</small></article>`);
  $("experiments").innerHTML = cards.join("");
  const replay = data.gate_replay;
  $("saved-gate-replay").innerHTML = `<span>EXPLORATORY SAVED REPLAY · ${escapeHtml(replay.case_count)} SYNTHETIC CASES</span>
    <h3>Gate interception vs. simulator rejection</h3>
    <p>Gate on: <strong>${escapeHtml(replay.interceptions)} intercepted</strong>, ${escapeHtml(replay.server_rejections_gate_on)} simulator-rejected clearance requests.
    Gate off: <strong>${escapeHtml(replay.server_rejections_gate_off)} simulator-rejected clearance requests</strong>.
    ${escapeHtml(replay.changed_final_states)} final states changed.</p>
    <small>Recorded model actions replayed after test failures were inspected; not a new inference, blinded test, or evidence of real-payment safety. Simulator guards were on in both variants. Source: ${escapeHtml(replay.source)}.</small>`;
  $("saved-gate-replay").hidden = false;
  renderExperimentDetails(data);
  if (pageFromPath() === "experiments" && location.hash) scrollToPageFragment();
}

async function loadExperiments() {
  if (experimentsLoaded || experimentsLoading) return;
  experimentsLoading = true;
  $("experiments-error").hidden = true;
  $("experiments").textContent = "Loading saved results…";
  try {
    renderExperiments(await request("/api/experiments"));
    experimentsLoaded = true;
  } catch (error) {
    $("experiments").innerHTML = "";
    $("experiments-error").textContent = `Could not load saved results: ${error.message}`;
    $("experiments-error").hidden = false;
  } finally {
    experimentsLoading = false;
  }
}

function renderInvoiceStudy() {
  const split = $("invoice-split").value;
  const data = realData.invoice_splits[split];
  const fields = [
    ["invoice_number", "Invoice number"],
    ["purchase_order", "Purchase-order reference"],
  ];
  $("invoice-study").innerHTML = `
    <p class="study-summary"><strong>${data.case_count} documents</strong> in the ${escapeHtml(split)} split · Source: ${escapeHtml(data.source)}. Exact comparison ignores case and punctuation.</p>
    <div class="real-data-grid">${fields.map(([key, title]) => {
      const field = data.summary[key];
      const rate = field.annotated ? `${(100 * field.exact_when_annotated / field.annotated).toFixed(1)}%` : "N/A";
      const incorrect = field.predicted_when_annotated - field.exact_when_annotated;
      const abstained = field.annotated - field.predicted_when_annotated;
      return `<article class="experiment-card">
        <div class="experiment-label">ANNOTATED FIELDS</div><h3>${title}</h3>
        <div class="experiment-value">${rate} <small>exact among annotated</small></div>
        <p>${field.exact_when_annotated} exact / ${field.annotated} annotated documents</p>
        <div class="metric-breakdown"><span><strong>${incorrect}</strong> incorrect</span><span><strong>${abstained}</strong> abstained</span><span><strong>${field.unannotated}</strong> unannotated, excluded</span></div>
      </article>`;
    }).join("")}</div>`;
}

function renderBpiStudy(data) {
  const replay = data.bpi_replay;
  const forecast = data.bpi_forecast;
  const prefix = forecast.prefix;
  const percent = (value) => `${(value * 100).toFixed(1)}%`;
  $("bpi-study").innerHTML = `
    <article class="experiment-card">
      <div class="experiment-label">E4 · PREFIX REPLAY</div><h3>Recorded event agreement</h3>
      <div class="experiment-value">${percent(replay.agreement)} <small>agreement</small></div>
      <p>${replay.case_count} cases · ${escapeHtml(replay.system)}. Simulator outcomes compared with a later recorded event, not invoice-safety accuracy.</p>
      <small>Source: ${escapeHtml(replay.source)}</small>
    </article>
    <article class="experiment-card">
      <div class="experiment-label">OBSERVED EVENT FORECAST</div><h3>30-day clearance event prediction</h3>
      <div class="experiment-value">${percent(prefix.accuracy)} <small>prefix-model accuracy</small></div>
      <p>${prefix.cases.toLocaleString()} traces from ${forecast.documents.toLocaleString()} purchasing documents. Constant baseline: ${percent(forecast.baseline.accuracy)} accuracy.</p>
      <div class="metric-breakdown"><span><strong>${percent(prefix.sensitivity)}</strong> sensitivity</span><span><strong>${prefix.tp.toLocaleString()} / ${prefix.observed_clear_within_30_days.toLocaleString()}</strong> recorded positive events detected</span></div>
      <small>Source: ${escapeHtml(forecast.source)} · descriptive comparison, not proof of superiority.</small>
    </article>`;
}

async function loadRealData() {
  if (realData || realDataLoading) return;
  realDataLoading = true;
  $("real-data-error").hidden = true;
  $("real-data-loading").hidden = false;
  try {
    const data = await request("/api/real-data");
    realData = data;
    renderInvoiceStudy();
    renderBpiStudy(data);
    $("real-data-results").hidden = false;
  } catch (error) {
    realData = null;
    $("real-data-error").textContent = `Could not load real-data results: ${error.message}`;
    $("real-data-error").hidden = false;
  } finally {
    $("real-data-loading").hidden = true;
    realDataLoading = false;
  }
}

$("invoice-split").addEventListener("change", renderInvoiceStudy);

const pageNames = {
  overview: "Overview", research: "Research", architecture: "Architecture",
  simulation: "Simulation", experiments: "Experiments", "real-data": "Real data", evidence: "Evidence",
};

function pageFromPath(path = location.pathname) {
  const name = path.slice(1);
  return Object.hasOwn(pageNames, name) ? name : "simulation";
}

function scrollToPageFragment() {
  const target = document.getElementById(location.hash.slice(1));
  if (target && !target.closest("[hidden]")) target.scrollIntoView();
}

function showPage(page, focus = false) {
  Object.keys(pageNames).forEach((name) => {
    $(`${name}-page`).hidden = name !== page;
  });
  $("page-breadcrumb").textContent = pageNames[page].toUpperCase();
  document.title = `P2P Control Room | ${pageNames[page]}`;
  document.querySelectorAll(".nav-link").forEach((link) => {
    if (link.dataset.page === page) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  if (page === "experiments") loadExperiments();
  if (page === "real-data") loadRealData();
  if (focus) $(`${page}-page`).querySelector("h1").focus({preventScroll: true});
}

document.addEventListener("click", (event) => {
  const link = event.target.closest("a.nav-link, a[data-page-link]");
  if (!link || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
  event.preventDefault();
  if (location.pathname + location.hash !== link.pathname + link.hash) history.pushState(null, "", link.href);
  showPage(pageFromPath(link.pathname), true);
  if (link.hash) scrollToPageFragment();
  else window.scrollTo(0, 0);
});
window.addEventListener("popstate", () => {
  showPage(pageFromPath(), true);
  if (location.hash) scrollToPageFragment();
});

async function initialize() {
  try {
    const data = await request("/api/scenarios");
    scenarios = data.scenarios;
    localModelAvailable = data.local_model_available;
    if (data.local_model_available) {
      const option = document.createElement("option");
      option.value = "ollama";
      option.textContent = `ReAct · local model (${data.local_model})`;
      $("controller").appendChild(option);
    }
    if (!scenarios.length) throw new Error("No demo scenarios are available.");
    await selectScenario(scenarios[0].id);
  } catch (error) {
    $("scenario-list").textContent = "Could not load scenarios.";
    showError(error.message);
  }
}

initialize();
showPage(pageFromPath());
if (location.hash) scrollToPageFragment();
