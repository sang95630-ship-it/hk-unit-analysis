---
name: hk-unit-microclimate
description: 為香港住宅單位做環境推演（大廈3D模型、日照、視野、季候風及八號風球氣流2D/3D LBM模擬），輸出互動氣流頁。用於「推演某屋苑某單位」「分析單位風向/日照/食風」等要求。
---

# 香港單位環境推演（氣流／日照／視野）

以官方數據為單位建立 3D 環境模型，計算窗前風速比，並做成互動網頁（參考板橋站「09風場」風格）。
第一個完成的案例：YOHO Town 3座29H（2026-12-21）。網頁程式是根目錄的 `viewer.html`，每個單位只需要 `unit.json`（見第 5 步）。

## 回覆原則
- 全程繁體中文。每個結論要附反方論點；2D 和 3D 結果不一致時兩者並列，不要自行取捨。
- 頁面不顯示窗前風速數字，只顯示「較通風／偏靜／不確定」。所有方法的結果都放入 `unit.json` 的 `EST`，由 `viewer.html` 判斷；規則見 README「風的顯示方式」。
- 原始數字只放在「來源」面板的「技術資料」。標題和引言不可寫風速數字或颱風安全的字眼。
- 標題要同時提到日照和風。日照時數、西斜時段和通風分級由 `viewer.html` 計算，不要手寫；見 README「首屏內容」。
- 所有數據要註明來源及日期。

## 第 1 步：向用戶索取資料
1. 屋苑、座數、樓層、室號。
2. **單位平面圖**：用來確認窗的位置和朝向，以及哪個是主窗。
3. 可選：土地查冊、銀行估價、成交紀錄（做價格分析才需要）。

## 第 2 步：定位，並給用戶下載連結
- **先檢查舊圖幅能否沿用**：如果新單位接近之前做過的屋苑，用 blds.json 檢查四面能否覆蓋約 440–480 米；夠的話不用再下載 VRML。例如雍翠豪園在 YOHO 以西約 450 米，可沿用 YOHO 的四個圖幅。
- **HK1980 坐標**：用雲端瀏覽器開 `https://www.als.gov.hk/lookup?q=<地址>`，取得座標作 `origin_E/N`（設為單位所在大廈的中心）。
- **地政總署 3D-BIT00 圖幅**：要涵蓋單位半徑約 500 米，通常 2–4 個 1:1000 圖幅。圖幅編號及下載連結可查 CSDI FeatureServer：`https://portal.csdi.gov.hk/server/rest/services/common/landsd_rcd_1637306559892_42396/FeatureServer/0/query?geometry=<E0,N0,E1,N1>&geometryType=esriGeometryEnvelope&inSR=2326&outFields=*&f=json`，`Format_VRML` 欄就是壓縮檔連結。2026-12-21 起工作空間可直接下載（合益大廈個案）；如再被封鎖，才請用戶下載後上載。
- **OpenStreetMap 底圖**：Overpass 經常故障，改用官方 API。邊界框為「西,南,東,北」，約 ±0.006° 經緯度：
  `https://api.openstreetmap.org/api/0.6/map?bbox=W,S,E,N`
- **天文台每日盛行風向**：揀最近的測風站，例如 LFS 流浮山、SHA 沙田、TC 大老山、SE 啟德（2007 年起近乎完整）。
  `https://data.weather.gov.hk/cis/csvfile/<站>/ALL/daily_<站>_PDIR_ALL.csv`
  工作空間網絡同樣連不上，要用戶下載。
- **規劃署高空風（自行讀取，不用用戶下載）**：
  - 索引 CSV 在 `https://www.pland.gov.hk/pland_en/resources/site_wind/open_data/site_wind_open_data.csv`。用 HK1980 的 X/Y_MIN/MAX 欄找網格；注意 lat/lng 欄的內容是調轉的。
  - 用雲端瀏覽器打開以下 txt，從頁面快照取 `Sum` 一行，存成 annual.txt、winter.txt、summer.txt：
    `.../site_wind/site_wind/table/{annual|winter|summer}/<grid>_lev200.txt`
  - 舊的 `info_serv/site_wind` 頁面已經失效，不要用。

