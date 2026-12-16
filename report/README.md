# Final technical report

[Compiled PDF](output/NeuroEdge_SoC_Final_Report.pdf) · [Overleaf ZIP](output/NeuroEdge_SoC_Overleaf.zip) · [Submission hardware and live demo](../submission/README.md)

Upload the ZIP as a new Overleaf project and compile main.tex with pdfLaTeX. For a local build install IEEEtran, its BibTeX style, and TikZ; run pdflatex main, bibtex main, then pdflatex main twice. Figures are prebuilt.

From this directory, run `python3 scripts/analyze.py` with NumPy and Matplotlib installed. It reads the four archived UART captures, checks timing accounting and annotation counts, regenerates the metric CSVs, the performance table and four figures. Architecture drawings are TikZ in main.tex. The evidence manifest, rubric coverage, technical defense notes and author checklist are in analysis/.
