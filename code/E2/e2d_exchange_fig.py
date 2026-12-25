#!/usr/bin/env python3
"""Experiment 3 (key establishment): complete-exchange energy figure.
Usage: python3 e2d_exchange_fig.py [yellow|grey|tint|none]   -> e2d_exchange_<mode>.png and .pdf
Top panel: energy per 1M complete exchanges (J, log axis), one marker per board.
Bottom panel: share of each exchange by operation, five thin bars per column (same board order as the markers).
Data are typed in below (J per 1M operations, pooled values from e2d_compare.py v20261211.2300b, run of 12 Dec 2026
with the RISC-V key-generation top-up session 20261212-182345-DUT-RISCV-E2B):
  kg  = key generation   (tab:e2b_main)
  dv  = derivation       (tab:e2d_main, classical only)
  en / de = encapsulation / decapsulation (tab:e2d_main)
Complete exchange: ECDH = 2 x (keygen + derive); KEM and hybrid = keygen + decaps + encaps.
Board order everywhere: Pi 5, Pi-CM5, RISC-V, N97 PC, Mac mini M4. Palette and markers as in e2_figs.py.
"""
import sys, matplotlib; matplotlib.use("Agg")
MODE = sys.argv[1] if len(sys.argv) > 1 else "yellow"   # yellow (hybrid band, top panel only) | grey | tint | none
import matplotlib.pyplot as plt, matplotlib.patches as mp
from matplotlib.ticker import NullFormatter
B=["Pi 5","Pi-CM5","RISC-V","N97 PC","Mac mini M4"]
bc=["#000000","#0072B2","#CC79A7","#009E73","#D55E00"]; mk=["o","s","v","^","D"]
kg={"X25519":[41.9,37.4,101,161,120],"P-256":[37.3,34.3,1854.2,123,81.9],"P-384":[1590,1500,3690,4100,3090],"P-521":[4030,3650,4987.8,9490,7320],
"X448":[393,362,561,1180,158],"ML-KEM-512":[36.4,33.1,105,145,96.8],"ML-KEM-768":[52.9,47.8,163,207,145],"ML-KEM-1024":[75.2,68.0,237,304,208],
"X25519MLKEM768":[92.0,83.1,277,362,269],"SecP256r1MLKEM768":[93.3,84.5,2030,323,228],"X448MLKEM1024":[474,425,785,1480,364],"SecP384r1MLKEM1024":[1670,1520,3990,4410,3300]}
dv={"X25519":[86.2,78.7,122,236,131],"P-256":[98.3,89.1,1830,359,225],"P-384":[1610,1420,3530,4040,3040],"X448":[370,331,539,1270,548],"P-521":[4030,3600,4920,9400,7180]}
en={"ML-KEM-512":[27.5,24.5,90.9,102,64.1],"ML-KEM-768":[34.6,31.4,118,126,85.6],"ML-KEM-1024":[44.2,39.7,156,159,114],
"X25519MLKEM768":[160,142,329,501,340],"SecP256r1MLKEM768":[170,155,3790,592,407],"X448MLKEM1024":[826,729,1180,2580,819],"SecP384r1MLKEM1024":[3280,2960,7600,8240,6260]}
de={"ML-KEM-512":[37.4,33.4,125,143,90.5],"ML-KEM-768":[49.7,43.7,175,182,123],"ML-KEM-1024":[63.3,57.3,217,233,165],
"X25519MLKEM768":[135,123,291,417,257],"SecP256r1MLKEM768":[153,138,2070,558,372],"X448MLKEM1024":[435,382,753,1490,714],"SecP384r1MLKEM1024":[6000*0+1680,1520,3870,4280,3240]}
groups=[["ML-KEM-512"],["X25519","X25519MLKEM768","ML-KEM-768","SecP256r1MLKEM768","P-256"],["X448","X448MLKEM1024","ML-KEM-1024","SecP384r1MLKEM1024","P-384"],["P-521"]]
hyb={"X25519MLKEM768","SecP256r1MLKEM768","X448MLKEM1024","SecP384r1MLKEM1024"}
C={"kg":"#4D4D4D","dv":"#BDBDBD","dc":"#56B4E9","en":"#F0E442"}
def parts(c,j):
    if c in dv: return [("kg",2*kg[c][j]),("dv",2*dv[c][j])]
    return [("kg",kg[c][j]),("dc",de[c][j]),("en",en[c][j])]
