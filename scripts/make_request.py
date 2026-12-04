import json
with open('/workspace/proto/scene.json') as f:
    s = json.load(f)
cam = s['camera']
req = {
    "vertices": s["vertices"],
    "triangles": s["triangles"],
    "view": cam["toward"],
    "up": cam["up"],
    "crease": 35,
    "eye": cam["eye"],
    "focal": cam["focal"],
    "near": cam["near"],
}
with open('/workspace/downloads/perspective_request.json', 'w') as f:
    json.dump(req, f, indent=2)
print("wrote request, vertices", len(req["vertices"]), "triangles", len(req["triangles"]))
