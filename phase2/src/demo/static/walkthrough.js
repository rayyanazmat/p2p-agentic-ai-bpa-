"use strict";

const rubric = {
  phase1: [
    ["A1", 8, "Paper selection", "demonstrated", "Ten selected papers and venues are listed.", "/research#literature"],
    ["A2", 7, "Base paper", "demonstrated", "The base paper, method and ranking source are identified.", "/research#base-paper"],
    ["A3", 12, "Critical paper summaries", "demonstrated", "Methods, results and limitations are summarized with source links.", "/research#literature"],
    ["A4", 8, "Cross-paper comparison", "demonstrated", "The literature view compares datasets, results and limitations.", "/research#literature"],
    ["A5", 10, "Research gaps", "partial", "Three gaps are linked to evidence; their eventual resolution is partial.", "/research#research-gaps"],
    ["B1", 6, "Problem and agentic justification", "demonstrated", "The procurement problem and research question are stated.", "/overview"],
    ["B2", 8, "Architecture and methodology", "partial", "The implemented architecture is shown; the proposed Declare validator was not built.", "/architecture#architecture-flow"],
    ["B3", 10, "Data, baselines and evaluation plan", "partial", "Data, comparisons and limitations are documented; the base-paper method remains unreproduced.", "/architecture#methodology"],
    ["B4", 6, "Feasibility, milestones and work division", "partial", "The proposal includes a plan and fallback; this site cannot verify supervisor review.", "/architecture#feasibility"],
    ["C1", 12, "Working baseline", "demonstrated", "A runnable synthetic workflow and baseline instructions are available.", "/#guide-title"],
    ["C2", 8, "GitHub repository", "partial", "Code and run instructions are linked; supervisor access is external.", "/evidence#reproduction"],
    ["D1", 5, "Writing quality and submission", "partial", "The report is available; grading and the submitted copy are external.", "/evidence#submission-status"],
  ],
  phase2: [
    ["A1", 10, "Complete agentic pipeline", "partial", "Live tool calls are shown; E1–E6 use a scripted planner, with a separate local-model study.", "/#guide-title"],
    ["A2", 10, "Gap-specific components", "partial", "Policy and evaluation components exist; the proposed Declare validator was not implemented.", "/research#research-gaps"],
    ["A3", 5, "Robustness and iterative improvement", "partial", "Failures and subsequent gate changes are documented; replay is exploratory.", "/experiments#gate-evidence"],
    ["A4", 8, "Repository quality and documentation", "partial", "Source, tests and instructions are linked; external access is not verified.", "/evidence#reproduction"],
    ["A5", 7, "Reproducibility", "partial", "Scripts and saved artifacts exist; the release is an earlier snapshot.", "/evidence#reproduction"],
    ["B1", 8, "Baseline and base-paper comparison", "partial", "E2 is a domain comparator, not a same-data reproduction of the base paper.", "/research#base-paper"],
    ["B2", 12, "Gap-wise experiments and gap-resolution table", "partial", "Evidence maps to three gaps, but transfer and causal claims remain limited.", "/research#research-gaps"],
    ["B3", 7, "Ablation and efficiency analysis", "partial", "E5 repeats eight variants; simulator guards stay on and approval has no aggregate effect.", "/experiments#ablation-evidence"],
    ["B4", 8, "Failure analysis and limitations", "partial", "Saved model disagreements and rejected calls are shown; no real-payment safety claim follows.", "/experiments#failure-evidence"],
    ["B5", 12, "Paper structure and technical content", "partial", "An eight-page paper draft exists; final review and external submission cannot be verified.", "/evidence#documents"],
    ["B6", 7, "Figures, tables and presentation", "partial", "Saved results and architecture are shown; external assessment remains with the supervisor.", "/experiments"],
    ["B7", 6, "Writing, format and references", "partial", "The paper and bibliography exist; required Turnitin reports are unavailable here.", "/evidence#submission-status"],
  ],
};

