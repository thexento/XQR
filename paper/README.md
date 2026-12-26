# XQR Paper (`paper/`)

Publication-ready LaTeX manuscript and compiled PDF summarizing the XQR research study (`v0.9.2`).

- **`xqr_paper.tex`** — two-column academic paper pulling verified figures directly from `../benchmarks/graphs/` and exact numbers from `../benchmarks/results/all_results.json`.
- **`references.bib`** — verified real standards and papers only (zero fabricated DOIs or citations).
- **`xqr_paper.pdf`** — compiled PDF (`pdflatex` + `bibtex`).

## Rebuild PDF

```bash
cd paper
pdflatex -interaction=nonstopmode xqr_paper.tex
bibtex xqr_paper
pdflatex -interaction=nonstopmode xqr_paper.tex
pdflatex -interaction=nonstopmode xqr_paper.tex
```

## Pre-Submission Checklist (for the author)

1. Replace `[Your Full Name]` and `[your.email@example.com]` in `xqr_paper.tex` (and optionally update `CITATION.cff`).
2. Review and update the **Disclosure of AI Assistance** section according to your target venue's policy.
3. Verify the scope stays explicitly stated as **smartphone screen-to-camera** (do not claim printed-paper or iOS validation).
4. Create a **GitHub Release for `v0.9.2`** and connect it to **Zenodo** (free) to mint a permanent citable DOI.
5. Submit to a free, reputable venue (e.g., arXiv `cs.CV`/`cs.MM`, TechRxiv, OSF Preprints, or a university/diamond open-access journal — avoid paid predatory journals).
