import re, json
P="<HOME>/Documents/Hackintosh-Diagnostics/Captures/SysReport-20261127-0451/ACPI/DSDT.dsl"
lines=open(P,encoding="utf-8",errors="replace").read().splitlines()
# find Field (GNVS
start=None
for i,l in enumerate(lines):
    if re.search(r"Field \(GNVS",l):
        start=i; break
print("Field GNVS starts line",start+1,lines[start].strip())
# collect until matching closing brace
depth=0; body=[]; started=False
for i in range(start,len(lines)):
    l=lines[i]
    for ch in l:
        if ch=='{': depth+=1; started=True
        elif ch=='}': depth-=1
    if i>start: body.append(l)
    if started and depth==0:
        end=i; break
print("ends line",end+1)
off=0; names={}
for l in body:
    s=l.strip()
    m=re.match(r"Offset \((0x[0-9A-Fa-f]+)\)",s)
    if m:
        off=int(m.group(1),16); continue
    m=re.match(r"([A-Za-z_][A-Za-z0-9_]*)\s*,\s*(\d+)\s*,?$",s)
    if m:
        name=m.group(1); width=int(m.group(2))
        names[name]=(off,width,end+1, )
        off+=width
    elif s and not s.startswith('}') and not s.startswith('{'):
        pass
print("final offset",hex(off))
for n in ["PSWP","PSW2","WLWK","WWKP","GFPS","GFPI","GPLI","GPLR","GPDI","GBTK","GBTI","WBBR","C0P0","C0G0","C5P3","C5G3","F0GP","F0GG","F5GP","F5GG","SGGP","P1GP","P2GP","P3GP"]:
    if n in names: print(f"{n:6s} off=0x{names[n][0]:03X} width={names[n][1]}")
    else: print(f"{n:6s} NOT IN GNVS FIELD")
json.dump({k:{"off":v[0],"width":v[1]} for k,v in names.items()},open("gnvs_fields.json","w"),indent=1)
print("total names",len(names))