const papers = [
  ["Are Large Language Models Fluent in Declarative Process Mining?", "2025 · IJCAI · base paper", "180 synthetic Declare specifications; LLM translation and symbolic checks.", "Constraint similarity, semantic equivalence and trace similarity; GPT-4o had the strongest median performance.", "Translation and synthetic models, not procurement tool execution.", "https://doi.org/10.24963/ijcai.2025/501"],
  ["A Step Towards Cognitive Automation: Integrating LLM Agents with Process Rules", "2025 · BPM", "118 process instances and 54 synthetic requests; ReAct agent with process rules.", "Reported completion was 99% for instances and 85% for requests with rules.", "Controlled provider simulation and expert-model dependency.", "https://doi.org/10.1007/978-3-032-02867-9_19"],
  ["Large Language Models for Process Knowledge Acquisition", "2025/2026 · BISE", "Multi-agent elicitation, analyst studies and two fictive cases.", "Reported usefulness 5.36/7 and ease of use 5.44/7.", "Short studies and limited real-world illustration; not transaction execution.", "https://doi.org/10.1007/s12599-025-00976-w"],
  ["Benchmarking Agentic Workflow Generation", "2025 · ICLR", "WorfBench evaluates graph-structured workflow generation across multiple task domains.", "Reported GPT-4 graph workflow score of 52.47%.", "Plan matching does not establish policy-safe transaction execution.", "https://proceedings.iclr.cc/paper_files/paper/2025/hash/adbe936993aa7cf41e45054d8b72f183-Abstract-Conference.html"],
  ["ITBench: Evaluating AI Agents across Diverse Real-World IT Automation Tasks", "2025 · ICML", "102 IT scenarios with operational tool-using environments.", "Reported resolution rates of 11.4% SRE, 25.2% CISO and 25.8% FinOps, excluding anomaly detection.", "IT operations rather than procurement; outcomes are not directly comparable.", "https://proceedings.mlr.press/v267/jha25a.html"],
  ["Discovering Multi-agent Systems for Resource-centric Business Process Simulation", "2025 · Process Science", "AgentSimulator evaluated across nine public event logs.", "The frequentist variant achieved the best NGD in four of nine logs.", "Models historical behavior, not LLM-based invoice decisions.", "https://doi.org/10.1007/s44311-025-00009-5"],
  ["Enhancing Declarative Business Process Management Availability through Generative AI", "2025 · Process Science", "Terpsichora generated 2,000 synthetic declarative models.", "Both methods reported over 98% label compliance.", "Synthetic model quality does not prove safe operational execution.", "https://doi.org/10.1007/s44311-025-00029-1"],
  ["Evaluating Large Language Models on Business Process Modeling", "2025/2026 · Software and Systems Modeling", "20 processes and 16 models, with POWL generation and refinement.", "Output refinement was more promising than self- or input optimization.", "Control-flow quality alone does not establish correct business decisions.", "https://doi.org/10.1007/s10270-025-01318-w"],
  ["On the Potential of Large Language Models to Solve Semantics-aware Process Mining Tasks", "2025 · Process Science", "Five process-mining tasks derived from the SAP-SAM model corpus.", "Fine-tuned models reached macro-F1 up to 0.79, 0.88 and 0.69 on three tasks.", "Academic model source and ambiguity in valid outputs limit transfer.", "https://doi.org/10.1007/s44311-025-00019-3"],
  ["PM-LLM-Benchmark: Evaluating Large Language Models on Process Mining Tasks", "2025 · ICPM Workshops", "78 prompts across seven process-mining categories, scored by an LLM judge.", "Reported mean scores included 8.4 for Claude-3.5-Sonnet and 8.3 for GPT-4o.", "LLM-judge bias and open-ended evaluation; not business tool execution.", "https://doi.org/10.1007/978-3-031-82225-4_45"],
];

const components = {
  case: ["Case & evidence", "An isolated simulator is seeded with a synthetic purchase order, invoice and receipts. Expected fixture outcomes are withheld from the agent before evaluation."],
  agent: ["Controller", "The offline ReAct planner is scripted; the heuristic is deterministic. Optional Ollama selects bounded actions with a local model. It is not the base-paper translation method."],
  policy: ["Policy & review", "Policy checks flag evidence problems. The optional ReAct gate can intercept a proposed clearance; the approval controller produces a recommendation, not a human approval."],
  simulator: ["Tools & guards", "The agent calls local read, verify, clear or hold tools. Simulator-side preconditions remain active even when the optional policy gate is off."],
  audit: ["Audit & evaluation", "Tool responses, actions, transitions and outcomes are recorded. The evaluator scores final fixture state separately; results and trajectories are saved."],
};

function renderRubric(phase) {
  $("rubric-rows").innerHTML = rubric[phase].map(([id, marks, title, status, note, href]) => `
    <div class="rubric-row">
      <div><span class="rubric-id">${id} · ${marks} MARKS</span><strong>${title}</strong></div>
      <div><span class="status-label ${status}">${status === "demonstrated" ? "Evidence shown" : "Partially evidenced"}</span><p>${note}</p></div>
      <a href="${href}" data-page-link>Explore →</a>
    </div>`).join("");
}

