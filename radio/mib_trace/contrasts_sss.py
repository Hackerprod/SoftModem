"""Session-level counts and matched contrasts on the same SSS symbols."""
from statistics import mean,median
from collections import Counter
from audit_sss import sessions,outcome,sys

def usable(r,arms):
    return r["eq"] and all(outcome(r,p) not in ("miss","pss","invalid") for p in arms)

def hit(r,p):
    return int(outcome(r,p)=="accept")

def effect(rows,p,q):
    return [sum(hit(r,p) for r in rows),sum(hit(r,q) for r in rows),
            sum(hit(r,q)>hit(r,p) for r in rows),sum(hit(r,q)<hit(r,p) for r in rows)]

def table(data):
    for f,i,g,rows,m in data:
        gaps=[v["frame"]-u["frame"] for u,v in zip(rows,rows[1:])]
        counts=Counter(outcome(r,"a") for r in rows)
        pairs=[r for r in rows if usable(r,"an")]
        a,n,w,l=effect(pairs,"a","n")
        fields=[f[:-5],i,g,m["bursts"],len(rows),median(gaps) if gaps else "-",
                *(counts[k] for k in ("miss","pss","invalid","low","margin","both","different","accept")),
                len(pairs),n,w,l,sum(bool(r["valid"]&128) for r in rows),m["errors"]+m["decode_errors"]]
        print("|"+"|".join(map(str,fields))+"|")

def summary(rows):
    pairs=[r for r in rows if usable(r,"anpt")]
    print("slots",len(rows),"matched",len(pairs),"a/n",effect(pairs,"a","n"),"a/t",effect(pairs,"a","t"))
    print("original outcomes by expected rank",dict(Counter((outcome(r,"a"),r["a_rank"]) for r in pairs)))
    print("recovered by condition",dict(Counter(outcome(r,"a") for r in pairs if hit(r,"n")>hit(r,"a"))))
    print("permuted passed both",sum(r["p_flags"]&3==3 for r in pairs))
    for b in (128,2):
        valid=[r for r in pairs if r["valid"]&b]
        print("MIB",b,len(valid),effect(valid,"a","n"),"confirmed",sum(bool(r["confirmed"]&b) for r in valid))
    x=[r for r in pairs if "dcfo" in r and usable(r,"anptubcde")]
    if not x: return
    print("factorial",len(x),"dt0",sum(not r["dt"] for r in x),"df0",sum(not r["dcfo"] for r in x))
    print("absolute median dt, delta Hz",median(abs(r["dt"]) for r in x),median(abs(r["dcfo"]) for r in x)/1000)
    for k in ("ab","nc","td","ue","at","nu","bd","ce","an","bc","tu","de"):
        print(k,effect(x,*k))
    for k in ("abtd","ncue"):
        a,b,t,d=k
        diff=lambda fn:mean(fn(r,d)-fn(r,t)-fn(r,b)+fn(r,a) for r in x)
        print("interaction",k,diff(hit),diff(lambda r,p:r[p+"_exp"])/1e6)
    print("rivals",dict(Counter(r["a_rival"] for r in x if not r["a_flags"]&2)))

if __name__=="__main__":
    if not __debug__: raise RuntimeError("Assertions required")
    data=list(sessions(sys.argv[1:]))
    table(data)
    for kind in ("strict","weak","all"):
        print(kind)
        summary([r for _,_,g,rows,_ in data if kind=="all" or g==kind for r in rows])
