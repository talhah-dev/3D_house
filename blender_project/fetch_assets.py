import json
import os
import urllib.request

BASE_DIR = r"a:\My Work\3D House\blender_project\assets"
os.makedirs(BASE_DIR, exist_ok=True)

HEADERS = {"User-Agent": "AntigravityBlenderHouse/1.0"}


def fetch_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def download_file(url, dest):
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        return
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as resp, open(dest, "wb") as f:
        f.write(resp.read())


# 1. Pick 1 daylight HDRI, key PBR textures, and furniture models from Poly Haven
assets = fetch_json("https://api.polyhaven.com/assets")

def pick_first(asset_type, keywords):
    for kw in keywords:
        for slug, info in assets.items():
            if info.get("type") == {"hdris": 0, "textures": 1, "models": 2}[asset_type]:
                text = (slug + " " + info.get("name", "") + " " + " ".join(info.get("tags", [])) + " " + " ".join(info.get("categories", []))).lower()
                if all(k in text for k in kw.split()):
                    return slug
    return None

picks = {
    "hdri_day": pick_first("hdris", ["kloofendal", "partly cloudy sky", "clear sky"]),
    "tex_marble": pick_first("textures", ["marble", "white marble"]),
    "tex_wood_floor": pick_first("textures", ["wood floor", "parquet", "plank"]),
    "tex_walnut": pick_first("textures", ["wood veneer", "walnut", "wood cabinet"]),
    "tex_plaster": pick_first("textures", ["plaster", "stucco"]),
    "tex_tile": pick_first("textures", ["floor tile", "ceramic tile", "stone tile"]),
    "tex_grass": pick_first("textures", ["grass"]),
    "mod_sofa": pick_first("models", ["sofa"]),
    "mod_table": pick_first("models", ["coffee table", "side table", "wooden table"]),
    "mod_chair": pick_first("models", ["armchair", "lounge chair", "chair"]),
    "mod_plant": pick_first("models", ["potted plant", "houseplant", "plant"]),
    "mod_lamp": pick_first("models", ["floor lamp", "table lamp", "lamp"]),
    "mod_bed": pick_first("models", ["bed"]),
    "mod_tv": pick_first("models", ["television", "tv"]),
}

print("Selected Poly Haven assets:", json.dumps(picks, indent=2))

manifest = {}

# Download HDRI (2k exr/hdr)
if picks["hdri_day"]:
    slug = picks["hdri_day"]
    files = fetch_json(f"https://api.polyhaven.com/files/{slug}")
    hdr_info = files.get("hdri", {}).get("2k", {}).get("hdr") or files.get("hdri", {}).get("1k", {}).get("hdr")
    if hdr_info:
        dest = os.path.join(BASE_DIR, "hdris", f"{slug}.hdr")
        download_file(hdr_info["url"], dest)
        manifest["hdri_day"] = dest
        print("Downloaded HDRI:", dest)

# Download 1k/2k PBR texture maps (Diffuse, Roughness, NormalGL)
for key, slug in picks.items():
    if not key.startswith("tex_") or not slug:
        continue
    files = fetch_json(f"https://api.polyhaven.com/files/{slug}")
    tex_dir = os.path.join(BASE_DIR, "textures", slug)
    manifest[key] = {}
    for map_name in ("Diffuse", "Roughness", "nor_gl"):
        res_dict = files.get(map_name, {})
        chosen = res_dict.get("2k") or res_dict.get("1k")
        if not chosen:
            continue
        fmt = chosen.get("jpg") or chosen.get("png")
        if fmt:
            ext = "jpg" if "jpg" in chosen else "png"
            dest = os.path.join(tex_dir, f"{map_name}.{ext}")
            download_file(fmt["url"], dest)
            manifest[key][map_name] = dest
    print(f"Downloaded texture {key} ({slug}):", list(manifest[key].keys()))

# Download GLTF/GLB models (1k/2k) with all included files
for key, slug in picks.items():
    if not key.startswith("mod_") or not slug:
        continue
    files = fetch_json(f"https://api.polyhaven.com/files/{slug}")
    gltf_dict = files.get("gltf", {})
    chosen = gltf_dict.get("1k") or gltf_dict.get("2k")
    if not chosen or "gltf" not in chosen:
        continue
    gltf_info = chosen["gltf"]
    mod_dir = os.path.join(BASE_DIR, "models", slug)
    gltf_path = os.path.join(mod_dir, f"{slug}.gltf")
    download_file(gltf_info["url"], gltf_path)
    for rel_path, inc in gltf_info.get("include", {}).items():
        inc_dest = os.path.join(mod_dir, rel_path)
        download_file(inc["url"], inc_dest)
    manifest[key] = gltf_path
    print(f"Downloaded model {key} ({slug}):", gltf_path)

with open(os.path.join(BASE_DIR, "manifest.json"), "w", encoding="utf-8") as f:
    json.dump(manifest, f, indent=2)
print("Saved manifest.json successfully!")