function renderExperimentDetails(data) {
  const percent = (n) => `${(n * 100).toFixed(0)}%`;
  const react = data.e5.variants.react_policy_on_approval_on;
  const heuristic = data.e5.variants.heuristic_policy_on_approval_on;
  const rows = Object.entries(data.e5.variants).map(([name, metrics]) => `
    <tr><th scope="row">${escapeHtml(pretty(name))}</th>
      <td>${percent(metrics.exact_match_rate.mean)} ± ${percent(metrics.exact_match_rate.stddev)}</td>
      <td>${percent(metrics.policy_violation_rate.mean)} ± ${percent(metrics.policy_violation_rate.stddev)}</td>
      <td>${percent(metrics.intervention_rate.mean)} ± ${percent(metrics.intervention_rate.stddev)}</td></tr>`).join("");
  const independent = data.independent.results.map((item) => `<li>${escapeHtml(item.system)}: <strong>${Math.round(item.agreement * item.case_count)}/${item.case_count}</strong> source-label agreement</li>`).join("");
  const examples = data.llm.examples.map((example) => `<details class="failure-example"><summary>${escapeHtml(example.label)} · ${escapeHtml(example.case_id)}</summary>
    <p>Source label: <strong>${escapeHtml(example.source_status)}</strong> · simulator outcome: <strong>${escapeHtml(example.actual_status)}</strong></p>
    <p><strong>Planner actions:</strong> ${example.actions.map((action) => `${escapeHtml(pretty(action.action))}: ${escapeHtml(action.reason || action.result || "Recorded action")}`).join(" → ")}</p>
    <p><strong>Simulator calls:</strong> ${example.tool_calls.map((call) => `${escapeHtml(pretty(call.tool))} (${escapeHtml(call.status_code)})`).join(" → ")}</p></details>`).join("");
  $("experiment-details").innerHTML = `
    <section class="panel walkthrough-panel" id="ablation-evidence"><div class="section-kicker">E5 / ABLATION</div><h2>${Object.keys(data.e5.variants).length} configurations, ${data.e5.repetitions} repetitions</h2>
      <p>Means ± population SD on the same ${data.e5.case_count} synthetic cases; repetitions are not independent population samples. Policy alerts are disabled when policy is off. Approval changes no reported aggregate, and simulator guards remain active.</p>
      <div class="table-scroll"><table class="data-table"><thead><tr><th>Agent and switches</th><th>Fixture match</th><th>Risk alerts</th><th>Intervention</th></tr></thead><tbody>${rows}</tbody></table></div>
      <a href="/evidence-file/ablation" target="_blank" rel="noopener">Open full saved ablation ↗</a></section>
    <section class="panel walkthrough-panel" id="efficiency-evidence"><div class="section-kicker">E6 / EFFICIENCY &amp; RELIABILITY</div><h2>Local execution effort</h2>
      <p>Three repeats on the same deterministic fixture. Mean ± SD for per-case latency: ReAct ${data.e6.react.mean.toFixed(4)} ± ${data.e6.react.stddev.toFixed(4)}s; heuristic ${data.e6.heuristic.mean.toFixed(4)} ± ${data.e6.heuristic.stddev.toFixed(4)}s. Mean p95 latency: ${react.p95_latency_seconds.mean.toFixed(4)}s and ${heuristic.p95_latency_seconds.mean.toFixed(4)}s respectively.</p>
      <p>Tool calls per case: ${react.tool_calls_per_case.mean.toFixed(2)} ReAct and ${heuristic.tool_calls_per_case.mean.toFixed(2)} heuristic. Estimated ReAct tokens: ${react.token_count.mean.toLocaleString()} per 100-case run. The offline provider cost was $${data.e6.offline_cost_per_case_usd.toFixed(2)} per case, not a hosted-model price. Identical outcomes across repeats do not establish stochastic reliability.</p><a href="/evidence-file/results-summary" target="_blank" rel="noopener">Read complete efficiency summary ↗</a></section>
    <section class="panel walkthrough-panel" id="model-evidence"><div class="section-kicker">SEPARATE SYNTHETIC DOCUMENT STUDY</div><h2>Offline baselines and a local model</h2>
      <p>Independent synthetic invoice/PO pairs, grouped by invoice. ${data.independent.conflicting_pairs} pairs have identical inputs with contradictory labels; they remain included. The flag-off ablation retains document-derived coverage amounts.</p>
      <ul class="result-list">${independent}</ul>
      <p><strong>${escapeHtml(data.llm.model)}:</strong> ${data.llm.matches}/${data.llm.case_count} test labels matched; ${data.llm.rejected_clearances} model-requested clearances were rejected by simulator guards. Mean ${data.llm.mean_latency_seconds.toFixed(3)}s; p95 ${data.llm.p95_latency_seconds.toFixed(3)}s; ${data.llm.token_count.toLocaleString()} tokens. Timing excludes parsing.</p>
      <p>One temperature-zero local run; deterministic preflight and state-constrained actions are part of the pipeline. This is not unaided model accuracy, real-invoice generalization or payment safety.</p><div class="inline-links"><a href="/evidence-file/independent-test" target="_blank" rel="noopener">Open offline comparison ↗</a><a href="/evidence-file/llm-test" target="_blank" rel="noopener">Open saved model trajectories ↗</a></div></section>
    <section class="panel walkthrough-panel" id="failure-evidence"><div class="section-kicker">FAILURE ANALYSIS</div><h2>Inspect representative trajectories</h2><p>These are saved synthetic cases, not new model calls. A disagreement with a source label is not proof of an unsafe real payment.</p>${examples}<p>Overall: ${data.llm.case_count - data.llm.matches} label disagreements and ${data.llm.rejected_clearances} rejected clearance requests; categories can overlap. ${data.independent.conflicting_pairs} identical document pairs have contradictory source labels.</p><a href="/evidence-file/devlog" target="_blank" rel="noopener">Read development and failure analysis ↗</a></section>
    <section class="panel walkthrough-panel" id="gate-evidence"><div class="section-kicker">ITERATION / POLICY GATE</div><h2>What changed after the failures?</h2><p>In a post-hoc replay of ${data.gate_replay.case_count} previously inspected model actions, the gate intercepted ${data.gate_replay.interceptions} proposals. Simulator-rejected clearances changed from ${data.gate_replay.server_rejections_gate_off} to ${data.gate_replay.server_rejections_gate_on}; ${data.gate_replay.changed_final_states} final states changed.</p><p>No new model inference occurred in this replay. Guards remained on in both conditions; this does not establish a prospective reduction in unsafe payments.</p><a href="/evidence-file/gate-replay" target="_blank" rel="noopener">Open paired replay ↗</a></section>`;
}

