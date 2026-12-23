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
| `sun.js` | 日照計算（唯一一份）：太陽位置、遮擋、每日及每月直射時數、前方樓距；`viewer.html`、`sun-compare.html` 和 YOHO 報告頁共用 |
| `sun-compare.html` | 最後一個頁籤「日照比較」（`?u=sun`）：5 個屋苑的日照、窗向和前方樓距，即時計算，不比較風、不排名次 |
| `units.json` | 頁籤順序、`id`、屋苑英文名 `tab`（頁籤名稱）、單位 `unit`、資料夾 `dir` |
| `pipeline/` | 數據處理、模擬及檢查程式（01–10）、`config.example.json`、`SKILL.md`（完整流程、下載連結、已知陷阱） |
| `yoho-town-3-29h/` | YOHO Town 3座29H：`unit.json`、數據檔及 `report/` 10 章報告（頁籤內有連結） |
| `greenfields-2-5f/` | 雍翠豪園 2座5F：`unit.json`、`config.json`、數據檔 |
| `hop-yick-house-7g/` | 合益大廈 7G（元朗合財街33號）：`unit.json`、`config.json`、數據檔；西向單位，修正了過時的 L1 大廈高度 |
| `kingswood-kenswood-12-24b/` | 嘉湖山莊 景湖居12座24B（天水圍天龍路2號）：`unit.json`、`config.json`、數據檔；客廳窗斜向東北，位於兩翼之間的凹角 |
| `hemma-sky/` | Hemma Sky 翱然（啟德沐禮街3號）：一個頁籤內 12 個候選單位 × 4 個樓層；`multi.json` 存放各單位的風速比、日照及前方樓距；分「現況／日後」兩個情景；`flats.json` 及 `plans/` 存放平面圖、面積及樓層售價 |

### 首屏內容
目標是一打開頁面，就粗略明白單位的日照和風。日照只靠幾何計算，比風可靠，所以放在前面。
- **單一單位頁（YOHO、雍翠、合益、景湖居）**：引言第一句是日照結論，三個重點是夏至／冬至直射時數、夏季南風時的通風分級、窗戶離地或前方樓距。前兩個重點和日照句子由 `viewer.html` 計算（`sunText()` 及 `lvl()`），**不要在 `unit.json` 手寫時數或分級**；`text.figs` 只寫第三個重點，`text.h2` 要同時提到日照和風。
- **西斜**：指夏至 14:00 後有 1 小時或以上直射陽光。時段是首次至最後一次直射，中間可能中斷。Hemma Sky 的客廳以計入上層露台後的時數判斷；客廳不足 1 小時而睡房達標的，標題寫「睡房有西斜」（`viewer.html` 的 `westM()`，日照比較頁用同一規則）。
- **多單位頁（Hemma Sky）**：標題、引言和三個重點全部由 `panelM()` 按所選單位產生，次序同樣是日照先、風後；日照數字取自 `multi.json`。
- **手機版**：標題和三個重點排在 3D 圖上方；底部不再重複列出 7 個風向（桌面版保留）。在立體圖上，上下掃是捲動頁面，左右掃是旋轉，兩指是縮放。手機打橫時，頂部按鈕會隨頁面捲走。
- **手提電腦**：視窗較小時，文字不再按比例縮到看不清（視窗闊 1280 px 或以上時最少約 10 px），改用較緊湊的版面，左右兩欄可以捲動。
- **快捷鍵**：← → 轉風向、空白鍵自動播放、F 全螢幕、Esc 關閉「來源」。焦點在按鈕或滑桿時，按鍵只控制該按鈕或滑桿。
- **操作**：在「日照」按風向會返回風的畫面；自行轉過的視角會保留，直至按「重設視角」、轉單位或轉模式；明暗模式會記住。
- **預設個案**：所有頁籤開頁都是「夏季南風 180°」（規劃署數據的夏季主要風向）；「夏季西南風 215°」只作對照。
- **計算次序**：日照時數只需要 `site.json` 和 `sun.js`，所以先於 3D 圖出現；3D 圖載入失敗時仍會顯示。

