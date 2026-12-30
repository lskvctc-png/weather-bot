# Weather Bot 狀態總表 (STATE.md)
最後更新：2026-12-30

## 1. 目前進度
- [x] `fetch_polymarket_weather.py` 已接通 Gamma API（`"w"` 覆寫模式），6 城 × D0/D1 共 12 條盤口全部 `[PM OK]`。
- [x] `.github/workflows/weather_log.yml` 已自動化執行抓盤口同對數。
- [x] `scan_and_log.py` 維持放寬測試門檻（`spread <= 2.5 and gap_buckets >= 0.5 and pm["price"] < 0.99`），現正儲樣本。
- [x] 成功自動建立並寫入 `paper_trades.csv`，首批已累積 **6 條 `PENDING` 紀錄**（NYC D0、London D1、Seoul D1、Chicago D0/D1、Paris D0）。
- [ ] **待辦（下一步）**：每日自動跑數據儲樣本；待 `2026-12-30` / `2026-12-31` 盤口結算後，覆盤實際最高溫並補上 `status` 同 `pnl_usd`（或遲啲加自動結算腳本）。

## 2. 城市名單（共 6 個）
| 城市 | 氣象站 | 單位 | 時區 | Slug 名稱 | 狀態 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| NYC | KLGA | °F | America/New_York | nyc | `[PM OK]` |
| London | EGLC | °C | Europe/London | london | `[PM OK]` |
| Seoul | RKSI | °C | Asia/Seoul | seoul | `[PM OK]` |
| Tokyo | RJTT | °C | Asia/Tokyo | tokyo | `[PM OK]` |
| Chicago | KORD | °F | America/Chicago | chicago | `[PM OK]` |
| Paris | LFPG | °C | Europe/Paris | paris | `[PM OK]` |

## 3. 核心檔案用途
- `.github/workflows/weather_log.yml`：GitHub Actions 自動排程。
- `fetch_polymarket_weather.py`：抓 Polymarket 最新盤口並寫入 `polymarket_weather_log.csv`。
- `scan_and_log.py`：讀取天氣預報同盤口對數，符合條件就寫入 `paper_trades.csv`。
- `polymarket_weather_log.csv`：最新盤口紀錄。
- `paper_trades.csv`：模擬交易紀錄（已開始自動累積）。