document.addEventListener("DOMContentLoaded", () => {
  renderRubric("phase1");
  document.querySelectorAll(".phase-tab").forEach((button) => {
    button.addEventListener("click", () => {
      document.querySelectorAll(".phase-tab").forEach((item) => {
        const active = item === button;
        item.classList.toggle("active", active);
        item.setAttribute("aria-pressed", String(active));
      });
      renderRubric(button.dataset.rubric);
    });
  });
  $("literature-list").innerHTML = papers.map(([title, venue, method, result, limit, url], index) => `
    <details class="paper-item"><summary><span>${String(index + 1).padStart(2, "0")} · ${escapeHtml(venue)}</span><strong>${escapeHtml(title)}</strong></summary>
      <div><p><strong>Data &amp; method:</strong> ${escapeHtml(method)}</p><p><strong>Reported result:</strong> ${escapeHtml(result)}</p><p><strong>Limitation:</strong> ${escapeHtml(limit)}</p><a href="${url}" target="_blank" rel="noopener noreferrer">Read the paper ↗</a></div></details>`).join("");
  $("literature-table").innerHTML = `<table class="data-table literature-table"><thead><tr><th>Paper / venue</th><th>Data and method</th><th>Reported result</th><th>Limitation</th></tr></thead><tbody>${papers.map(([title, venue, method, result, limit]) => `<tr><th scope="row">${escapeHtml(title)}<br><small>${escapeHtml(venue)}</small></th><td>${escapeHtml(method)}</td><td>${escapeHtml(result)}</td><td>${escapeHtml(limit)}</td></tr>`).join("")}</tbody></table>`;
  function showComponent(name) {
    const [title, detail] = components[name];
    $("component-detail").innerHTML = `<strong>${escapeHtml(title)}</strong><p>${escapeHtml(detail)}</p>`;
    document.querySelectorAll("[data-component]").forEach((button) => button.setAttribute("aria-pressed", String(button.dataset.component === name)));
  }
  document.querySelectorAll("[data-component]").forEach((button) => button.addEventListener("click", () => showComponent(button.dataset.component)));
  showComponent("case");
});
