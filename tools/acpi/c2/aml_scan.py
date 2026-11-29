import glob, os, struct, json
D="<HOME>/Documents/Hackintosh-Diagnostics/Captures/SysReport-20261127-0451/ACPI"
pats = {
 "DW_090E0004": bytes.fromhex("04000e09"),
 "DW_000E0004": bytes.fromhex("04000e00"),
 "DW_00000E04": bytes.fromhex("040e0000"),
 "W_0E04":      bytes.fromhex("040e"),
 "W_0144":      bytes.fromhex("4401"),
 "DW_00000144": bytes.fromhex("44010000"),
 "DWOP_090E0004": bytes.fromhex("0c04000e09"),
 "DWOP_000E0004": bytes.fromhex("0c04000e00"),
 "WWOP_0E04":   bytes.fromhex("0b040e"),
}
files=sorted(glob.glob(os.path.join(D,"*.aml")))
res={}
for f in files:
    b=open(f,"rb").read()
    sig=b[:4].decode("latin1",errors="replace")
    out={}
    for name,p in pats.items():
        offs=[]; i=b.find(p)
        while i!=-1 and len(offs)<50:
            offs.append(i); i=b.find(p,i+1)
        if offs: out[name]=offs
    res[os.path.basename(f)]={"sig":sig,"size":len(b),"hits":out}
    if out:
        print(f"{os.path.basename(f):12s} sig={sig} size={len(b)}")
        for k,v in out.items():
            print(f"   {k}: {len(v)} hit(s) at {[hex(x) for x in v[:12]]}")
json.dump(res,open("aml_scan.json","w"),indent=1)
print("--- summary: files with any hit ---")
print([k for k,v in res.items() if v["hits"]])
