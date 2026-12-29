# 春草廬 3D 部署管線

把 313 MB 單檔檢視器（春草廬.html，內嵌 542 MB GLB 的 gzip＋base64）
拆成「6 個 meshopt 壓縮 chunk＋660 KB app JS」的靜態站。
來源三檔（Home.blend／Home.glb／春草廬.html）與 preview-*.png 全程唯讀。

## 結果

| chunk | 原始 | 壓縮後 | 內容 |
|---|---|---|---|
| f1 | 222.6 MB | 57.4 MB | 一樓主體（714 節點） |
| outdoor | 209.5 MB | 59.2 MB | 基地／花園／車道／門／雨棚（286 節點） |
| f2 | 81.7 MB | 22.5 MB | 二樓（246 節點） |
| l1 | 49.8 MB | 13.1 MB | 右翼一樓（113 節點） |
| roof | 21.8 MB | 6.2 MB | Roof＋天花（55 節點） |
| l2 | 18.2 MB | 4.5 MB | 右翼二樓（62 節點） |
| **合計** | **604 MB** | **162.7 MB（27%）** | 1476/1476 節點 |

壓縮手段：PNG→WebP q82＋EXT_meshopt_compression（gltf-transform）。
如需更小：`node compress.mjs --si`（幾何減面 50%，忠實度下降，raw 來源仍在）。

## 管線

```
python3 split.py        # Home.glb → chunks/raw/*.glb（依節點名字首分組，純 Python 無依賴）
node compress.mjs       # chunks/raw → site/chunks/web（WebP＋meshopt；可加 --si）
python3 extract.py      # 春草廬.html → site/（index.html＋app.js＋vendor decoder＋manifest）
（compress.mjs 直接寫 site/chunks/web，無需複製）
node verify-raw.mjs     # 結構驗證（可選）
node browser-test.mjs   # headless Chrome 驗收（需先起 server）
```

## 本地預覽

```
cd site && python3 -m http.server 8765
# 開 http://127.0.0.1:8765/ ；視角可用 hash：#一樓 #二樓 #右翼 #全景 …
```

## 部署

`site/` 是純靜態目錄，可整個丟上 Cloudflare Pages／GitHub Pages／Railway static／任何 static host。
chunk 有長網拍快取價值（檔名無 hash 時部署前可自行加指紋）。

## 踩過的坑（gltf-transform v4.5）

- `textureCompress` 預設走 ndarray-pixels 路徑會掛；要傳 `encoder: sharp`。
- `meshopt()` 要傳 `encoder: MeshoptEncoder`，且 NodeIO 需
  `registerExtensions([EXTMeshoptCompression])`（傳類別，不是物件）＋
  `registerDependencies({"meshopt.encoder":…, "meshopt.decoder":…})`，否則擴充靜默不寫入。
- Image resource 本身就是 Uint8Array，沒有 getBuffer()。
- 切分 GLB 時 bufferViews 索引映射要用「已收集清單的長度」，不是目標陣列長度（會全映射到 0）。
- 多 chunk 場景要併進同一 scene（`Vt.add(children)`），app 用 `scene.getObjectByName()` 查節點，
  各 chunk 獨立 scene 會查不到而爆 `undefined.userData`。
