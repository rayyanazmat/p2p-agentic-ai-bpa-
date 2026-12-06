# Phase 2 paper package

This directory contains the LaTeX paper source, bibliography, the current compiled paper PDF, and a source ZIP that matches `paper.tex` and `references.bib`.

## Files and status

- `paper.tex` — current two-column paper source.
- `references.bib` — bibliography used by the paper source.
- `Phase2_AI4015_P220507_Paper_source.zip` — source bundle containing the current paper and bibliography.
- `paper.pdf` — current 8-page IEEE conference-format PDF compiled from the source in this directory.
- `Phase2_AI4015_P220507_Paper.pdf` — target-named copy of the current compiled paper for course upload.

The Turnitin similarity and AI-writing reports are not present in this workspace. The course submission is external to this repository; this directory does not establish which files were uploaded.

## Rebuild

With a LaTeX installation that includes `IEEEtran`, TikZ, and the listed packages, run:

```bash
pdflatex -interaction=nonstopmode paper.tex
bibtex paper
pdflatex -interaction=nonstopmode paper.tex
pdflatex -interaction=nonstopmode paper.tex
cp paper.pdf Phase2_AI4015_P220507_Paper.pdf
```

When archiving the final attachments here, use the assignment names:

- `Phase2_AI4015_P220507_Paper.pdf`
- `Phase2_AI4015_P220507_Similarity.pdf`
- `Phase2_AI4015_P220507_AIReport.pdf`
