# hk-unit-analysis

香港住宅單位環境推演：大廈 3D 模型、日照、季候風及八號風球氣流（2D／3D Lattice Boltzmann）。

## 結構
| 資料夾 | 內容 |
|---|---|
| `pipeline/` | 數據處理及模擬程式（01–06）、`config.example.json`、`SKILL.md`（完整流程、下載連結、已知陷阱） |
| `shared/airflow_page.html` | 氣流頁模板；開頭「SITE CONFIG」區塊為每個單位需要修改的設定 |
| `yoho-town-3-29h/` | YOHO Town 3座29H：氣流頁（立體／切面／日照）及 `report/` 10 章報告 |
| `greenfields-2-5f/` | 雍翠豪園 2座5F：氣流頁及 `config.json` |
| `hop-yick-house-7g/` | 合益大廈 7G（元朗合財街33號）：氣流頁及 `config.json`；西向單位，修正了過時的 L1 大廈高度 |

每個單位資料夾內的 `index.html` 與 json 數據放在同一層，用任何靜態伺服器開啟即可（`python3 -m http.server`）。

## 新增單位流程（摘要，詳見 pipeline/SKILL.md）
1. 複製 `pipeline/config.example.json` 為新資料夾的 `config.json`，填入坐標、窗位置、樓層。
2. 依次執行 `01_buildings.py` → `02_osm.py` → `03_climate.py` → `04_lbm2d.py` → `05_lbm3d.py <deg>`。
3. 複製 `shared/airflow_page.html` 為 `index.html`，修改 SITE CONFIG 及左欄文字。
4. 用 `06_shot.py` 截圖檢查桌面及手機版。

## 數據來源
地政總署 3D-BIT00、OpenStreetMap（ODbL）、香港天文台每日盛行風向、規劃署 Site Wind Availability Data。模擬屬示意，不等同 CFD 或風洞試驗，亦非估價或投資建議。出價資料不放入本 repo。

## 共用數據
- `data/hko/daily_LFS_PDIR_ALL.csv`：香港天文台流浮山每日盛行風向（1985-11 至 2026-11，2026-12-21 下載）。元朗一帶單位可直接沿用。
- VRML 3D 模型壓縮檔體積大，不放入 repo；需要時按 SKILL.md 的連結下載。

## 協作約定
- 每個單位資料夾由一個工作階段負責；其他工作請在新分支進行並開 PR。
