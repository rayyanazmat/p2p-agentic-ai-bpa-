# Post-submission Phase 1 revision

This directory contains a **post-submission improvement copy**, not the file submitted through the course portal. The original submitted report and source remain unchanged in the parent directory.

The revision addresses several proposal-quality issues:

- The architecture and baseline flows are rendered as printable, labeled flow diagrams rather than printed Mermaid source.
- Work division is mapped to the sole member listed on the submitted cover. This assumes that the submitted author list is complete; revise the assignments if the official roster differs.
- The base-paper component comparison is specified as a measured, component-level study rather than an optional task.
- Hypotheses distinguish attempted policy-violating actions from unsafe mutations blocked by simulator-side guards, avoiding attribution of the simulator's invariant to the agent.

The report's research claims and results have not been independently revalidated in this revision. It continues to disclose that the BPI-derived transaction fields and some labels are proxies, that the existing case manifest was used in smoke runs, and that independent label review and a fresh confirmatory split remain future checks.

## Rebuild

From the repository root, with LibreOffice installed:

```bash
.venv/bin/python phase1/revision/build_revised_report.py
```

The script reads the archived Phase 1 HTML and writes a clearly labeled HTML/PDF pair here. It does not overwrite the original submission files.
