#!/usr/bin/env python3
"""把 Home.glb 依節點名字首切成多個 GLB chunk。

來源檔唯讀；輸出寫到 deploy/chunks/raw/。
結構假設（已驗證）：單一 scene、根節點扁平（無 children）、無 skin/animation、
影像全部在 BIN buffer（無 external uri）。

分組：
  f1      = F1_*
  f2      = F2_*
  l1      = L1_*
  l2      = L2_*
  outdoor = Site_* Garden_* Lane_* Gate_* Canopy_*
  roof    = Roof_* Ceil_*
"""
import json
import struct
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "Home.glb"
OUT = Path(__file__).resolve().parent / "chunks" / "raw"

GROUPS = {
    "f1": ("F1_",),
    "f2": ("F2_",),
    "l1": ("L1_",),
    "l2": ("L2_",),
    "outdoor": ("Site_", "Garden_", "Lane_", "Gate_", "Canopy_"),
    "roof": ("Roof_", "Ceil_"),
}


def read_glb(path: Path):
    data = path.read_bytes()
    magic, version, length = struct.unpack_from("<III", data, 0)
    assert magic == 0x46546C67 and version == 2, "not a GLB v2"
    off = 12
    js = None
    bin_chunk = b""
    while off < length:
        clen, ctype = struct.unpack_from("<II", data, off)
        body = data[off + 8 : off + 8 + clen]
        if ctype == 0x4E4F534A:
            js = json.loads(body)
        elif ctype == 0x004E4942:
            bin_chunk = body
        off += 8 + clen
    assert js is not None and bin_chunk, "missing JSON or BIN chunk"
    return js, bin_chunk


