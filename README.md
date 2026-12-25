# 北北基宜 房價所得比地圖（House Price-to-Income Ratio）

交叉比對 **內政部實價登錄（`real-estate-tracker`）** 與 **財政部綜合所得稅各縣市鄉鎮村里統計分析表**，呈現台北市、新北市、基隆市、宜蘭縣共 59 個行政區的購屋壓力地圖。

## 快速開始

1. 前往 [政府資料開放平臺 (data.gov.tw)](https://data.gov.tw/) 搜尋並下載最新年度 CSV：
   **`綜稅綜合所得總額全國各縣市鄉鎮村里統計分析表`**
2. 將下載的 CSV 存成 `data/income_raw.csv`
3. 執行：
   ```powershell
   cd C:\Users\William\.gemini\antigravity\scratch\house-income-ratio
   python fetch_income.py
   python build_dashboard.py
   ```
4. 開啟 `data\dashboard.html`（同時也會同步產生 `docs\index.html` 可直接部署至 GitHub Pages）

## 計算說明

- **房價所得比（中位數基準）** = `該區住宅總價中位數（萬元） ÷ 該區年家戶所得中位數（萬元）`
- 財政部統計僅含**綜合所得稅申報核定之課稅所得**，未包含免稅所得、分離課稅所得與政府移轉支出。
