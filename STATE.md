# Weather Bot 狀態總表 (STATE.md)
最後更新：2026-12-30

## 1. 目前進度
- [x] `fetch_polymarket_weather.py` 已接通 Gamma API，並改為 `"w"` 覆寫模式，成功抓到 NYC、London、Seoul 嘅 D0/D1 盤口（6 個 key 全部對齊）。
- [x] `.github/workflows/weather_log.yml` 已加入執行 `fetch_polymarket_weather.py` 嘅步驟。
- [x] `scan_and_log.py` 已放寬測試門檻（`spread <= 2.5 and gap_buckets >= 0.5 and pm["price"] < 0.99`），現時決定暫時維持呢組設定以便儲樣本。
- [x] 成功自動建立並寫入 `paper_trades.csv`（首批 3 條：`NYC 2026-12-30 D0`、`London 2026-12-31 D1`、`Seoul 2026-12-31 D1`，狀態 `PENDING`）。
- [ ] **待辦（下一步）**：上 Polymarket 核對有長開 `highest-temperature-in-...` 盤口嘅城市，將名單由 3 個擴充至 8 個（一次過更新 `fetch_polymarket_weather.py` 同 `scan_and_log.py`）。

## 2. 城市名單
### 現有已接通（3 個）
| 城市 | 氣象站 | 單位 | 時區 | Slug 名稱 | 狀態 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| NYC | KLGA | °F | America/New_York | nyc | `[PM OK]` |
| London | EGLC | °C | Europe/London | london | `[PM OK]` |
| Seoul | RKSI | °C | Asia/Seoul | seoul | `[PM OK]` |

### 待擴充（目標加多 5 個，共 8 個）
- 待定（建議先上 Polymarket 核對有長開 `highest-temperature-in-...` 盤口嘅城市）。

## 3. 核心檔案用途
- `.github/workflows/weather_log.yml`：GitHub Actions 自動排程。
- `fetch_polymarket_weather.py`：去 Polymarket Gamma API 抓最新盤口並以 `"w"` 寫入 `polymarket_weather_log.csv`。
- `scan_and_log.py`：讀取天氣預報同 `polymarket_weather_log.csv` 做對數，符合條件就寫入 `paper_trades.csv`。
- `compare_weather_pm.py`：對數快照工具（只讀舊 CSV，唔負責抓新盤口）。
- `polymarket_weather_log.csv`：最新盤口紀錄。
- `paper_trades.csv`：模擬交易紀錄（已開始自動寫入）。