def write_glb(path: Path, js: dict, bin_chunk: bytes):
    js_bytes = json.dumps(js, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    pad = (-len(js_bytes)) % 4
    js_bytes += b" " * pad
    bin_pad = (-len(bin_chunk)) % 4
    bin_chunk += b"\x00" * bin_pad
    total = 12 + 8 + len(js_bytes) + 8 + len(bin_chunk)
    out = bytearray()
    out += struct.pack("<III", 0x46546C67, 2, total)
    out += struct.pack("<II", len(js_bytes), 0x4E4F534A) + js_bytes
    out += struct.pack("<II", len(bin_chunk), 0x004E4942) + bin_chunk
    path.write_bytes(bytes(out))


def remap_textures(obj, mapping):
    """深複製 material/texture 相關結構，把 {...,'index':N} 的貼圖引用重新對映。"""
    if isinstance(obj, dict):
        return {k: remap_textures(v, mapping) for k, v in obj.items()}
    if isinstance(obj, list):
        return [remap_textures(v, mapping) for v in obj]
    return obj


def split_group(js, bin_chunk, prefixes):
    nodes = js["nodes"]
    kept_root_idx = [
        i for i, n in enumerate(js["scenes"][0]["nodes"])
        if any(nodes[i]["name"].startswith(p) for p in prefixes)
    ]

    new = {k: [] for k in ("nodes", "meshes", "accessors", "bufferViews",
                           "materials", "textures", "images")}
    node_map, mesh_map, acc_map, bv_map, mat_map, tex_map, img_map = (
        {}, {}, {}, {}, {}, {}, {})
    used_bv = []  # (old_index) 依新順序

    def keep_bv(old_i):
        if old_i not in bv_map:
            bv_map[old_i] = len(used_bv)  # final_bvs 依 used_bv 順序產生，索引一致
            used_bv.append(old_i)
        return bv_map[old_i]

    def keep_acc(old_i):
        if old_i not in acc_map:
            a = dict(js["accessors"][old_i])
            if "bufferView" in a:
                a["bufferView"] = keep_bv(a["bufferView"])
            assert "sparse" not in a, "sparse accessor 未支援"
            acc_map[old_i] = len(new["accessors"])
            new["accessors"].append(a)
        return acc_map[old_i]

    def keep_img(old_i):
        if old_i not in img_map:
            im = dict(js["images"][old_i])
            assert "uri" not in im, "external image uri 未支援"
            im["bufferView"] = keep_bv(im["bufferView"])
            img_map[old_i] = len(new["images"])
            new["images"].append(im)
        return img_map[old_i]

    def keep_tex(old_i):
        if old_i not in tex_map:
            t = dict(js["textures"][old_i])
            t["source"] = keep_img(t["source"])
            tex_map[old_i] = len(new["textures"])
            new["textures"].append(t)
        return tex_map[old_i]

    def keep_mat(old_i):
        if old_i not in mat_map:
            m = js["materials"][old_i]
            m2 = json.loads(json.dumps(m))  # deep copy
            # 所有 *Texture{index} 引用重新映射（含 KHR extensions 內的）
            def walk(o):
                if isinstance(o, dict):
                    for k, v in o.items():
                        if k.endswith("Texture") and isinstance(v, dict) and "index" in v:
                            v["index"] = keep_tex(v["index"])
                        else:
                            walk(v)
                elif isinstance(o, list):
                    for v in o:
                        walk(v)
            walk(m2)
            mat_map[old_i] = len(new["materials"])
            new["materials"].append(m2)
        return mat_map[old_i]

    def keep_mesh(old_i):
        if old_i not in mesh_map:
            m = js["meshes"][old_i]
            m2 = {"primitives": []}
            if "name" in m:
                m2["name"] = m["name"]
            for p in m["primitives"]:
                p2 = {"attributes": {}}
                for attr, ai in p["attributes"].items():
                    p2["attributes"][attr] = keep_acc(ai)
                if "indices" in p:
                    p2["indices"] = keep_acc(p["indices"])
                if "material" in p:
                    p2["material"] = keep_mat(p["material"])
                if "mode" in p:
                    p2["mode"] = p["mode"]
                m2["primitives"].append(p2)
            mesh_map[old_i] = len(new["meshes"])
            new["meshes"].append(m2)
        return mesh_map[old_i]

    new_root_idx = []
    for i in kept_root_idx:
        n = nodes[i]
        n2 = {k: v for k, v in n.items() if k != "mesh"}
        if "mesh" in n:
            n2["mesh"] = keep_mesh(n["mesh"])
        node_map[i] = len(new["nodes"])
        new["nodes"].append(n2)
        new_root_idx.append(node_map[i])

    # 打包 BIN：依 used_bv 順序複製位元組，4 位元組對齊
    out_bin = bytearray()
    final_bvs = []
    for old_i in used_bv:
        src_bv = js["bufferViews"][old_i]
        bv = dict(src_bv)
        bv["buffer"] = 0  # 單一 buffer，reader 仍要求此欄位
        pad = (-len(out_bin)) % 4
        out_bin += b"\x00" * pad
        bv["byteOffset"] = len(out_bin)
        start = src_bv.get("byteOffset", 0)
        out_bin += bin_chunk[start:start + bv["byteLength"]]
        final_bvs.append(bv)
    new["bufferViews"] = final_bvs
    new["buffers"] = [{"byteLength": len(out_bin)}]
    new["samplers"] = js.get("samplers", [])
    new["scenes"] = [{"nodes": new_root_idx}]
    if "name" in js["scenes"][0]:
        new["scenes"][0]["name"] = js["scenes"][0]["name"]
    new["asset"] = js.get("asset", {"version": "2.0"})
    # extensionsUsed/Required 取交集（實際還原由 gltf-transform 階段處理）
    if "extensionsUsed" in js:
        new["extensionsUsed"] = js["extensionsUsed"]

    return new, bytes(out_bin), len(kept_root_idx)


def main():
    js, bin_chunk = read_glb(SRC)
    OUT.mkdir(parents=True, exist_ok=True)
    total_nodes = len(js["scenes"][0]["nodes"])
    covered = 0
    for name, prefixes in GROUPS.items():
        new, new_bin, n_nodes = split_group(js, bin_chunk, prefixes)
        covered += n_nodes
        path = OUT / f"{name}.glb"
        write_glb(path, new, new_bin)
        print(f"{name:8s} nodes={n_nodes:4d} size={path.stat().st_size/1e6:8.1f} MB")
    assert covered == total_nodes, f"節點未全數分組：{covered}/{total_nodes}"
    print(f"done: {covered}/{total_nodes} nodes, {len(GROUPS)} chunks -> {OUT}")


if __name__ == "__main__":
    main()
