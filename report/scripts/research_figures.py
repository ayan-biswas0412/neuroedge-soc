"""Generate vector figures using UART-derived CSVs and the documented RTL schedule."""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

root = Path(__file__).resolve().parents[1]
plt.rcParams.update({"font.size":9, "pdf.fonttype":42})
ink, cpu, engine, memory = "#183044","#dce6eb","#b8e0d5","#f6dfae"

def diagram(name, nodes, edges):
    fig, ax = plt.subplots(figsize=(6,3.0))
    ax.set(xlim=(-.1,1.1),ylim=(-.1,1.1))
    ax.axis("off")
    artists = {}
    for label,(x,y,color) in nodes.items():
        artists[label]=ax.text(x,y,label,ha="center",va="center",color=ink,
                              bbox=dict(boxstyle="round,pad=.35",fc=color,ec=ink,lw=.8))
    fig.canvas.draw()
    for a,b in edges:
        ax.annotate("",xy=nodes[b][:2],xytext=nodes[a][:2],
                    arrowprops=dict(arrowstyle="->",color=ink,patchA=artists[a].get_bbox_patch(),
                                    patchB=artists[b].get_bbox_patch(),shrinkA=2,shrinkB=2))
    save(fig,name)

def save(fig,name):
    fig.tight_layout()
    fig.savefig(root/"figures"/(name+".pdf"),bbox_inches="tight")
    plt.close(fig)

diagram("workload_mapping",{"18 EEG channels\n256 samples/s":(.1,.85,cpu),"Filter + history":(.5,.85,cpu),
 "Spectral projections":(.88,.85,engine),"Log-power tensor":(.88,.45,memory),"CNN dot products":(.5,.45,engine),
 "Classifier + vote":(.1,.45,cpu),"Shared primitive     y = W x":(.68,.05,engine)},
 [("18 EEG channels\n256 samples/s","Filter + history"),("Filter + history","Spectral projections"),
 ("Spectral projections","Log-power tensor"),("Log-power tensor","CNN dot products"),("CNN dot products","Classifier + vote"),
 ("CNN dot products","Shared primitive     y = W x")])
diagram("soc_architecture",{"MicroBlaze + FPU":(.2,.55,cpu),"AXI SmartConnect":(.62,.55,cpu),
 "Local LMB BRAM":(.2,.92,memory),"MIG / DDR replay":(.64,.92,memory),
 "AXI4-Lite SCE":(.94,.55,engine),"UARTLite":(.62,.14,cpu),"USB capture":(.2,.14,cpu)},
 [("MicroBlaze + FPU","Local LMB BRAM"),("MicroBlaze + FPU","AXI SmartConnect"),("AXI SmartConnect","MIG / DDR replay"),("AXI SmartConnect","AXI4-Lite SCE"),("AXI SmartConnect","UARTLite"),("UARTLite","USB capture")])
diagram("shared_datapath",{"Sample RAM\n1 word/tap":(.16,.91,memory),"CNN / DFT banks\n16 weights/tap":(.77,.91,memory),
 "Broadcast × 16 signed multipliers":(.48,.62,engine),"16 lane accumulators":(.48,.37,engine),
 "C1/C2: wide sums":(.18,.05,cpu),"C3: pair → power → Q12 log":(.8,.05,engine)},
 [("Sample RAM\n1 word/tap","Broadcast × 16 signed multipliers"),("CNN / DFT banks\n16 weights/tap","Broadcast × 16 signed multipliers"),("Broadcast × 16 signed multipliers","16 lane accumulators"),("16 lane accumulators","C1/C2: wide sums"),("16 lane accumulators","C3: pair → power → Q12 log")])
fig,ax=plt.subplots(figsize=(5.4,2.5))
idx=np.arange(3)
for delta,mode,vals,col in [(-.18,"C2",[6144,6912,1728],"#436882"),(.18,"C3 steady",[0,2304,432],"#23735e")]:
 bars=ax.bar(idx+delta,vals,.36,label=mode,color=col);ax.bar_label(bars,fontsize=8)
ax.set_xticks(idx,["Coefficient writes","Sample writes","Result reads"]);ax.set_ylabel("Words per spectral frame");ax.set_ylim(0,9000);ax.legend(ncol=2)
save(fig,"communication_optimization")
rows=list(csv.DictReader((root/"data/verified_metrics.csv").open()))[-4:]
fig,(a,b)=plt.subplots(1,2,figsize=(7,2.6),gridspec_kw={"width_ratios":[2,1]})
left=np.zeros(4)
for key,title,col in [("other_ms","Residual","#7b8d9a"),("transfer_ms","Stage","#dfaa49"),("readback_ms","Read","#8a6f97"),("busy_ms","Busy","#267760")]:
 v=np.array([float(r[key]) for r in rows]);a.barh(range(4),v,left=left,label=title,color=col);left+=v
a.set_yticks(range(4),[r["mode"] for r in rows]);a.set_xlabel("Component medians (ms)");a.legend(fontsize=7,ncol=2)
b.bar(range(4),[float(r["busy_ms"]) for r in rows],color="#267760");b.set_xticks(range(4),[r["mode"] for r in rows]);b.set_ylabel("Engine busy (ms)")
save(fig,"performance_analysis")
fig,(a,b)=plt.subplots(1,2,figsize=(7,2.7))
a.plot([5758,2244],[9,17],"o--",color="#267760");a.annotate("Early core",(5758,9),xytext=(-55,7),textcoords="offset points");a.annotate("Registered RAM",(2244,17),xytext=(5,-12),textcoords="offset points");a.set(xlabel="Core LUTs",ylabel="Core BRAM tiles",ylim=(7,19))
q=list(csv.DictReader((root/"data/quality.csv").open()))[::4]
b.bar(range(4),[int(r["tp"])+int(r["tn"]) for r in q],label="Correct",color="#436882");b.bar(range(4),[int(r["fp"])+int(r["fn"]) for r in q],bottom=[int(r["tp"])+int(r["tn"]) for r in q],label="Errors",color="#dfaa49");b.set_xticks(range(4),[r["record"][-2:] for r in q]);b.set(xlabel="chb01 record",ylabel="Decisions",ylim=(0,34));b.legend(fontsize=7,ncol=2)
save(fig,"resource_tradeoffs")