### 每月日照圖
右欄的「每月日照」（Hemma Sky 為「日照」）分頁列出每扇窗 12 個月、每小時的直射分鐘數，右邊是當日總時數。按「日照」模式會自動切換到這一頁。
- 每月取約 21 日；3 月、6 月、9 月、12 月用春分、夏至、秋分、冬至當日，所以與首屏的時數必然一致。
- 每次由 `sun.js` 即時計算，沒有另外儲存數據。Hemma Sky 會按所選單位、樓層及「現況／日後」重新計算。

### 日照計算規則（`sun.js`）
NOAA 太陽位置公式；每 5 分鐘一格，05:30 至 20:00；取樣點在窗外 0.6 米；太陽仰角高於 1°，並與窗面夾角大於約 12° 才計算。假設全日晴天，未計露台、窗簷、冷氣機罩、樹木和山。**不要在其他頁面另寫一份**：YOHO 報告以前有自己的一份，由於取樣點不同，而且計算時大廈未放到正確的地面高度，夏至客廳直射算成 5.3 小時；正確是 4.9 小時。

### 載入失敗
three.js 或數據檔（`sun.js`、`site.json`、`wind.json`、`env.json`、`unit.json`、`multi.json`、`flats.json`）載入失敗時，頁面顯示中文錯誤訊息及「重試」按鈕，文字說明和「來源」面板仍可使用；超過 20 秒未完成亦會提示。程式在 `viewer.html` 的 `getJ()`、`say()`、`loadFail()`。YOHO 報告頁和日照比較頁亦有同樣的提示；報告頁只有頂部的立體模型需要 three.js，其他章節不受影響。three.js 用動態 `import()` 載入，不要改回靜態 `import`，否則載入失敗時整頁都不會執行。

### 風的顯示方式
這個 repo 的目的是讓用家粗略了解單位的風和日照。所有風速計算都未通過風洞驗證，所以頁面不顯示風速數字，只顯示三級：
- **較通風**：每種方法（2D、3D、加密格距、OpenFOAM）的窗前風速比都達 0.20 或以上。
- **偏靜**：每種方法都少於 0.20。
- **不確定**：各方法不一致。

多單位頁籤（Hemma Sky）的「夏季通風」以三個窗、兩個夏季風向的平均分組，界線為 0.10；所選樓層的 3D 和 20樓 2D 要落在同一邊，否則為「不確定」。窗戶與夏季風向相差 60° 以內而計算值低於界線的，亦列為「不確定」（例：2B座C室、E室），因為迎風面風速低不代表風壓低。這條規則只用於多單位頁籤；單一單位頁由文字說明（例：YOHO 客廳窗在凹位內，偏靜有幾何原因）。八號風球只列出窗戶正面迎哪個風向（相差 60° 以內），不比較風力。

界線是按現有結果選定的，不是業界標準。規則寫在 `viewer.html` 的 `lev()`、`LT`、`GT`（YOHO 報告頁另有一份 `lev()`）。原始風速比收在「來源」面板的「技術資料」。頁頂提示寫在 `viewer.html` 的 `#warn`（YOHO 報告頁另有一行），通過驗證前不要移除。

各單位資料夾內的 `index.html` 只是轉址到 `../?u=<id>`，保留舊連結。本機預覽：在 repo 根目錄執行 `python3 -m http.server`，開 `http://localhost:8000/`。

