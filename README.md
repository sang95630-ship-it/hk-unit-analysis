# hk-unit-analysis

香港住宅單位環境推演：大廈 3D 模型、日照、季候風及八號風球氣流（2D／3D Lattice Boltzmann）。

## 網址
**https://sang95630-ship-it.github.io/hk-unit-analysis/**（GitHub Pages：main 分支、根目錄）

頂部每個單位一個頁籤，同一時間只顯示一個單位。網址用 `?u=<id>` 記住頁籤，例如 `?u=hop-yick-7g`，可直接分享某個單位。

## 結構
| 檔案／資料夾 | 內容 |
|---|---|
| `index.html` | 頁籤殼：讀 `units.json` 建立頁籤，以 iframe 載入 `viewer.html?u=<id>`；切換時先呼叫 `__dispose()` 釋放上一個單位的 three.js 場景，再移除 iframe |
| `viewer.html` | 氣流頁程式（唯一一份）：立體／切面／日照三個模式；所有單位資料由 `<資料夾>/unit.json` 讀入，不寫死任何單位 |
| `units.json` | 頁籤順序、`id`、屋苑英文名 `tab`（頁籤名稱）、單位 `unit`、資料夾 `dir` |
| `pipeline/` | 數據處理及模擬程式（01–08）、`config.example.json`、`SKILL.md`（完整流程、下載連結、已知陷阱） |
| `yoho-town-3-29h/` | YOHO Town 3座29H：`unit.json`、數據檔及 `report/` 10 章報告（頁籤內有連結） |
| `greenfields-2-5f/` | 雍翠豪園 2座5F：`unit.json`、`config.json`、數據檔 |
| `hop-yick-house-7g/` | 合益大廈 7G（元朗合財街33號）：`unit.json`、`config.json`、數據檔；西向單位，修正了過時的 L1 大廈高度 |
| `kingswood-kenswood-12-24b/` | 嘉湖山莊 景湖居12座24B（天水圍天龍路2號）：`unit.json`、`config.json`、數據檔；客廳窗斜向東北，位於兩翼之間的凹角 |
| `hemma-sky/` | Hemma Sky 翱然（啟德沐禮街3號）：一個頁籤內 12 個候選單位 × 4 個樓層；`multi.json` 存放各單位的風速比、日照及前方樓距；分「現況／日後」兩個情景；`flats.json` 及 `plans/` 存放平面圖、面積及樓層售價 |

所有單位頁頂部的「風速數值復核中」提示寫在 `viewer.html` 的 `#warn`（YOHO 報告頁另有一行）；復核完成後在這兩處移除。

各單位資料夾內的 `index.html` 只是轉址到 `../?u=<id>`，保留舊連結。本機預覽：在 repo 根目錄執行 `python3 -m http.server`，開 `http://localhost:8000/`。

### unit.json 格式
- `config`：`TID`（大廈 id → 標籤，如 `"3座"`）、`ME`（單位所在大廈標籤）、`HY`（窗台離地米數）、`WN`／`WW`（兩個窗位，local E,N 米）、`NEAR`、`LATLON`、`UNIT`、`CONV`（收斂測試結果 `{deg:{N,W,g,nN,nW}}`；N／W 為第一、第二個窗，`g` 格距標籤（預設「2米」），`nN`／`nW` 選用附註）、`BASIS`、`PREF3D`、`TXT`（個案說明句子；`conv` 內 `{N2D}` 代入 2D 數值）、`GRID`（規劃署網格）、`TABS`（右欄三個圖示的說明）。
- 選用：`WL`（兩個窗的名稱，預設北窗／西窗）、`WNV`（窗面法線）、`KEYS`（wind.json／w3d 探測點的鍵名，預設 `["N","W"]`）、`WBOX`、`AZ0`（預設視角方位）、`PINLIFT`、`DETLAB`、`DETTOWER`、`SECDX`、`SECLAB`、`SECGAP`、`DMIN`（2D／3D 差距達此絕對值才標示未解決風險，預設 0）、`GAPTXT`（剖面圖下方氣流方向的五句文字，預設為「窄縫」字眼；沒有窄縫的單位要改寫）、`ACCLAB`（加速位置的標籤，預設「窄縫／角隅加速」）。
- `config.json` 的 `sec_E`（選用）：3D 剖面的東距，要等於 `WN[0]+SECDX`，否則剖面流線與大廈輪廓會錯位；不寫則取第一個窗的東距。
- 選用（多單位頁籤，例：`hemma-sky/`）：`MULTI`（`multi.json` 檔名，由 `08_multi.py` 產生）、`DEF`（預設 `[單位, 樓層]`）、`GROUND`（`[測風站, 年期]`，預設流浮山 1991–2020）、`SLICENOTE`（切面模式的說明）；`ME` 可寫成多座的陣列。設了 `MULTI` 才會出現「座數－室號－樓層」選擇器、「比較」分頁及「現況／日後」切換；標題、引言、數字由程式按所選單位產生，`HY` 只作剖切及 2D 切面高度。
- 選用（平面圖及售價，例：`hemma-sky/`）：`FLATS`（`flats.json` 檔名，必須同時設 `MULTI`）。設了才會出現「平面圖」頁籤，以及「比較」表的售價、呎價兩欄；手機版另有右下角「平面圖」圓鈕：按住顯示平面圖、面積及售價，鬆手關閉；輕按則保持開啟，再按一下關閉。`PRICENOTE` 是售價旁的註明（價單號數、日期及官方連結，HTML），在「平面圖」頁籤、「比較」表及手機速覽顯示；`TABS.F` 是平面圖的示意圖聲明。格式見下一節。
- `site.json` 選用欄位：`s:2`（只在「日後」情景出現的地盤）、`v:1`（只在畫面顯示，不計入風及日照，例如露台）。
- `text`：`title`、`mark`、`h2`、`lede`、`figs`、`notes`、`src`、`srcbox`（HTML 片段，左欄及「來源」面板）。
- `links`（選用）：頁籤內的連結，例如 YOHO 的 10 章報告。

