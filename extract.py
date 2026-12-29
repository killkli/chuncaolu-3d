#!/usr/bin/env python3
"""從 春草廬.html（313MB 單檔）抽出檢視器，改載入 chunks/web/*.glb。

產物：
  docs/index.html          ← head+CSS＋aside/main 標記＋script 引入
  docs/app.js              ← 原 app JS，boot 段改為 manifest+chunk 載入
  docs/vendor/meshopt_decoder.js
  docs/manifest.json

來源 春草廬.html 唯讀。區塊位置（已驗證）：
  0..8012        doctype/title/meta + <style>
  8012..126109   <aside> + <main>（含 logo data:image）
  126109..327531593  <script id="data"> base64 payload（捨棄）
  327531593..328207672  <script> app JS（676KB，patch boot）
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "春草廬.html"
SITE = ROOT / "deploy" / "docs"
DECODER_SRC = ROOT / "deploy" / "node_modules" / "three" / "examples" / "jsm" / "libs" / "meshopt_decoder.module.js"

CHUNKS = ["f1", "f2", "l1", "l2", "outdoor", "roof"]

# boot 段原文（春草廬.html 尾部，逐字比對）
OLD_BOOT = (
    'new Ha().parse(Yx().buffer,"",i=>{Vt=i.scene,Kr.add(Vt),'
    'Vt.traverse(t=>{t.isMesh&&(Yf.add(t.material),t.castShadow=!t.material.transparent,'
    't.receiveShadow=!0,t.material.transparent&&(t.material.depthWrite=!1))});'
    'let e=()=>{let t;try{t=decodeURIComponent(location.hash.slice(1))}catch{}'
    't==="\\u9732\\u53F0"&&(t="\\u967D\\u53F0"),wn(Object.hasOwn(Si,t)?t:"\\u5168\\u666F")};'
    'window.addEventListener("hashchange",e),e(),rh.hidden=!0},Xf);})();'
)

NEW_BOOT = (
    'const cb=i=>{if(!Vt){Vt=i.scene;Kr.add(Vt);}else for(const c of i.scene.children.slice())Vt.add(c);'
    'Vt.traverse(t=>{t.isMesh&&(Yf.add(t.material),t.castShadow=!t.material.transparent,'
    't.receiveShadow=!0,t.material.transparent&&(t.material.depthWrite=!1))});};'
    '(async()=>{const man=await(await fetch("manifest.json")).json();'
    'const loader=new Ha;'
    'if(window.MeshoptDecoder)loader.setMeshoptDecoder(window.MeshoptDecoder);'
    'for(const c of man.chunks){'
    'const buf=await(await fetch(c.file)).arrayBuffer();'
    'const g=await new Promise((res,rej)=>loader.parse(buf,"",res,rej));cb(g);}'
    'let e=()=>{let t;try{t=decodeURIComponent(location.hash.slice(1))}catch{}'
    't==="\\u9732\\u53F0"&&(t="\\u967D\\u53F0"),wn(Object.hasOwn(Si,t)?t:"\\u5168\\u666F")};'
    'window.addEventListener("hashchange",e),e(),rh.hidden=!0})().catch(Xf);})();'
)


def main():
    data = SRC.read_text(encoding="utf-8", errors="replace")
    assert len(data) == 328207689, f"檔案大小異常：{len(data)}"

    head = data[:8012]                 # doctype + <style>...</style>
    body = data[8012:126109]           # <aside>...</main>
    app = data[327531593 + 8:328207672]

    assert app.count(OLD_BOOT) == 1, "boot 段比對失敗"
    app = app.replace(OLD_BOOT, NEW_BOOT)

    decoder = DECODER_SRC.read_text(encoding="utf-8")
    decoder = decoder.replace("\nexport { MeshoptDecoder };\n", "\n")
    assert "export" not in decoder.splitlines()[-1], "decoder 殘留 export"

    manifest = {"chunks": [{"name": n, "file": f"chunks/web/{n}.glb"} for n in CHUNKS]}

    SITE.mkdir(parents=True, exist_ok=True)
    (SITE / "vendor").mkdir(exist_ok=True)
    (SITE / "index.html").write_text(
        head + body
        + '\n<script src="vendor/meshopt_decoder.js"></script>\n'
        + '<script src="app.js"></script>\n</body></html>\n',
        encoding="utf-8",
    )
    (SITE / "app.js").write_text(app, encoding="utf-8")
    (SITE / "vendor" / "meshopt_decoder.js").write_text(decoder, encoding="utf-8")
    (SITE / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    for p in ["index.html", "app.js", "vendor/meshopt_decoder.js", "manifest.json"]:
        print(f"{p:32s} {(SITE / p).stat().st_size / 1024:10.1f} KB")
    print("done: docs/ 抽取完成")


if __name__ == "__main__":
    main()