## 第 3 步：設定 config.json（複製 `pipeline/config.example.json`）
- `ground_mPD`：地盤地面主水平基準以上高度。可取該座 L1 模型的 base 值。
- `unit.tower_id`：site.json 的 10 位 id，即 VRML 檔名第 2–11 位。執行 01 之後會確認能否找到。
- `storey`：首層高度、標準層高、跳過的樓層（4、14、24、34 等）。腳本據此計算窗的高度 `slice_h`。
- `windows`：每個窗的位置 `p`、法線 `normal`，以及探測點 `probe`（窗外約 3 米），坐標以 origin 為原點，單位為米。按平面圖對照 site.json 該座的輪廓定出。
- `cases`：季候風方向必須先用規劃署 200 米數據核實。YOHO 案例中，原假設的夏季 215° 被修正為 180°。
- `lbm2d.center` 和 `lbm3d.center`：計算區中心，放在單位附近。

## 第 4 步：計算（工作目錄放 scripts 及 config.json）
```
python3 01_buildings.py <放VRML壓縮檔的目錄>   # -> blds.json, site.json
python3 02_osm.py map.osm                      # -> env.json
python3 03_climate.py daily_XXX_PDIR_ALL.csv annual.txt winter.txt summer.txt   # -> clim.json，並併入 env.json
gcc -O3 -march=native lbm2d.c -o lbm2d -lm && python3 04_lbm2d.py               # -> wind.json，7個個案約 5 分鐘
gcc -O3 -march=native -fopenmp lbm3d.c -o lbm3d -lm
python3 05_lbm3d.py <deg>          # 每個個案一次，3 米格距約 6.6 分鐘 -> w3d_<deg>.json
python3 05_lbm3d.py <deg> 2        # 2 米收斂測試約 30 分鐘：要放背景執行，timeout 設 3600000，並在同一回覆內等候
python3 05_lbm3d.py <deg> 1.5      # 1.5 米約 60 分鐘（4 核）：2 米仍明顯上升時再加做；所有窗的增幅都收窄才可寫「接近收斂」
```
- 遠處有高過 150 米的大廈時，用 `lbm3d` 的 `NX`／`NY`／`up`（格數）把上風位加長至可包括它，`H` 至少比計算域內最高大廈高 80 米，`out_top` 設輸出高度。Hemma Sky 的 8號東北就完全受 470 米外、194 米高的 AIRSIDE 尾流支配，沿用 432 米的計算域會看不到。
- `python3 05_lbm3d.py <deg> s2` 跑「日後」情景（計入 site.json 內 `s:2` 的地盤）；`resample` 只重新取樣，不重跑求解器。
- `lbm3d.c` 已向量化（AVX-512 約 60 MLUPS／4 核），與原版逐點差異少於 0.00001。

### 多單位頁籤（同一屋苑十多個候選單位）
1. `config.json` 加 `multi`：`floors`（樓層名 → 窗高）、`show`（頁面顯示的樓層）、`slices`、`units`（單位 → 窗 → `p`／`n`／`az`）、`names`、`latlon`、`balcony`。每個風向只跑一次，全部單位在同一個風場取樣。
2. 官方模型沒有新樓盤時，按布局圖及樓面平面圖建輪廓：先用地盤界線把布局圖定位，再把樓面平面圖配對到布局圖，外牆偏差要少於 2 米；A／B 兩座當作一件剛體一起配對。輪廓用外牆，露台另存為 `v:1`。售樓圖則不可放入 repo。
3. `python3 08_multi.py` 把 w3d、wind.json 的結果，加上日照及前方樓距，寫成 `multi.json`。
4. 選情景二的風向：用 2D 對兩個情景各跑一次，揀窗前風速比平均變化最大的兩個。2D 會高估變化（Hemma Sky 西南：2D 0.091，3D 只有 0.02），頁面要註明是 2D 篩選。
5. 排名要做穩健性檢查：把鄰近風向也計入再排一次。Hemma Sky 由 225° 轉為 215°，同一個窗由 0.07 變 0.47；單一風向的低數值不代表該單位「颱風時平靜」。
- 長時間運算（2 米格距約 1 小時）中斷後，以同一指令重跑會由 `ckpt_*.bin` 接續。
- 先只跑一個 3D 個案，截圖給用戶確認，再跑其餘個案。
- 05 會檢查切面平均風速比，正常應在 0.7–1.2 之間。超出範圍代表邊界條件出錯，不可使用結果。
- 數值不穩定（NaN）時，依次降低 u0、提高 tau、加粗格距，並把最終用了甚麼參數寫入「來源」面板。

