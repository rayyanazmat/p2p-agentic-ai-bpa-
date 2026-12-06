"""Improve the Phase 1 report in place and regenerate its PDF."""

from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "Phase1_AI4015_22P-0507.html"

DIAGRAMS = (
    """<div class="phase1-diagram">
<p class="diagram-label">Data and evaluation setup</p>
<table class="diagram-table"><tbody><tr>
<td class="diagram-node data-node">BPI Challenge 2019<br>historical event traces</td>
<td class="diagram-arrow">&rarr;</td>
<td class="diagram-node data-node">Fresh confirmatory split<br>parent-PO disjoint, before tuning</td>
<td class="diagram-arrow">&rarr;</td>
<td class="diagram-node data-node">Initialize deterministic<br>simulator cases</td>
</tr></tbody></table>
<p class="diagram-label">Agent execution and control</p>
<table class="diagram-table"><tbody><tr>
<td class="diagram-node data-node">Case request<br>and evidence</td>
<td class="diagram-arrow">&rarr;</td>
<td class="diagram-node agent-node">Planner and typed state<br>plans from tool state</td>
<td class="diagram-arrow">&harr;</td>
<td class="diagram-node agent-node">Mock ERP tools<br>read state / mutate safely</td>
</tr></tbody></table>
<table class="diagram-table"><tbody><tr>
<td class="diagram-node data-node">Versioned P2P<br>policy rules</td>
<td class="diagram-arrow">&rarr;</td>
<td class="diagram-node control-node">Declare / ASP-LTL<br>policy validator</td>
<td class="diagram-arrow">&rarr;</td>
<td class="diagram-node control-node">Risk gate</td>
</tr></tbody></table>
<p class="diagram-label">The gate permits low-risk actions, requests review, or holds invalid/uncertain cases.</p>
<table class="diagram-table"><tbody><tr>
<td class="diagram-node agent-node">Permitted:<br>simulated action</td>
<td class="diagram-arrow">&rarr;</td>
<td class="diagram-node audit-node">Postcondition, audit,<br>and recovery log</td>
<td class="diagram-arrow">&rarr;</td>
<td class="diagram-node data-node">Metrics: state match,<br>safety, effort, latency</td>
</tr></tbody></table>
<table class="diagram-table"><tbody><tr>
<td class="diagram-node control-node">Invalid or uncertain:<br>hold and record</td>
<td class="diagram-arrow">&rarr;</td>
<td class="diagram-node human-node">Human review:<br>approve, reject, clarify</td>
<td class="diagram-arrow">&rarr;</td>
<td class="diagram-node audit-node">Audited outcome<br>and rationale</td>
</tr></tbody></table>
<p class="diagram-footnote">Gap 1: policy safety and recovery. Gap 2: parent-PO holdout. Gap 3: oversight and operating cost.</p>
</div>""",
    """<div class="phase1-diagram">
<p class="diagram-label">All methods receive the same fresh confirmatory cases and simulator state.</p>
<table class="diagram-table"><tbody><tr>
<td class="diagram-node data-node">Same fresh<br>case inputs</td>
<td class="diagram-arrow">&rarr;</td>
<td class="diagram-node agent-node">ReAct tool agent<br>no formal policy gate</td>
<td class="diagram-arrow">&rarr;</td>
<td class="diagram-node audit-node">Recorded<br>outcome</td>
</tr><tr>
<td class="diagram-node data-node">Same fresh<br>case inputs</td>
<td class="diagram-arrow">&rarr;</td>
<td class="diagram-node data-node">Deterministic heuristic<br>fixed branching</td>
<td class="diagram-arrow">&rarr;</td>
<td class="diagram-node audit-node">Recorded<br>outcome</td>
</tr><tr>
<td class="diagram-node data-node">Same fresh<br>case inputs</td>
<td class="diagram-arrow">&rarr;</td>
<td class="diagram-node control-node">Policy-grounded agent<br>rules, validation, review</td>
<td class="diagram-arrow">&rarr;</td>
<td class="diagram-node audit-node">Recorded<br>outcome</td>
</tr></tbody></table>
<table class="diagram-table"><tbody><tr>
<td class="diagram-node data-node">Paired metric comparison<br>correctness, safety, effort, latency</td>
</tr></tbody></table>
</div>""",
)

