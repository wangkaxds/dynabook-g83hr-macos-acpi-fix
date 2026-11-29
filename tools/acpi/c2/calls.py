import re, glob, os, json
D="<HOME>/Documents/Hackintosh-Diagnostics/Captures/SysReport-20261127-0451/ACPI"
HELPERS=["GNUM","INUM","GGPE","CAGS","ISME","SHPO","SGRA","SGWP","GGPO","GGIV","GGOV","SGOV","PINR","GPPI","GPC0","GPC1","SPC0","SPC1","SRXO","SGII","GGII","GPMV"]

def read_call(text, i, name):
    # i points at start of name; find '(' then balance
    p=text.find('(', i+len(name))
    if p<0: return None
    depth=0; j=p; instr=False; esc=False
    while j<len(text):
        ch=text[j]
        if instr:
            if esc: esc=False
            elif ch=='\\': esc=True
            elif ch=='"': instr=False
        else:
            if ch=='"': instr=True
            elif ch=='(': depth+=1
            elif ch==')':
                depth-=1
                if depth==0: return text[p:j+1]
        j+=1
    return None

res={}
for path in sorted(glob.glob(os.path.join(D,"*.dsl"))):
    name=os.path.basename(path)
    text=open(path,encoding="utf-8",errors="replace").read()
    lines=text.splitlines()
    # build line-start offsets
    starts=[]; acc=0
    for l in lines: starts.append(acc); acc+=len(l)+1
    import bisect
    out=[]
    for h in HELPERS:
        for m in re.finditer(r"(?<![A-Za-z0-9_])"+h+r"\s*\(", text):
            call=read_call(text,m.start(),h)
            if not call: continue
            ln=bisect.bisect_right(starts,m.start())
            # enclosing method: search backwards for 'Method (' before this offset
            pre=text[:m.start()]
            mm=list(re.finditer(r"Method \(([A-Za-z0-9_]+)",pre))
            meth=mm[-1].group(1) if mm else "?"
            # device scope: last Device before
            dd=list(re.finditer(r"Device \(([A-Za-z0-9_]+)",pre))
            dev=dd[-1].group(1) if dd else "?"
            out.append({"helper":h,"line":ln,"method":meth,"device":dev,"call":" ".join(call.split())})
    res[name]=out
    if out:
        print(f"=== {name}: {len(out)} helper calls ===")
        for r in out:
            print(f"  L{r['line']:<6} {r['helper']:<5} in {r['device']}.{r['method']}: {r['call'][:130]}")
json.dump(res,open("helper_calls.json","w"),indent=1)
