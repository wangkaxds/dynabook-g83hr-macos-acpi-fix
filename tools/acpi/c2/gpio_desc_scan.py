import glob, os, struct

D="<HOME>/Documents/Hackintosh-Diagnostics/Captures/SysReport-20261127-0451/ACPI"

def parse_gpio(buf, off):
    tag = buf[off]
    if tag not in (0x8C, 0x8D): return None
    if off+3 > len(buf): return None
    length = buf[off+1] | ((buf[off+2] & 0x0F) << 8)
    if length < 20 or off+length > len(buf): return None
    rev = buf[off+3]
    if rev != 1: return None
    genflags = buf[off+4]
    pinconfig = buf[off+5]
    drive = struct.unpack_from("<H", buf, off+6)[0]
    debounce = struct.unpack_from("<H", buf, off+8)[0]
    pintab = struct.unpack_from("<H", buf, off+10)[0]
    srcidx = buf[off+12]
    srclabel = struct.unpack_from("<H", buf, off+14)[0]
    vendoff = struct.unpack_from("<H", buf, off+16)[0]
    vendlen = struct.unpack_from("<H", buf, off+18)[0]
    if pintab < 20 or pintab+2 > length: return None
    cnt = struct.unpack_from("<H", buf, off+pintab)[0]
    if cnt > 512: return None
    if pintab+2+2*cnt > length: return None
    pins = list(struct.unpack_from("<%dH"%cnt, buf, off+pintab+2)) if cnt else []
    return dict(tag=("GpioIo" if tag==0x8C else "GpioInt"), length=length,
                rev=rev, genflags=genflags, pinconfig=pinconfig, drive=drive,
                debounce=debounce, pintab=pintab, srcidx=srcidx, srclabel=srclabel,
                vendoff=vendoff, vendlen=vendlen, count=cnt, pins=pins)

for f in sorted(glob.glob(os.path.join(D,"*.aml"))):
    b=open(f,"rb").read()
    found=[]
    for off in range(36, len(b)-3):
        r=parse_gpio(b,off)
        if r: found.append((off,r))
    if not found: continue
    print(f"=== {os.path.basename(f)}: {len(found)} GPIO descriptors ===")
    for off,r in found:
        flags=r['genflags']
        if r['tag']=="GpioInt":
            edge=(flags>>0)&1; low=(flags>>1)&1; share=(flags>>2)&3
            decode=f"edge={edge} activeLow={low} share={share}"
        else:
            decode=f"restriction={flags&3} share={(flags>>2)&3}"
        print(f"  @0x{off:05X} {r['tag']} len={r['length']} flags=0x{flags:02X}({decode}) pincfg=0x{r['pinconfig']:02X} pins({r['count']})={r['pins']}")