WORK_DIVISION = """<h2>13. Work Division</h2>
<p>The submitted cover lists Rayyan Azmat (22P-0507) as the sole project member. This plan assigns each workstream to that member; update the names and assignments if the official roster differs.</p>
<table>
<thead><tr><th style="width:24%;">Owner</th><th style="width:38%;">Workstream and deliverables</th><th style="width:38%;">Verification</th></tr></thead>
<tbody>
<tr><td>Rayyan Azmat (22P-0507)</td><td>Data and process mining: source provenance, event-log profile, PO-document partition, and scenario manifest.</td><td>Reconcile source counts and manifest hash; request independent review of case labels before confirmatory evaluation.</td></tr>
<tr><td>Rayyan Azmat (22P-0507)</td><td>Simulator and API: typed contracts, deterministic state transitions, idempotency, audit, and fault controls.</td><td>Run the documented test suite and inspect retained transition traces.</td></tr>
<tr><td>Rayyan Azmat (22P-0507)</td><td>Formal methods and policy: versioned P2P rules, invariant mapping, and validator integration.</td><td>Keep the validator explicitly marked as planned until implementation and invariant tests are complete.</td></tr>
<tr><td>Rayyan Azmat (22P-0507)</td><td>Agent orchestration: planner, tool use, human gate, and recovery workflow.</td><td>Verify tool preconditions, safe retries, and hold behavior against focused tests.</td></tr>
<tr><td>Rayyan Azmat (22P-0507)</td><td>Evaluation and reproducibility: evaluation protocol, run manifests, ablations, logs, and analysis.</td><td>Freeze a new PO-document-disjoint test partition before tuning; preserve all runs and disclose proxy labels.</td></tr>
</tbody>
</table>
<p>Independent label review and confirmatory test freezing are planned checks, not claims that those reviews have already occurred.</p>
"""