tot=lambda c,j: sum(v for _,v in parts(c,j))
fig,(a1,ax)=plt.subplots(2,1,figsize=(7.2,8.8),sharex=True,gridspec_kw={"height_ratios":[1,1.0],"hspace":0.04})
x=0;pos=[];names=[];divs=[]
for gi,g in enumerate(groups):
    if gi: x+=0.5; divs.append(x-0.75)
    for c in g: pos.append(x);names.append(c);x+=1.0
LABMAP={"X25519MLKEM768":"X25519\nMLKEM768","SecP256r1MLKEM768":"SecP256r1\nMLKEM768","X448MLKEM1024":"X448\nMLKEM1024","SecP384r1MLKEM1024":"SecP384r1\nMLKEM1024"}
lab=lambda c: LABMAP.get(c,c)
W=0.18
for xp,c in zip(pos,names):
    for a in (a1,):
        if MODE=="grey" and c in hyb: a.axvspan(xp-0.5,xp+0.5,color="0.94",zorder=0,lw=0)
        if MODE=="yellow" and c in hyb: a.axvspan(xp-0.5,xp+0.5,color="#f8e08e",zorder=0,lw=0)
        if MODE=="tint":
            fam="Hybrid" if c in hyb else ("PQC" if c.startswith("ML-KEM") else "Classical")
            a.axvspan(xp-0.5,xp+0.5,color={"Classical":"#f9dde6","PQC":"#dde9f7","Hybrid":"#f8e08e"}[fam],zorder=0,lw=0)
    for j in range(5):
        xo=xp+(j-2)*W
        a1.plot(xo,tot(c,j),mk[j],color=bc[j],ms=4.8,mec="white",mew=0.4,zorder=3,label=B[j] if c==names[0] else None)
        b=0;t=tot(c,j)
        for k,v in parts(c,j):
            h=100*v/t; ax.bar(xo,h,W*0.95,bottom=b,color=C[k],edgecolor="white",lw=0.3,zorder=2); b+=h
        ax.plot(xo,-4.5,mk[j],color=bc[j],ms=3,clip_on=False,zorder=3)
for a in (a1,ax):
    for d in divs: a.axvline(d,color="0.55",lw=0.7,ls=":")
    for s in ["top","right"]: a.spines[s].set_visible(False)
allt=[tot(c,j) for c in names for j in range(5)]
a1.set_yscale("log"); a1.set_ylim(50,1.25*max(allt)); a1.set_yticks([100,1000,10000]); a1.set_yticklabels(["10$^2$","10$^3$","10$^4$"],fontsize=8)
a1.yaxis.set_minor_formatter(NullFormatter()); a1.grid(axis="y",color="0.9",lw=0.5,zorder=0); a1.set_axisbelow(True)
a1.set_ylabel("Energy per 1M exchanges (J)",fontsize=8.5)
a1.legend(ncol=5,fontsize=7.5,frameon=False,loc="lower center",bbox_to_anchor=(0.5,1.0),handletextpad=0.2,columnspacing=1)
ax.set_ylim(0,100); ax.set_yticks([0,25,50,75,100]); ax.set_yticklabels(["0","25","50","75","100 %"],fontsize=8)
ax.set_ylabel("Share of the exchange's energy",fontsize=8.5)
ax.set_xticks(pos); ax.set_xticklabels([lab(c) for c in names],fontsize=7,rotation=55,ha="right",va="top",rotation_mode="anchor"); ax.tick_params(axis="x",pad=14); ax.set_xlim(-0.7,x-0.3)
h=[mp.Patch(color=C["kg"],label="Key generation"),mp.Patch(color=C["dv"],label="Derivation"),mp.Patch(color=C["dc"],label="Decapsulation"),mp.Patch(color=C["en"],label="Encapsulation")]
ax.legend(handles=h,ncol=4,fontsize=7.5,frameon=False,loc="upper center",bbox_to_anchor=(0.5,-0.255),handletextpad=0.4,columnspacing=1.2)
fig.align_ylabels([a1,ax])
fig.savefig("e2d_exchange_%s.png"%MODE,dpi=160,bbox_inches="tight"); fig.savefig("e2d_exchange_%s.pdf"%MODE,bbox_inches="tight")
