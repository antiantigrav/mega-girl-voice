#!/usr/bin/env python3
"""Seed-pack a file: full copy cut into 524,288 B pieces at computed
g/<x>/<y>/<z> addresses, sha256 pin per piece and per whole.
Expand runs back under the gate: every piece pin checked at its
address, whole pin compared — MATCH or the mismatch is named.
Terrell Sessions / Digital Ink seed format. Stdlib only."""
import hashlib, json, sys, time
from pathlib import Path
PIECE = 524_288
def address_for(n): return f"g/{n%256}/{(n//256)%256}/{n//65536}"
def pin(b): return hashlib.sha256(b).hexdigest()
def pack(src, outdir):
    t=time.perf_counter(); data=Path(src).read_bytes(); out=Path(outdir)
    chunks=[data[i:i+PIECE] for i in range(0,len(data),PIECE)] or [b""]
    pieces=[]
    for n,c in enumerate(chunks):
        a=address_for(n); p=out/a; p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(c); pieces.append({"n":n,"address":a,"pin":pin(c),"size":len(c)})
    m={"source":Path(src).name,"bytes":len(data),"piece_size":PIECE,
       "pieces":pieces,"whole_pin":pin(data)}
    (out/"manifest.json").write_text(json.dumps(m,indent=2))
    return m, time.perf_counter()-t
def expand(outdir, dest):
    t=time.perf_counter(); out=Path(outdir)
    m=json.loads((out/"manifest.json").read_text()); parts=[]
    for piece in m["pieces"]:
        data=(out/piece["address"]).read_bytes()
        assert pin(data)==piece["pin"], f"piece pin mismatch at {piece['address']}"
        assert len(data)==piece["size"]
        parts.append(data)
    whole=b"".join(parts)
    assert pin(whole)==m["whole_pin"], "whole pin mismatch"
    Path(dest).write_bytes(whole)
    return m, time.perf_counter()-t
if __name__=="__main__":
    if sys.argv[1]=="pack":
        m,dt=pack(sys.argv[2],sys.argv[3])
        print(json.dumps({**{k:m[k] for k in ("source","bytes","whole_pin")},
              "pieces":len(m["pieces"]),"pack_s":round(dt,6)}))
    else:
        m,dt=expand(sys.argv[2],sys.argv[3])
        print(json.dumps({"run_back":"MATCH","bytes":m["bytes"],
              "whole_pin":m["whole_pin"],"expand_s":round(dt,6)}))