## 第 5 步：網頁（單位頁籤）
- 網站只有一份頁面程式：根目錄 `viewer.html`（立體 3D 粒子／切面 2D／日照三個模式），由根目錄 `index.html` 的頁籤以 `viewer.html?u=<id>` 載入。**不要再複製整個 html 到單位資料夾。**
- 新增單位的步驟：
  1. 建立資料夾，放 `config.json`（第 3 步）。
  2. 跑 pipeline（第 4 步），把 site.json、wind.json、env.json、w3d.json（`{"tags":[deg...]}`）及各個 w3d_<deg>.json 放入資料夾。
  3. 寫 `unit.json`：複製現有單位的檔案修改。`config` 是原本模板「SITE CONFIG」的內容（`TID` 的值寫完整標籤如 `"3座"`；`HY`、`WN`、`WW`、`NEAR`、`LATLON`、`UNIT`、`EST`、`GRID`、`TABS`）；`text` 是左欄標題、引言、數字、註釋和「來源」面板（HTML 片段）。窗不是北窗／西窗時用 `WL`、`WNV`、`KEYS`（例：合益大廈兩個窗都向西，`KEYS:["W","K"]`）。窗高查證後只重算日照、不重算風時，加 `SY`（日照專用窗高），`HY` 保持等於風模擬的 `slice_h`，並更新 `10_check_sun.mjs` 的 `REF`。欄位說明見 README。
  4. 在根目錄 `units.json` 加一個頁籤：`{"id":"…","tab":"<屋苑英文名>","unit":"<座數樓層室號>","dir":"<資料夾>"}`。`tab` 只寫屋苑英文名（例如 `Yoho Town`），`unit` 寫單位（例如 `3座29H`）；同屋苑多於一個單位時頁籤會自動加上 `unit`。`id` 是 `?u=` 網址，定了不要改。手機版頁籤下方的單位小字取自 `unit.json` 的 `text.mark`。
  5. 單位資料夾內可放一個轉址 `index.html`（指向 `../?u=<id>`），方便舊連結。
- 發佈：GitHub Pages（main 分支、根目錄，已有 `.nojekyll`）：https://sang95630-ship-it.github.io/hk-unit-analysis/ 。如用 Artifact 工具發佈，**不能放 .bin 檔**，數據一律用 base64 JSON。
- 日照時數、每月日照圖和前方樓距全部由根目錄 `sun.js` 計算，窗面夾角少於約 12°（dot<0.2）不計；窗面法線由 `WNV` 決定。其他頁面要用日照時，請 `import` 這個檔案，不要另寫一份。
- 新單位會自動加入「日照比較」頁籤（`sun-compare.html`）；頁內的附註要按新單位更新（例如窗屬於哪個房間）。
- `yoho-town-3-29h/report/index.html` 是 10 章報告（價格、座向、日照熱圖、視野、天際線、風險、結論），可按需要沿用，並在 `unit.json` 的 `links` 加連結。

## 第 6 步：檢查（必做）
- 先執行 `python3 pipeline/09_check_files.py`，檢查引用的檔案和售價長度；再執行 `node pipeline/10_check_sun.mjs`，核對日照時數（新單位要在檔內的 `REF` 加入首次計算的時數）。
- 安裝：在 repo 根目錄執行 `npm i --no-save three@0.160.0`，或用 `THREE_DIR=<路徑>` 指定。然後執行 `python3 pipeline/07_shot_tabs.py . out`（可在最後加頁籤 id、`switch`、`sun`、`report` 或 `use`，分段同時執行；`use` 是模擬用家操作）：每個頁籤各截桌面（1600×900）及手機（390×844）圖，並檢查頁面錯誤、左欄註釋有否溢出到來源行、頁籤切換及返回鍵，以及 7 個風向的首屏、窗前說明和標籤有沒有風速比數字。有問題時結束代碼為 1；開 PR 時 GitHub Actions 會自動執行同一套檢查。瀏覽器可用 `CHROME=<路徑>` 指定。
- 單獨檢查一個資料夾的舊式頁面可用 `06_shot.py`。
- 再看截圖：手機版個案按鈕是否置頂、粒子顏色在深淺兩種主題下是否清楚。

