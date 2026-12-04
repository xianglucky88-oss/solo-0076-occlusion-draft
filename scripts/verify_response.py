import json, math
with open('/workspace/downloads/perspective_response.json') as f:
    r = json.load(f)
print("mode:", r["mode"], "visible:", r["visible"], "hidden:", r["hidden"], "skipped:", r["skipped"])
ab = [s for s in r["segments"] if s["edge"] == [0, 1]]
print("AB 段数:", len(ab))
for s in ab:
    print("  t[%.4f,%.4f] %s blocked=%s  A=(%.4f,%.4f) B=(%.4f,%.4f)" % (
        s["from"], s["to"], "隐" if s["blocked_by"] else "显", s["blocked_by"],
        s["a"][0], s["a"][1], s["b"][0], s["b"][1]))
# 校验：端点 == 真实透视投影；比例锚定原边
V = json.load(open('/workspace/downloads/perspective_request.json'))["vertices"]
def proj(t):
    ax,ay,az = V[0]; bx,by,bz = V[1]
    x = ax+(bx-ax)*t; y = ay+(by-ay)*t; z = az+(bz-az)*t
    return (x/z, y/z)
bad = 0
for s in ab:
    for (tt, got) in ((s["from"], s["a"]), (s["to"], s["b"])):
        want = proj(tt)
        if abs(got[0]-want[0]) > 1e-9 or abs(got[1]-want[1]) > 1e-9:
            bad += 1
print("端点非真实投影的数量:", bad)
print("首段可见:", not ab[0]["blocked_by"], "末段可见:", not ab[-1]["blocked_by"])
# 隐后恢复可见
states = [bool(s["blocked_by"]) for s in ab]
flip = any(states[i] and not states[i+1] for i in range(len(states)-1))
print("隐段后恢复可见（板在边后翻转）:", flip)
# SVG 图层
print("SVG 含 hidden/visible:", 'id="hidden"' in r["svg"], 'id="visible"' in r["svg"])
with open('/workspace/downloads/visible.svg','w') as f: f.write(r["visible_svg"])
with open('/workspace/downloads/full.svg','w') as f: f.write(r["svg"])
