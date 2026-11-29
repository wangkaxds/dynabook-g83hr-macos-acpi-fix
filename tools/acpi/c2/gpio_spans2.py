import glob, os
D="<HOME>/Documents/Hackintosh-Diagnostics/Captures/SysReport-20261127-0451/ACPI"
for f in sorted(glob.glob(os.path.join(D,"*.aml"))):
    b=open(f,"rb").read()
    spans=[]
    for off in range(36,len(b)-3):
        tag=b[off]
        if tag not in (0x8c,0x8e): continue
        length=b[off+1]|((b[off+2]&0x0f)<<8)
        if not (20<=length<=300) or off+length>len(b): continue
        if b[off+3]!=1: continue
        spans.append((off,length,tag))
    if not spans: continue
    print(f"=== {os.path.basename(f)}: {len(spans)} GPIO descriptors (8C/8E) ===")
    for off,length,tag in spans:
        seg=b[off:off+length]
        inner=[]
        for pat,name in ((b"\x44\x01","0144_LE"),(b"\x04\x0e","0E04"),(b"\x01\x00\x44\x01","count1_pin324")):
            i=seg.find(pat)
            while i>=0:
                inner.append(f"{name}@{i}"); i=seg.find(pat,i+1)
        print(f"  @0x{off:05X} {'GpioIo ' if tag==0x8c else 'GpioInt'} len={length}"+(" INNER:"+",".join(inner) if inner else ""))
