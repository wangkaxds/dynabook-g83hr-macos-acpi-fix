import glob, os, struct
D="<HOME>/Documents/Hackintosh-Diagnostics/Captures/SysReport-20261127-0451/ACPI"
for f in sorted(glob.glob(os.path.join(D,"*.aml"))):
    b=open(f,"rb").read()
    spans=[]
    for off in range(36,len(b)-3):
        if b[off] not in (0x8c,0x8d): continue
        length=b[off+1]|((b[off+2]&0x0f)<<8)
        if not (20<=length<=300) or off+length>len(b): continue
        if b[off+3]!=1: continue
        spans.append((off,length,b[off]))
    if not spans: continue
    print(f"=== {os.path.basename(f)}: {len(spans)} descriptors ===")
    for off,length,tag in spans:
        seg=b[off:off+length]
        # find 44 01 and 04 0e inside
        hits=[]
        for p in (b"\x44\x01", b"\x04\x0e"):
            i=seg.find(p)
            while i>=0:
                hits.append((p.hex(),i)); i=seg.find(p,i+1)
        print(f"  @0x{off:05X} {'GpioIo' if tag==0x8c else 'GpioInt'} len={length} span=0x{off:X}-0x{off+length:X}"+(f" INNER={hits}" if hits else ""))
