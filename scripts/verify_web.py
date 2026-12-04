import json
r = json.load(open('/workspace/downloads/web_resp.json'))
print("mode:", r["mode"], "visible:", r["visible"], "hidden:", r["hidden"])
ab = [s for s in r["segments"] if s["edge"] == [0,1]]
print("AB 段数:", len(ab), "| 首段隐?", bool(ab[0]["blocked_by"]), "末段隐?", bool(ab[-1]["blocked_by"]))
print("AB 显隐序列:", ["隐" if s["blocked_by"] else "显" for s in ab])
# 下载 SVG 可被 XML 解析
import xml.dom.minidom as M
for name in ("svg","visible_svg"):
    M.parseString(r[name].encode())
    print(name, "XML 合法，长度", len(r[name]))