### unit.json 格式
- `config`：`TID`（大廈 id → 標籤，如 `"3座"`）、`ME`（單位所在大廈標籤）、`HY`（窗台離地米數）、`WN`／`WW`（兩個窗位，local E,N 米）、`NEAR`、`LATLON`、`UNIT`、`EST`（`[[名稱, {deg:{窗鍵名:風速比}}], …]`，除 2D 以外所有方法的窗前風速比，鍵名同 `KEYS`；連同 `wind.json` 的 2D 一起決定分級，並列於「技術資料」）、`GRID`（規劃署網格）、`TABS`（右欄三個圖示的說明）。
- 選用：`MAIN`（首屏以哪個窗為主，0 為第一個、1 為第二個，預設 0；雍翠為 1，即主人房西窗）、`WL`（兩個窗的名稱，預設北窗／西窗）、`SX`（只計日照、沒有風結果的其他窗：`[{"n":名稱,"p":[E,N],"v":法線}]`，例如雍翠客廳；會加入日照句子、第一個重點、每月日照和日照比較頁）、`WNV`（窗面法線）、`KEYS`（wind.json／w3d 探測點的鍵名，預設 `["N","W"]`）、`WBOX`、`AZ0`（預設視角方位）、`PINLIFT`、`DETLAB`、`DETTOWER`、`SECDX`、`SECLAB`、`SECGAP`、`GAPTXT`（剖面圖下方氣流方向的五句文字，預設為「窄縫」字眼；沒有窄縫的單位要改寫）、`ACCLAB`（加速位置的標籤，預設「窄縫／角隅加速」）。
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
5. 執行 `python3 pipeline/09_check_files.py` 及 `python3 pipeline/07_shot_tabs.py . out`，確認沒有問題（詳見「自動檢查」）。

## 數據來源
地政總署 3D-BIT00、OpenStreetMap（ODbL）、香港天文台每日盛行風向、規劃署 Site Wind Availability Data。模擬屬示意，不等同 CFD 或風洞試驗，亦非估價或投資建議。個人出價資料不放入本 repo；頁面只可顯示公開價單的售價，現時只限 Hemma Sky。

## 共用數據
- `data/hko/daily_LFS_PDIR_ALL.csv`：香港天文台流浮山每日盛行風向（1985-11 至 2026-11，2026-12-21 下載）。元朗一帶單位可直接沿用。
- VRML 3D 模型壓縮檔體積大，不放入 repo；需要時按 SKILL.md 的連結下載。

## 自動檢查
開 PR 時，GitHub Actions（`.github/workflows/site-checks.yml`）會執行以下檢查，任何一項不過就顯示紅叉。截圖可在該次執行的 Artifacts 下載，保留 7 天。
| 程式 | 檢查內容 |
|---|---|
| `pipeline/09_check_files.py` | `units.json`、`unit.json` 引用的檔案及報告頁讀取的檔案都存在；JSON 格式正確；`flats.json` 的 `price`、`psf` 長度等於樓層數 |
| `pipeline/10_check_sun.mjs` | `sun.js` 的結果與已公布的時數相同；Hemma Sky 1,152 組日照和 288 個前方樓距與 `multi.json`（由 `08_multi.py` 另外計算）完全相同。改了某單位的窗位或大廈模型後，要更新檔內的 `REF` |
| `pipeline/07_shot_tabs.py` | 每個頁籤的桌面版（1600×900）和手機版（390×844）、7 個風向：沒有程式錯誤和文字溢出；首屏、窗前說明和圖上標籤沒有風速比數字；標題的西斜結論與計算結果一致；手機版窗戶標籤沒有被切掉；每月日照圖完整，並與首屏時數一致；切換頁籤正常。另檢查日照比較頁和報告頁，包括報告頁在 three.js 載入失敗時有沒有提示、章節按鈕能否到達該章。最後模擬用家操作（手提電腦 1366×650 及手機）：文字大小、快捷鍵、日照模式按風向、關閉「來源」、手指捲動 |

在自己電腦執行 `07_shot_tabs.py`：先裝 Playwright（Python）及 `npm i --no-save three@0.160.0`，或用環境變數 `THREE_DIR` 指定 three.js 位置，`CHROME` 指定瀏覽器。版本要與 `viewer.html` 相同。

## 協作約定
- 每個單位資料夾由一個工作階段負責；其他工作請在新分支進行並開 PR。