### flats.json 及 plans/（選用）
`flats.json`：
- `meta`：`price_list`、`price_list_date`、`brochure_date`、`floors`（`[最低, 最高]` 樓層，頁面的滑桿按此設定）等。
- `units`：鍵名必須與 `multi.json` 的 `units` 一致（例如 `1B-C`）。每個單位：
  - `plan`：平面圖路徑，相對於單位資料夾，例如 `plans/1B-C.svg`。
  - `az`、`face`：朝向，須與 `multi.json` 相同。
  - `saleable_sqft`／`saleable_sqm`、`balcony_*`、`utility_*`：面積；實用面積已包括露台及工作平台。
  - `rooms_m`：房間尺寸（米，`[闊, 深]`），沒有資料寫 `null`，頁面顯示「–」。
  - `bath_window`、`br2_beside_lift`：`true`／`false`。
  - `price`、`psf`：逐層售價及呎價，由 `meta.floors[0]` 樓起順序排列。Hemma Sky 的 `price[0]` 是 1 樓，`price[39]` 是 40 樓。

`plans/<單位>.svg`：按售樓說明書量度重繪的示意圖，以 inline 方式插入。顏色由 `viewer.html` 的 CSS 變數 `--fp-floor`、`--fp-bed`、`--fp-wet`、`--fp-bal`、`--fp-wall`、`--fp-line`、`--fp-glass`、`--fp-ink`、`--fp-ink2` 控制（深色、淺色各一組）。各圖的 class 名稱相同，所以頁面同一時間只插入一張。

改價單時：
1. 更新 `flats.json` 每個單位的 `price`、`psf`，以及 `meta` 的 `price_list`、`price_list_date`。
2. 更新 `unit.json` 的 `config.PRICENOTE` 和 `text.srcbox`「平面圖及售價」一節的價單號數及日期。
3. 檢查 `price`、`psf` 的長度等於樓層數，售價 ÷ 實用面積與呎價相差不超過 1 元，並抽查數個單位對照價單。

售樓說明書、價單 PDF 及售樓圖則原圖不可放入 repo。

## 新增單位流程（詳見 pipeline/SKILL.md）
1. **建立資料夾**：例如 `<屋苑>-<座>-<樓層室>/`，複製 `pipeline/config.example.json` 為 `config.json`，填入坐標、窗位置、樓層。
2. **跑 pipeline**：`01_buildings.py` → `02_osm.py` → `03_climate.py` → `04_lbm2d.py` → `05_lbm3d.py <deg>`，把 `site.json`、`wind.json`、`env.json`、`w3d.json`、`w3d_<deg>.json` 放入資料夾。
3. **寫 unit.json**：複製現有單位的 `unit.json` 修改 `config` 及 `text`。
4. **在 units.json 加一個頁籤**：`{"id":"…","tab":"<屋苑英文名>","unit":"<座數樓層室號>","dir":"<資料夾>"}`，例如 `{"id":"yoho-3-29h","tab":"Yoho Town","unit":"3座29H","dir":"yoho-town-3-29h"}`。頁籤只顯示 `tab`；同一屋苑有兩個或以上單位時，頁籤自動顯示為「tab unit」（例如「Yoho Town 7座2E」）。瀏覽器標題用「tab unit｜單位環境推演」。`id` 決定 `?u=` 網址，定了不要改。
5. 執行 `python3 pipeline/07_shot_tabs.py . out` 截圖檢查每個頁籤（桌面及手機），確認沒有頁面錯誤及文字溢出。

## 數據來源
地政總署 3D-BIT00、OpenStreetMap（ODbL）、香港天文台每日盛行風向、規劃署 Site Wind Availability Data。模擬屬示意，不等同 CFD 或風洞試驗，亦非估價或投資建議。個人出價資料不放入本 repo；頁面只可顯示公開價單的售價，現時只限 Hemma Sky。

## 共用數據
- `data/hko/daily_LFS_PDIR_ALL.csv`：香港天文台流浮山每日盛行風向（1985-11 至 2026-11，2026-12-21 下載）。元朗一帶單位可直接沿用。
- VRML 3D 模型壓縮檔體積大，不放入 repo；需要時按 SKILL.md 的連結下載。

## 協作約定
- 每個單位資料夾由一個工作階段負責；其他工作請在新分支進行並開 PR。
