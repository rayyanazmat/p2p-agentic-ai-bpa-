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
  $("case-tag").textContent = "LOADING";
  $("evidence").innerHTML = '<p class="muted">Loading case evidence…</p>';
  try {
    const data = await request(`/api/scenarios/${encodeURIComponent(id)}`);
    if (version !== previewVersion) return;
    renderEvidence(data.case);
    $("run-button").disabled = false;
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
$("run-button").addEventListener("click", async () => {
  if (!selected || loading) return;
  loading = true;
  $("run-button").disabled = true;
  $("run-button").firstElementChild.textContent = "Running simulation…";
  $("controller").disabled = true;
  $("policy-gate").disabled = true;
  clearResult();
  $("empty-state").querySelector("h3").textContent = "Running the workflow";
  $("empty-state").querySelector("p").textContent = "The agent is interacting with a fresh local simulator.";
  try {
    const data = await request("/api/run", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        scenario: selected,
        controller: $("controller").value,
        policy_gate: $("controller").value !== "heuristic" && $("policy-gate").checked,
      }),
    });
    renderRun(data);
  } catch (error) {
    showError(error.message);
  } finally {
    loading = false;
    $("run-button").disabled = false;
    $("run-button").firstElementChild.textContent = "Run simulation";
    $("controller").disabled = false;
    $("policy-gate").disabled = $("controller").value === "heuristic";
    $("empty-state").querySelector("h3").textContent = "Ready when you are";
    $("empty-state").querySelector("p").textContent = "Choose a scenario and run the simulation to see what the agent does.";
  }
});

async function initialize() {
  try {
    const data = await request("/api/scenarios");
    scenarios = data.scenarios;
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
