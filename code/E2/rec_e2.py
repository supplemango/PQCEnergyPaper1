import csv,json,re,sys
f,sess=sys.argv[1],sys.argv[2]
rows=[r for r in csv.DictReader(open(f)) if sess in r["Experiment_ID"]]
rows.sort(key=lambda r:r["Timestamp"])
def slot(r):
    m=re.search(r"-(\d{4})-(LIVE|NULL)_",r["Experiment_ID"]); return str(int(m.group(1))) if m else "?"
T=[[r["Experiment"]+r["SubExp"],slot(r),r["Platform"],r["Algorithm"],r["Role"],r["Iterations"],r["TotalJoules"],r["DurationSeconds"],r["Status"],r["Flags"],r["Experiment_ID"]] for r in rows]
H=["Exp","#","Platform","Algorithm","Role","Keys","Joules","Seconds","Status","Flags","File"]
W=[max(len(H[i]),*(len(t[i]) for t in T)) for i in range(11)]
ln=lambda v:"  ".join((x.rjust(W[i]) if i in(1,5,6,7) else x.ljust(W[i])) for i,x in enumerate(v)).rstrip()
print("Session "+sess); print(ln(H)); live={}
for r,t in zip(rows,T):
    print(ln(t))
    try: pid=json.loads(r["Extra"]).get("pair_id_EX")
    except Exception: pid=None
    if r["Role"]=="LIVE": live[pid]=r
    elif r["Role"]=="NULL" and pid in live:
        L=live[pid]; dj=float(L["TotalJoules"])-float(r["TotalJoules"]); n=float(r["Iterations"]); s=float(r["DurationSeconds"])
        print(" "*(sum(W[:4])+8)+"delta %.1f J   %.4g J/key   %.2f W"%(dj,dj/n,dj/s))