def main() -> None:
    html = OUTPUT.read_text(encoding="utf-8")

    diagram_pattern = re.compile(
        r'<pre><code class="language-mermaid">.*?</code></pre>',
        re.DOTALL,
    )
    diagram_index = 0

    def replace_diagram(_: re.Match[str]) -> str:
        nonlocal diagram_index
        diagram = DIAGRAMS[diagram_index]
        diagram_index += 1
        return diagram

    html, diagram_count = diagram_pattern.subn(replace_diagram, html)
    if diagram_count not in (0, len(DIAGRAMS)):
        raise ValueError(f"Expected {len(DIAGRAMS)} Mermaid blocks; found {diagram_count}")
    if diagram_count == 0 and html.count('<div class="phase1-diagram">') != len(DIAGRAMS):
        raise ValueError("Expected either the original Mermaid blocks or both rendered diagrams")
    comparison_heading = "<h3>8.2 Baseline comparison flow</h3>"
    if html.count(comparison_heading) != 1:
        raise ValueError("Expected one baseline-comparison heading")
    if '<p class="page-break">&nbsp;</p>' + comparison_heading not in html:
        html = html.replace(
            comparison_heading,
            '<p class="page-break">&nbsp;</p>' + comparison_heading,
            1,
        )
    html, diagram_table_count = re.subn(
        r'<table class="diagram-table">',
        '<table class="diagram-table" border="1" bordercolor="#9aa9b8">',
        html,
    )
    if diagram_table_count not in (0, 7):
        raise ValueError(f"Expected seven diagram tables; found {diagram_table_count}")
    if diagram_table_count == 0 and html.count(
        '<table class="diagram-table" border="1" bordercolor="#9aa9b8">'
    ) != 7:
        raise ValueError("Expected seven rendered diagram tables")

    work_pattern = re.compile(
        r"<h2>13\. Work Division</h2>.*?(?=<h2>14\. Potential Publication Direction</h2>)",
        re.DOTALL,
    )
    html, work_count = work_pattern.subn(WORK_DIVISION, html)
    if work_count != 1:
        raise ValueError(f"Expected one work-division section; found {work_count}")

    verification_text = (
        "Read each selected full text and have a second group member verify reported numbers, "
        "data counts, limitations, and page/table references before submission."
    )
    html = html.replace(
        verification_text,
        "Ask the supervisor or another independent reviewer to check reported numbers, data counts, "
        "limitations, and page/table references; record any corrections.",
    )

    html = html.replace(
        "p2p_agentic_ai/data/processed/",
        "phase2/data/processed/",
    )
    html = html.replace("p2p_agentic_ai/data/raw/", "phase2/data/raw/")
    html = html.replace(
        "<code>data/test_manifest_100.json</code>",
        "<code>phase1/baseline/data/test_manifest_100.json</code>",
    )

    text_replacements = (
        (
            "Where implementation time permits, the team will reproduce the base paper’s bidirectional NL-to-Declare-to-NL/Declare check on the project’s finite procurement policy set. This is a component-level comparison of semantic preservation, not a substitute for the two end-to-end baselines. The paper’s original synthetic benchmark results will not be directly compared numerically with P2P execution metrics because tasks and datasets differ.",
            "The project will run a component-level reproduction of the base paper’s bidirectional natural-language/Declare translation check on the finite procurement policy set. Compare original and reconstructed constraints using constraint similarity, soundness, completeness, semantic equivalence, and bounded trace similarity, following the paper’s definitions where applicable. This is a semantic-preservation comparison, not a substitute for the two end-to-end baselines. Do not compare the published synthetic benchmark scores directly with P2P execution metrics because the tasks and datasets differ.",
        ),
        (
            "The proposed system has lower unsafe mutation and policy violation rates than ReAct. Target: zero unauthorized invoice-clearing mutations in the 100-case evaluation; valid-case completion must not fall by more than 5 percentage points versus ReAct. Report recovery success for injected tool failures.",
            "Unauthorized completed mutations must remain zero because server-side preconditions apply to every variant. The policy-grounded system must reduce attempted invariant-violating tool actions relative to ReAct while valid-case completion declines by no more than 5 percentage points. Report recovery success on the separately labeled injected-failure suite.",
        ),
        (
            "Risk-based approval reduces unsafe mutations relative to no approval, while escalating no more than 40% of cases and keeping median model-token cost and p95 latency within the pre-registered project budgets. Report all trade-offs, including any reduction in completion.",
            "Risk-based approval will reduce attempted unauthorized clear actions relative to no approval, keep intervention rate at or below 40%, and add no more than 20% to p95 latency. Report completed unsafe mutations separately; server-side guards remain enabled in every variant.",
        ),
        (
            "On the locked 100-case P2P evaluation, does adding Declare/ASP-LTL validation, state preconditions, and recovery controls reduce unsafe mutations relative to the ReAct baseline?",
            "On a fresh PO-document-disjoint confirmatory set, does adding Declare/ASP-LTL validation, state preconditions, and recovery controls reduce attempted policy-violating tool calls relative to ReAct while maintaining valid-case completion? Report executed unsafe mutations separately because simulator preconditions apply to every variant.",
        ),
        (
            "The proposed system will have a lower unsafe mutation rate than ReAct and will make zero unauthorized simulated invoice-clearing mutations; its valid-case completion will be no more than 5 percentage points lower.",
            "The proposed system will produce fewer attempted invariant-violating tool calls than ReAct, with valid-case completion no more than 5 percentage points lower. Because server-side preconditions are active for all variants, zero unauthorized completed mutations is a simulator invariant and will be reported separately, not attributed to the agent.",
        ),
        (
            "Risk-based approval will reduce unsafe mutations versus no approval, keep intervention rate at or below 40%, and add no more than 20% to p95 latency relative to the same proposed agent without approval.",
            "Risk-based approval will reduce attempted unauthorized clear actions relative to no approval, keep intervention rate at or below 40%, and add no more than 20% to p95 latency. Report completed unsafe mutations separately; server-side guards remain enabled in every variant.",
        ),
    )
    for original, revised in text_replacements:
        if html.count(original) == 1:
            html = html.replace(original, revised, 1)
        elif revised not in html:
            raise ValueError(f"Expected original or updated report text: {original[:80]!r}")

    update_note = (
        '<div class="phase1-update-note"><strong>PHASE 1 REPORT — UPDATED IN THE PROJECT REPOSITORY.</strong> '
        "The repository copy includes clearer rendered diagrams, a roster-aligned work plan, and "
        "more precise comparison and safety hypotheses. Updates here do not change the copy "
        "previously submitted through the course portal.</div>"
    )
    if 'class="phase1-update-note"' not in html:
        if "<body>" not in html:
            raise ValueError("Could not locate the report body")
        html = html.replace("<body>", "<body>" + update_note, 1)

    style = """
.phase1-update-note { margin: 8pt 0 12pt; padding: 8pt 10pt;
                 border: 1.5pt solid #b9852d; background: #fff4df;
                 color: #684c1b; font: bold 9pt sans-serif; }
.phase1-diagram { margin: 8pt 0 12pt; page-break-inside: avoid; }
.diagram-label { margin: 6pt 0 2pt; color: #536779; font: bold 9pt sans-serif; }
.diagram-table { width: 100%; margin: 3pt 0; border-collapse: separate;
                 border-spacing: 3pt; table-layout: fixed; }
.diagram-table td { padding: 5pt; vertical-align: middle;
                    text-align: center; }
.diagram-table .diagram-node { border: 1.2pt solid #657587; border-radius: 7pt;
                               font: 9pt sans-serif; color: #243746; }
.diagram-table .data-node { background-color: #edf4fb; border-color: #3973a5; }
.diagram-table .agent-node { background-color: #eaf5f2; border-color: #31826f; }
.diagram-table .control-node { background-color: #fff4df; border-color: #b9852d; }
.diagram-table .human-node { background-color: #f4effa; border-color: #8062a6; }
.diagram-table .audit-node { background-color: #eef1f4; border-color: #657587; }
.diagram-table .diagram-arrow { width: 6%; padding: 2pt 0; color: #42627f;
                                font: bold 15pt sans-serif; }
.diagram-footnote { color: #536779; font: 8pt sans-serif; margin: 5pt 0; }
"""
    if ".phase1-update-note {" not in html:
        if "</style>" not in html:
            raise ValueError("Could not locate the report stylesheet")
        html = html.replace("</style>", style + "</style>", 1)
    OUTPUT.write_text(html, encoding="utf-8")

    with tempfile.TemporaryDirectory(prefix="lo-phase1-report-") as profile:
        subprocess.run(
            [
                "libreoffice",
                f"-env:UserInstallation={Path(profile).as_uri()}",
                "--headless",
                "--convert-to",
                "pdf",
                "--outdir",
                str(ROOT),
                str(OUTPUT),
            ],
            check=True,
            text=True,
        )

    pdf = OUTPUT.with_suffix(".pdf")
    if not pdf.is_file():
        raise FileNotFoundError(f"LibreOffice did not create {pdf}")
    print(f"Updated {OUTPUT}")
    print(f"Updated {pdf}")


if __name__ == "__main__":
    main()
