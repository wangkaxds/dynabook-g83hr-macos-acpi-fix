import re, glob, os, json

ACPI_DIR = "<HOME>/Documents/Hackintosh-Diagnostics/Captures/SysReport-20261127-0451/ACPI"

def find_block(lines, start_idx, open_ch='{', close_ch='}'):
    # find first open brace at/after start_idx, then balance
    i = start_idx
    while i < len(lines) and open_ch not in lines[i]:
        i += 1
    depth = 0
    body = []
    started = False
    while i < len(lines):
        line = lines[i]
        for ch in line:
            if ch == open_ch:
                depth += 1
                started = True
            elif ch == close_ch:
                depth -= 1
        body.append(line)
        if started and depth == 0:
            return body, i
        i += 1
    return body, i

results = []
for path in sorted(glob.glob(os.path.join(ACPI_DIR, "*.dsl"))):
    name = os.path.basename(path)
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()
    for idx, line in enumerate(lines):
        m = re.search(r"Method \((?:_PRW|_L6F|AL6F|P[0-3]L6)\b", line)
        if not m:
            continue
        body, end = find_block(lines, idx)
        # collect Return statements and call lines
        rets = []
        for j, b in enumerate(body):
            if re.search(r"Return\s*\(", b):
                rets.append((idx+1+j, b.strip()))
        results.append({
            "file": name, "line": idx+1, "sig": line.strip(),
            "returns": rets[:8], "body_len": len(body),
        })

for r in results:
    print(f"--- {r['file']}:{r['line']}  {r['sig']}")
    for ln, t in r['returns']:
        print(f"    {ln}: {t}")
