"""Improve the Phase 1 report in place and regenerate its PDF."""

from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "Phase1_AI4015_22P-0507.html"

REPORT_STYLE = """
@page { size: A4 portrait; margin: 22mm 22mm 20mm; }
body { font-family: 'Liberation Serif', serif; font-size: 11pt;
       line-height: 1.22; color: #111; text-align: justify; }
h1, h2, h3, h4 { color: #111; page-break-after: avoid; }
h1 { font-size: 17pt; margin: 0 0 12pt; }
h2 { font-size: 13.5pt; margin: 14pt 0 6pt; }
h3 { font-size: 11.5pt; margin: 10pt 0 4pt; }
h4 { font-size: 11pt; margin: 8pt 0 3pt; }
p { margin: 0 0 6pt; text-indent: 1em; orphans: 2; widows: 2; }
li { margin: 2pt 0; }
blockquote { border-left: 2pt solid #777; margin: 8pt 0;
             padding: 4pt 10pt; background: #f5f5f5; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0 10pt;
        font-size: 9.5pt; line-height: 1.15; table-layout: auto; }
th, td { border-top: 0.5pt solid #777; border-bottom: 0.5pt solid #777;
         border-left: 0; border-right: 0; padding: 4pt;
         vertical-align: top; overflow-wrap: break-word; text-align: left; }
th { background: #f0f0f0; color: #111; text-align: left; }
thead { display: table-header-group; }
tr { page-break-inside: avoid; }
pre { background: #f5f5f5; border: 0.5pt solid #aaa; padding: 7pt;
      white-space: pre-wrap; font-family: 'Liberation Mono', monospace;
      font-size: 9pt; line-height: 1.15; }
code { font-family: 'Liberation Mono', monospace; font-size: 0.9em; }
a { color: #111; text-decoration: none; }
hr { border: 0; border-top: 0.7pt solid #777; margin: 12pt 0; }
.cover { min-height: 245mm; padding: 8mm 5mm 0; box-sizing: border-box;
         page-break-after: avoid; text-align: center; }
.cover p { text-indent: 0; }
.cover-head { border: 0; padding: 0; margin-bottom: 40pt; color: #111; }
.cover-head p { border: 0; text-decoration: none; }
.cover-head .course-code { font-family: sans-serif; font-size: 10pt;
                           font-weight: bold; letter-spacing: 1.5pt;
                           margin: 0 0 3pt; }
.cover-head .course-name { font-size: 15pt; font-weight: bold; margin: 0; }
.cover-main { margin: 0 0 27pt; }
.cover-main .eyebrow { font-family: sans-serif; font-size: 9pt;
                       font-weight: bold; letter-spacing: 1.2pt;
                       margin: 0 0 10pt; }
.cover h1 { font-size: 26pt; line-height: 1.12; margin: 0 auto 9pt;
            max-width: 155mm; text-align: center; }
.cover-main .subtitle { color: #444; font-size: 14pt; margin: 0; }
.cover-rule { width: 27mm; border-top: 2pt solid #222;
              margin: 16pt auto 0; }
.cover-details { width: 100%; margin: 0 0 22pt; text-align: left;
                 font-size: 10pt; table-layout: fixed; }
.cover-details th { width: 34mm; background: #f0f0f0; font-family: sans-serif;
                    font-size: 8pt; letter-spacing: 0.3pt;
                    text-transform: uppercase; }
.cover-details td { background: #fff; }
.cover-deliverables { border-top: 0.7pt solid #777; padding-top: 11pt;
                      color: #444; font-size: 9.5pt; text-align: left;
                      max-width: 120mm; margin-left: auto; margin-right: auto; }
.cover-deliverables strong { color: #111; }
.cover-footer { margin-top: 28pt; color: #555; font-size: 9pt;
                text-align: center; }
.references p { font-size: 10pt; line-height: 1.15; margin: 3pt 0;
                padding-left: 22pt; text-indent: -22pt; text-align: left; }
.matrix-b { font-size: 8.5pt; line-height: 1.08; }
.matrix-b th, .matrix-b td { padding: 3pt; }
.matrix-continuation { margin: 0 0 5pt; font-size: 10.5pt; }
.gap-synthesis { font-size: 9pt; line-height: 1.12; table-layout: fixed; }
.gap-synthesis th:nth-child(1), .gap-synthesis td:nth-child(1) { width: 22%; }
.gap-synthesis th:nth-child(2), .gap-synthesis td:nth-child(2) { width: 26%; }
.gap-synthesis th:nth-child(3), .gap-synthesis td:nth-child(3) { width: 26%; }
.gap-synthesis th:nth-child(4), .gap-synthesis td:nth-child(4) { width: 26%; }
.section { page-break-before: always; }
.page-break { page-break-before: always; break-before: page; margin: 0;
              padding: 0; height: 0; font-size: 0; }
.source-note { color: #444; font-size: 9pt; }
.phase1-diagram { margin: 8pt 0 12pt; page-break-inside: avoid; }
.diagram-label { margin: 6pt 0 2pt; color: #333; font: bold 9pt sans-serif;
                 text-indent: 0; }
.diagram-table { width: 100%; margin: 4pt 0; border-collapse: collapse;
                 table-layout: auto; font-size: 9pt; }
.diagram-table td { border: 0.7pt solid #666; padding: 5pt 4pt;
                    vertical-align: middle; text-align: center; }
.diagram-table .diagram-node { color: #111; background: #f7f7f7; }
.diagram-table td.diagram-arrow { width: 6%; padding: 2pt 1pt;
                                   border: 0; color: #222;
                                   font: bold 13pt sans-serif; }
.diagram-footnote { color: #444; font: 8pt sans-serif; margin: 5pt 0;
                    text-indent: 0; }
"""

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
    if '<section class="cover">' in html:
        if html.count('<section class="cover">') != 1 or html.count("</section>") != 1:
            raise ValueError("Expected one cover section")
        html = html.replace('<section class="cover">', '<div class="cover">', 1)
        html = html.replace("</section>", "</div>", 1)
    elif html.count('<div class="cover">') != 1:
        raise ValueError("Expected one cover section")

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
    page_break_headings = (
        "<h2>5. Research gap synthesis</h2>",
        "<h2>8. Methodology and Architecture Diagram</h2>",
    )
    for heading in page_break_headings:
        if html.count(heading) != 1:
            raise ValueError(f"Expected one report heading: {heading}")
        if '<p class="page-break">&nbsp;</p>' + heading not in html:
            html = html.replace(
                heading,
                '<p class="page-break">&nbsp;</p>' + heading,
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

    matrix_heading = "<h3>Matrix B — Methods, metrics, results, and gaps</h3>"
    continuation_heading = (
        '<h4 class="matrix-continuation">Matrix B — Methods, metrics, results, and gaps '
        "(continued)</h4>"
    )
    if html.count(matrix_heading) != 1:
        raise ValueError("Expected one Matrix B heading")
    matrix_start = html.index(matrix_heading) + len(matrix_heading)
    synthesis_heading = "<h2>5. Research gap synthesis</h2>"
    matrix_end = html.index(synthesis_heading, matrix_start)
    matrix_section = html[matrix_start:matrix_end]
    matrix_tables = list(re.finditer(r"<table(?: [^>]*)?>.*?</table>", matrix_section, re.DOTALL))
    if not matrix_tables:
        raise ValueError("Could not locate the Matrix B comparison table")
    table_head = re.search(r"<thead>.*?</thead>", matrix_tables[0].group(), re.DOTALL)
    if table_head is None:
        raise ValueError("Matrix B is missing its table header")
    rows = []
    for table_match in matrix_tables:
        table_body = re.search(r"<tbody>(.*?)</tbody>", table_match.group(), re.DOTALL)
        if table_body is None:
            raise ValueError("Matrix B is missing a table body")
        rows.extend(re.findall(r"<tr>.*?</tr>", table_body.group(1), re.DOTALL))
    if len(rows) != 10:
        raise ValueError(f"Expected ten Matrix B rows; found {len(rows)}")
    split_at = 6
    first_table = (
        '<table class="matrix-b">'
        + table_head.group()
        + "<tbody>"
        + "".join(rows[:split_at])
        + "</tbody></table>"
    )
    second_table = (
        '<table class="matrix-b">'
        + table_head.group()
        + "<tbody>"
        + "".join(rows[split_at:])
        + "</tbody></table>"
    )
    split_tables = (
        first_table
        + '<p class="page-break">&nbsp;</p>'
        + continuation_heading
        + second_table
    )
    matrix_section = (
        matrix_section[:matrix_tables[0].start()]
        + split_tables
        + matrix_section[matrix_tables[-1].end():]
    )
    html = html[:matrix_start] + matrix_section + html[matrix_end:]

    gap_heading = "<h2>5. Research gap synthesis</h2>"
    gap_continuation = (
        '<h4 class="matrix-continuation">Research-gap table (continued)</h4>'
    )
    gap_start = html.index(gap_heading) + len(gap_heading)
    next_section = "<h2>6. Final verification notes</h2>"
    gap_end = html.index(next_section, gap_start)
    gap_section = html[gap_start:gap_end]
    gap_tables = list(re.finditer(r"<table(?: [^>]*)?>.*?</table>", gap_section, re.DOTALL))
    if not gap_tables:
        raise ValueError("Could not locate the research-gap table")
    gap_head = re.search(r"<thead>.*?</thead>", gap_tables[0].group(), re.DOTALL)
    if gap_head is None:
        raise ValueError("Research-gap table is missing its header")
    gap_rows = []
    for gap_table_match in gap_tables:
        gap_body = re.search(
            r"<tbody>(.*?)</tbody>",
            gap_table_match.group(),
            re.DOTALL,
        )
        if gap_body is None:
            raise ValueError("Research-gap table is missing a body")
        gap_rows.extend(re.findall(r"<tr>.*?</tr>", gap_body.group(1), re.DOTALL))
    if len(gap_rows) != 3:
        raise ValueError(f"Expected three research-gap rows; found {len(gap_rows)}")
    first_gap_table = (
        '<table class="gap-synthesis">'
        + gap_head.group()
        + "<tbody>"
        + "".join(gap_rows[:2])
        + "</tbody></table>"
    )
    last_gap_table = (
        '<table class="gap-synthesis">'
        + gap_head.group()
        + "<tbody>"
        + gap_rows[2]
        + "</tbody></table>"
    )
    split_gap_tables = (
        first_gap_table
        + '<p class="page-break">&nbsp;</p>'
        + gap_continuation
        + last_gap_table
    )
    gap_section = (
        gap_section[:gap_tables[0].start()]
        + split_gap_tables
        + gap_section[gap_tables[-1].end():]
    )
    html = html[:gap_start] + gap_section + html[gap_end:]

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

    html, note_count = re.subn(
        r'<div class="phase1-update-note">.*?</div>',
        "",
        html,
        count=1,
        flags=re.DOTALL,
    )
    if note_count > 1:
        raise ValueError("Expected at most one repository update note")

    html, style_count = re.subn(
        r"<style>.*?</style>",
        "<style>" + REPORT_STYLE + "</style>",
        html,
        count=1,
        flags=re.DOTALL,
    )
    if style_count != 1:
        raise ValueError("Expected one report stylesheet to replace")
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
