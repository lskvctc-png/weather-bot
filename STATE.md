# Weather Bot 狀態總表 (STATE.md)
最後更新：2026-12-30

## 1. 目前進度
- [x] `fetch_polymarket_weather.py` 已接通 Gamma API，成功抓到 NYC、London、Seoul 嘅 D0/D1 盤口（全部 `[PM OK]`）。
- [x] `.github/workflows/weather_log.yml` 已加入執行 `fetch_polymarket_weather.py` 嘅步驟。
- [ ] **待辦（下一步）**：修改 `fetch_polymarket_weather.py` 最尾寫入邏輯，將 `"a"` 改為 `"w"` 並移除 `if not file_exists:`，避免同舊 `polymarket_weather_log.csv` 欄位錯位，再跑一次 `Weather Log` 確認 `scan_and_log.py` 唔再係 `loaded poly keys: []`。
- [ ] **待辦（其後）**：確認出到第一批 `paper_trades.csv` 後，核對 Polymarket 開盤名單，將城市由 3 個擴充至 8 個。

## 2. 城市名單
### 現有已接通（3 個）
| 城市 | 氣象站 | 單位 | 時區 | Slug 名稱 | 狀態 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| NYC | KLGA | °F | America/New_York | nyc | `[PM OK]` |
| London | EGLC | °C | Europe/London | london | `[PM OK]` |
| Seoul | RKSI | °C | Asia/Seoul | seoul | `[PM OK]` |

### 待擴充（目標加多 5 個，共 8 個）
- 待定（建議先上 Polymarket 核對有長開 `highest-temperature-in-...` 盤口嘅城市，再一次過補入 `fetch_polymarket_weather.py` 同 `scan_and_log.py`）。

## 3. 核心檔案用途
- `.github/workflows/weather_log.yml`：GitHub Actions 自動排程。
- `fetch_polymarket_weather.py`：去 Polymarket Gamma API 抓最新盤口並寫入 `polymarket_weather_log.csv`。
- `scan_and_log.py`：讀取天氣預報同 `polymarket_weather_log.csv` 做對數，符合條件就寫入 `paper_trades.csv`。
- `compare_weather_pm.py`：對數快照工具（只讀舊 CSV，唔負責抓新盤口）。
- `polymarket_weather_log.csv`：最新盤口紀錄。
- `paper_trades.csv`：模擬交易紀錄。
