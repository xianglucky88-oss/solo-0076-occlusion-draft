import json, urllib.request, urllib.error
req = json.load(open('/workspace/downloads/perspective_request.json'))
def post(body):
    try:
        r = urllib.request.urlopen(urllib.request.Request(
            'http://127.0.0.1:8095/api/occlusion-draft',
            data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'}))
        return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)
# 非原点眼位
req2 = dict(req); req2['eye'] = [0.3, -0.2, 0.0]
st, out = post(req2)
print("非原点眼位 ->", st, "mode:", out["mode"])
# 非法参数 422
for patch in ({"focal": 0}, {"near": -1}):
    bad = dict(req); bad.update(patch)
    st, err = post(bad)
    print("非法", patch, "->", st, err["error"])
# 去掉 eye 回退正交（合法 200）
ortho = dict(req); ortho.pop('eye', None); ortho.pop('focal', None); ortho.pop('near', None)
st, out = post(ortho)
print("无 eye 回退 ->", st, "mode:", repr(out["mode"]), "（空串=正交）")
