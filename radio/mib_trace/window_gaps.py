"""Attribute missed confirmations without inferring the physical cause."""
from collections import Counter
from audit_track import read,NA

for batch in ("window_a.json","window_b.json"):
    for i,group,rows,m in read(batch):
        if group!="strict":
            print(batch,i,group)
            continue
        for side,bit in (("raw",4),("norm",8)):
            reasons=[]
            for row in rows:
                p=row[side+"_pred"]
                if not row["cap"]: reason="missing"
                elif p==NA: reason="unseeded"
                elif not 0<=p<=640: reason="outside"
                elif row["error"]&bit: reason="error"
                elif not row["valid"]&bit: reason="invalid"
                elif not row["confirmed"]&bit: reason="unconfirmed"
                else: reason="confirmed"
                reasons.append(reason)
            print(batch,i,side,rows[0]["peak_start"],rows[-1][side+"_pred"],reasons[-1],
                  round(rows[-1]["elapsed"]/240e6,3),dict(Counter(reasons)))