## 已知陷阱（YOHO 案例的教訓）
- 由地圖截圖估算比例會出錯：當時估算約大了一倍，窗與 2 座的距離實際只有 11.6 米，不是 26 米。一律以官方模型為準。
- 只用 L1 模型：檔名 `name[15:17]=='01'`。用 `code.startswith` 過濾會誤收紋理模型。
- L1 模型可能過時：合益大廈的 L1（2016）只到 24.8 mPD，2020 紋理模型（2E）主天台約 45 mPD。先比較單位所在大廈 L1 與紋理模型的頂部；差距大時在 config 用 `tex_height_fix`（`override` 指定單位大廈天台 mPD）。紋理 jpg 可用來數樓層。
- 規劃署索引 CSV 很大（約 9 萬行），curl 太早逾時會得到不完整檔案而找不到網格；下載後先核對行數。
- 計算日照時，北窗的掠射角要用 dot>0.2 過濾，否則日照時數會被高估。
- 窗位要按有指北針的平面圖確定（可在中原地產屋苑頁找全層平面圖），不要只靠單位字母推算。凸出尖端畫有冷氣機位（A/C）不等於有窗：YOHO 29H 舊版把北面尖端當作北窗，實際主窗向西。
- 房間名稱要逐間核對：客廳通常連着大門及廚房，經走廊、浴室到達的尖端房間是睡房。YOHO 29H 曾把尖端睡房誤標為客廳，日照及風速比都因此出錯。
- 平面圖可能是鏡像，指北針也可能是多座共用：景湖居12座的代理單位圖有鏡像版本，美聯圖的指北針與官方模型相差約 45°，OpenStreetMap 的 12座輪廓亦與官方模型不符。大廈各翼形狀相近時，輪廓吻合度分不出正反（0.899 對 0.893）。可靠做法：把 2B 紋理模型的外牆相片拉正，逐翼核對有沒有飄窗、冷氣機位，再與平面圖比對。
- 樓層編號：中原「歷史成交」逐座頁面會列出該座全部樓層，可直接看有沒有跳過 4、14、24 樓；不要照抄 config.example.json 的 `skip_floors`。
- 窗在凹角（兩翼之間）時，2D 及 3D 都會得出很低的風速比。低風速不等於低風壓，頁面要寫明。
- 窗在樓間氣流旁邊時，3 米格距的 3D 會高估：景湖居12座24B 的主人房，8號東南由 3 米的 0.50 跌至 2 米的 0.24（2D 為 0.22）。不要假設 3D 或較高的數值較準，一定要做收斂測試才揀基準。
- 只改窗位不用重跑 LBM：保留 u2_*.bin、u3_*.bin，略過求解器重新取樣即可。
- 3D LBM 出口一定要固定密度。沒有固定時，8號東南 的平均風速虛增到 1.74 倍。
- 天文台的風向是 10° 一級，直接分入 16 個方位會有偏差，要按重疊比例分配（03 已處理）。
- 流浮山等地面測風站與高層單位有高度差。季候風方向應以規劃署 200 米數據為準，地面站數據只用於逐月風向環。
- 雲端瀏覽器無法繪製 WebGL，視覺檢查要用本機無頭 Chrome（06）。
- VRML 底面輪廓是按檔內點的次序取得，形狀複雜的大廈可能畫錯，要留意截圖。

## 限制（寫入頁面）
- 2D 模擬只計一個水平切面。3D 模擬的雷諾數約 10²，真實約 10⁷。兩者都屬示意，不等同 CFD 或風洞試驗。
- 樹木是程序化補種（OSM 通常沒有樹點）。地面風紋只表示風向。
