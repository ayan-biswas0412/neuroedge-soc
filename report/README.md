# NeuroEdge research manuscript

[Research PDF](output/NeuroEdge_Research_Paper.pdf) · [Upload to Overleaf](output/NeuroEdge_Overleaf.zip) · [Architecture diagrams](figures/) · [FPGA archive and demo](../submission/README.md)

From this directory run the following with Python, NumPy and Matplotlib. The first command verifies all four records; the second generates the research figures.

~~~sh
python3 scripts/analyze.py
python3 scripts/research_figures.py
~~~

The diagrams encode the verified RTL schedule and system topology. Measured plots read the generated CSVs. All figure assets for compilation are included in the ZIP. Compile main.tex with pdfLaTeX, BibTeX and two further pdfLaTeX passes using standard IEEEtran. The previous course manuscript and its matching source remain in output/.
