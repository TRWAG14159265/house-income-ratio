#!/usr/bin/env python3
"""Build interactive 北北基宜 房價所得比地圖 dashboard.

Joins:
- data/income_districts.parquet (+ optional data/income_villages.parquet)
- ../real-estate-tracker/data/sales.parquet
Outputs:
- data/dashboard.html & docs/index.html
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

CITY_ORDER = ["台北市", "新北市", "基隆市", "宜蘭縣", "桃園市"]

DISTRICT_COORDS: dict[str, tuple[float, float]] = {
    "台北市|中正區": (25.0324, 121.5182), "台北市|大同區": (25.0635, 121.5130),
    "台北市|中山區": (25.0685, 121.5335), "台北市|松山區": (25.0598, 121.5576),
    "台北市|大安區": (25.0268, 121.5436), "台北市|萬華區": (25.0308, 121.4979),
    "台北市|信義區": (25.0306, 121.5718), "台北市|士林區": (25.0928, 121.5250),
    "台北市|北投區": (25.1318, 121.5015), "台北市|內湖區": (25.0830, 121.5904),
    "台北市|南港區": (25.0545, 121.6152), "台北市|文山區": (24.9900, 121.5700),
    "新北市|板橋區": (25.0118, 121.4590), "新北市|三重區": (25.0615, 121.4867),
    "新北市|中和區": (24.9990, 121.4995), "新北市|永和區": (25.0080, 121.5150),
    "新北市|新莊區": (25.0357, 121.4322), "新北市|新店區": (24.9678, 121.5416),
    "新北市|土城區": (24.9722, 121.4435), "新北市|蘆洲區": (25.0848, 121.4737),
    "新北市|樹林區": (24.9910, 121.4200), "新北市|汐止區": (25.0660, 121.6460),
    "新北市|鶯歌區": (24.9540, 121.3540), "新北市|三峽區": (24.9340, 121.3690),
    "新北市|淡水區": (25.1695, 121.4430), "新北市|瑞芳區": (25.1088, 121.8060),
    "新北市|五股區": (25.0840, 121.4380), "新北市|泰山區": (25.0580, 121.4310),
    "新北市|林口區": (25.0775, 121.3910), "新北市|深坑區": (25.0020, 121.6150),
    "新北市|石碇區": (24.9910, 121.6590), "新北市|坪林區": (24.9370, 121.7110),
    "新北市|三芝區": (25.2580, 121.5000), "新北市|石門區": (25.2900, 121.5660),
    "新北市|八里區": (25.1460, 121.3980), "新北市|平溪區": (25.0250, 121.7380),
    "新北市|雙溪區": (25.0330, 121.8650), "新北市|貢寮區": (25.0210, 121.9080),
    "新北市|金山區": (25.2220, 121.6370), "新北市|萬里區": (25.1770, 121.6890),
    "新北市|烏來區": (24.8650, 121.5510),
    "基隆市|仁愛區": (25.1282, 121.7418), "基隆市|信義區": (25.1275, 121.7635),
    "基隆市|中正區": (25.1475, 121.7685), "基隆市|中山區": (25.1460, 121.7310),
    "基隆市|安樂區": (25.1345, 121.7100), "基隆市|暖暖區": (25.0990, 121.7365),
    "基隆市|七堵區": (25.0965, 121.7010),
    "宜蘭縣|宜蘭市": (24.7540, 121.7540), "宜蘭縣|羅東鎮": (24.6770, 121.7670),
    "宜蘭縣|蘇澳鎮": (24.5950, 121.8420), "宜蘭縣|頭城鎮": (24.8570, 121.8230),
    "宜蘭縣|礁溪鄉": (24.8230, 121.7670), "宜蘭縣|壯圍鄉": (24.7490, 121.7870),
    "宜蘭縣|員山鄉": (24.7450, 121.7200), "宜蘭縣|冬山鄉": (24.6360, 121.7920),
    "宜蘭縣|五結鄉": (24.6850, 121.7980), "宜蘭縣|三星鄉": (24.6660, 121.6520),
    "宜蘭縣|大同鄉": (24.6200, 121.5500), "宜蘭縣|南澳鄉": (24.4620, 121.7990),
    "桃園市|桃園區": (24.9936, 121.3010), "桃園市|中壢區": (24.9537, 121.2250),
    "桃園市|平鎮區": (24.9457, 121.2183), "桃園市|八德區": (24.9310, 121.2845),
    "桃園市|楊梅區": (24.9075, 121.1458), "桃園市|蘆竹區": (25.0456, 121.2925),
    "桃園市|大溪區": (24.8805, 121.2869), "桃園市|龍潭區": (24.8648, 121.2165),
    "桃園市|龜山區": (24.9924, 121.3375), "桃園市|大園區": (25.0645, 121.1965),
    "桃園市|觀音區": (25.0358, 121.0825), "桃園市|新屋區": (24.9722, 121.1060),
    "桃園市|復興區": (24.8195, 121.3515),
}


def build_payload(income_dir: Path, sales_path: Path) -> dict:
    inc_dist = pd.read_parquet(income_dir / "income_districts.parquet")
    inc_dist["key"] = inc_dist["city"].astype(str) + "|" + inc_dist["district"].astype(str)

    sales = pd.read_parquet(sales_path)
    sales["city"] = sales["city"].astype(str).str.replace("臺", "台", regex=False)
    sales["key"] = sales["city"] + "|" + sales["district"].astype(str)
    max_year = int(sales["year"].max())

    # Pre-compute stats for multiple year ranges × building groups
    ranges = {
        "latest1": sales[sales["year"] >= max_year],
        "recent3": sales[sales["year"] >= max_year - 2],
        "all": sales,
    }
    groups = ["集合住宅", "透天厝", "全部"]

    stats_by_combo: dict[str, list[dict]] = {}
    for r_key, r_df in ranges.items():
        for g in groups:
            sub = r_df if g == "全部" else r_df[r_df["bldg_group"] == g]
            grp = sub.groupby("key").agg(
                tx_count=("net_price", "count"),
                med_price_10k=("net_price", "median"),
                med_unit=("unit_gross", "median"),
                med_ping=("gross_ping", "median"),
            )
            rows = []
            for _, inc in inc_dist.iterrows():
                k = inc["key"]
                lat, lon = DISTRICT_COORDS.get(k, (None, None))
                srow = grp.loc[k] if k in grp.index else None
                tx_n = int(srow["tx_count"]) if srow is not None else 0
                med_p = round(float(srow["med_price_10k"]), 1) if srow is not None and pd.notna(srow["med_price_10k"]) and tx_n >= 3 else None
                med_u = round(float(srow["med_unit"]), 2) if srow is not None and pd.notna(srow["med_unit"]) and tx_n >= 3 else None
                med_ping = round(float(srow["med_ping"]), 1) if srow is not None and pd.notna(srow["med_ping"]) and tx_n >= 3 else None
                med_inc = round(float(inc["median_10k"]), 1)
                mean_inc = round(float(inc["mean_10k"]), 1)
                ratio_med = round(med_p / med_inc, 2) if (med_p is not None and med_inc > 0) else None
                ratio_mean = round(med_p / mean_inc, 2) if (med_p is not None and mean_inc > 0) else None
                rows.append({
                    "key": k,
                    "city": inc["city"],
                    "district": inc["district"],
                    "lat": lat,
                    "lon": lon,
                    "households": int(inc["households"]) if pd.notna(inc["households"]) else None,
                    "med_inc_10k": med_inc,
                    "mean_inc_10k": mean_inc,
                    "tx_count": tx_n,
                    "med_price_10k": med_p,
                    "med_unit": med_u,
                    "med_ping": med_ping,
                    "ratio_med": ratio_med,
                    "ratio_mean": ratio_mean,
                })
            rows.sort(key=lambda x: (CITY_ORDER.index(x["city"]) if x["city"] in CITY_ORDER else 99, -(x["ratio_med"] or 0)))
            stats_by_combo[f"{r_key}|{g}"] = rows

    # Top/Bottom 15 villages by median income (ALL + per city, >= 100 households)
    vil_path = income_dir / "income_villages.parquet"
    villages_by_city: dict[str, dict[str, list[dict]]] = {}
    if vil_path.exists():
        vdf_all = pd.read_parquet(vil_path)
        vdf_all = vdf_all[vdf_all["households"].fillna(0) >= 100].copy()
        cols = ["city", "district", "village", "households", "median_10k", "mean_10k"]
        for c_key in ["ALL"] + CITY_ORDER:
            sub_v = vdf_all if c_key == "ALL" else vdf_all[vdf_all["city"] == c_key]
            sub_v = sub_v.sort_values("median_10k", ascending=False)
            villages_by_city[c_key] = {
                "top": sub_v.head(15)[cols].to_dict(orient="records"),
                "bottom": sub_v.tail(15).sort_values("median_10k")[cols].to_dict(orient="records"),
            }

    return {
        "max_year": max_year,
        "min_year": int(sales["year"].min()),
        "district_count": len(inc_dist),
        "stats": stats_by_combo,
        "villages_by_city": villages_by_city,
    }


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-Hant" data-theme="light">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>北北基宜桃 房價所得比地圖</title>
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'%3E%3Ctext y='.9em' font-size='88'%3E%F0%9F%92%B0%3C/text%3E%3C/svg%3E" />
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.4/dist/chart.umd.min.js"></script>
  <style>
    :root { --bg:#f4f6f9;--surface:#fff;--surface2:#f8fafc;--border:#e5e7eb;--text:#111827;--muted:#6b7280;--accent:#2563eb;--grid:rgba(15,23,42,.08); }
    html[data-theme="dark"] { --bg:#0b1120;--surface:#111827;--surface2:#1e293b;--border:#263348;--text:#f3f4f6;--muted:#9ca3af;--accent:#60a5fa;--grid:rgba(148,163,184,.16); }
    *{box-sizing:border-box}
    body{margin:0;font-family:'Segoe UI','Microsoft JhengHei',system-ui,sans-serif;background:var(--bg);color:var(--text);line-height:1.5}
    .wrap{max-width:1240px;margin:0 auto;padding:18px 16px 40px}
    header{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px;margin-bottom:16px}
    h1{margin:0;font-size:24px}.sub{font-size:12.5px;color:var(--muted);margin-top:2px}
    .controls{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:14px}
    button,select{font:inherit;font-size:13px;padding:6px 12px;border-radius:8px;border:1px solid var(--border);background:var(--surface);color:var(--text);cursor:pointer}
    button.active{background:var(--accent);color:#fff;border-color:var(--accent)}
    .card{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:14px 16px;margin-bottom:16px}
    .kpi-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px;margin-bottom:16px}
    .kpi{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:12px 14px}
    .kpi .lbl,.kpi .note{font-size:12px;color:var(--muted)}.kpi .val{font-size:22px;font-weight:700;margin:2px 0}
    .grid-2{display:grid;grid-template-columns:repeat(auto-fit,minmax(380px,1fr));gap:16px}
    #map{height:440px;border-radius:10px;border:1px solid var(--border)}
    html[data-theme="dark"] .leaflet-tile-pane{filter:invert(100%) hue-rotate(180deg) brightness(92%) contrast(92%)}
    .chart-wrap{position:relative;height:440px;width:100%}
    .legend{display:flex;flex-wrap:wrap;gap:10px;font-size:12px;color:var(--muted);margin-top:8px}
    .dot{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:4px}
    table{width:100%;border-collapse:collapse;font-size:13px}
    th,td{padding:8px 10px;border-bottom:1px solid var(--border);text-align:right;white-space:nowrap}
    th:first-child,td:first-child,th:nth-child(2),td:nth-child(2){text-align:left}
    th{background:var(--surface2);color:var(--muted);cursor:pointer;user-select:none;position:sticky;top:0}
    th:hover{color:var(--accent)}
    .table-scroll{max-height:460px;overflow:auto;border:1px solid var(--border);border-radius:10px}
    .badge{display:inline-block;padding:2px 8px;border-radius:999px;font-size:12px;font-weight:600;color:#fff}
    footer{text-align:center;font-size:12px;color:var(--muted);margin-top:16px}
  </style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>💰 北北基宜桃 房價所得比地圖</h1>
      <div class="sub">交叉比對：內政部實價登錄（住宅總價中位數）÷ 財政部綜合所得稅（家戶所得中位數）</div>
    </div>
    <button id="themeBtn" onclick="toggleTheme()">🌙 深色</button>
  </header>

  <div class="controls">
    <button class="city-btn active" data-city="ALL" onclick="setCity('ALL')">全部 5 縣市</button>
    <button class="city-btn" data-city="台北市" onclick="setCity('台北市')">台北市</button>
    <button class="city-btn" data-city="新北市" onclick="setCity('新北市')">新北市</button>
    <button class="city-btn" data-city="基隆市" onclick="setCity('基隆市')">基隆市</button>
    <button class="city-btn" data-city="宜蘭縣" onclick="setCity('宜蘭縣')">宜蘭縣</button>
    <button class="city-btn" data-city="桃園市" onclick="setCity('桃園市')">桃園市</button>
    <select id="rangeSel" onchange="render()">
      <option value="latest1">實價登錄：最新年度</option>
      <option value="recent3" selected>實價登錄：近 3 年</option>
      <option value="all">實價登錄：全部年度</option>
    </select>
    <select id="groupSel" onchange="render()">
      <option value="集合住宅" selected>建物：集合住宅</option>
      <option value="透天厝">建物：透天厝</option>
      <option value="全部">建物：全部</option>
    </select>
  </div>

  <div class="kpi-grid" id="kpiGrid"></div>

  <div class="grid-2">
    <div class="card">
      <div style="font-weight:600;margin-bottom:8px;">🗺️ 各行政區房價所得比地圖（NLSC 通用電子地圖）</div>
      <div id="map"></div>
      <div class="legend">
        <span><i class="dot" style="background:#059669"></i>≤ 8 倍（較易負擔）</span>
        <span><i class="dot" style="background:#eab308"></i>8–12 倍</span>
        <span><i class="dot" style="background:#f97316"></i>12–16 倍</span>
        <span><i class="dot" style="background:#dc2626"></i>&gt; 16 倍（壓力極高）</span>
      </div>
    </div>
    <div class="card">
      <div style="font-weight:600;margin-bottom:8px;">📈 家戶所得中位數 vs. 住宅總價中位數（氣泡＝房價所得比）</div>
      <div class="chart-wrap"><canvas id="scatterChart"></canvas></div>
    </div>
  </div>

  <div class="card">
    <div style="font-weight:600;margin-bottom:8px;">📋 行政區明細表（點擊欄位標題可排序）</div>
    <div class="table-scroll">
      <table>
        <thead>
          <tr>
            <th onclick="sortBy('city')">縣市</th>
            <th onclick="sortBy('district')">行政區</th>
            <th onclick="sortBy('ratio_med')">房價所得比(中位數)</th>
            <th onclick="sortBy('ratio_mean')">房價所得比(平均數)</th>
            <th onclick="sortBy('med_price_10k')">總價中位數(萬)</th>
            <th onclick="sortBy('med_inc_10k')">年所得中位數(萬)</th>
            <th onclick="sortBy('mean_inc_10k')">年所得平均(萬)</th>
            <th onclick="sortBy('med_unit')">單價(萬/坪)</th>
            <th onclick="sortBy('households')">納稅戶數</th>
            <th onclick="sortBy('tx_count')">交易筆數</th>
          </tr>
        </thead>
        <tbody id="tblBody"></tbody>
      </table>
    </div>
  </div>

  <div class="grid-2" id="villageSection" style="display:none;">
    <div class="card">
      <div id="topVilTitle" style="font-weight:600;margin-bottom:8px;">🏆 北北基宜 所得中位數最高 Top 15 村里（≥100戶）</div>
      <div class="table-scroll"><table><thead><tr><th>縣市</th><th>行政區</th><th>村里</th><th>中位數(萬)</th><th>平均(萬)</th><th>戶數</th></tr></thead><tbody id="topVilBody"></tbody></table></div>
    </div>
    <div class="card">
      <div id="botVilTitle" style="font-weight:600;margin-bottom:8px;">📍 北北基宜 所得中位數最低 Top 15 村里（≥100戶）</div>
      <div class="table-scroll"><table><thead><tr><th>縣市</th><th>行政區</th><th>村里</th><th>中位數(萬)</th><th>平均(萬)</th><th>戶數</th></tr></thead><tbody id="botVilBody"></tbody></table></div>
    </div>
  </div>

  <footer>資料來源：內政部不動產交易實價查詢服務網、財政部財政資訊中心綜所稅統計專冊（課稅所得，不含免稅及分離課稅所得）</footer>
</div>
<script>
const PAYLOAD = __PAYLOAD__;
let curCity = 'ALL', sortKey = 'ratio_med', sortAsc = false;
let map, markerLayer, scatterChart;

(function(){ const s=localStorage.getItem('hir_theme')||'light'; document.documentElement.setAttribute('data-theme',s); updateThemeBtn(); })();
function toggleTheme(){ const n=document.documentElement.getAttribute('data-theme')==='dark'?'light':'dark'; document.documentElement.setAttribute('data-theme',n); localStorage.setItem('hir_theme',n); updateThemeBtn(); renderScatter(getRows()); }
function updateThemeBtn(){ document.getElementById('themeBtn').textContent=document.documentElement.getAttribute('data-theme')==='dark'?'☀️ 淺色':'🌙 深色'; }
function cssVar(n){ return getComputedStyle(document.documentElement).getPropertyValue(n).trim(); }
function ratioColor(r){ if(r==null) return '#9ca3af'; if(r<=8) return '#059669'; if(r<=12) return '#eab308'; if(r<=16) return '#f97316'; return '#dc2626'; }
function fmt(n,d=1){ return n==null?'-':Number(n).toLocaleString('en-US',{maximumFractionDigits:d}); }

function initMap(){
  map = L.map('map').setView([25.02, 121.58], 10);
  L.tileLayer('https://wmts.nlsc.gov.tw/wmts/EMAP/default/GoogleMapsCompatible/{z}/{y}/{x}', {
    attribution: '&copy; 國土測繪中心 NLSC', maxZoom: 18
  }).addTo(map);
  markerLayer = L.layerGroup().addTo(map);
}

function setCity(c){
  curCity = c;
  document.querySelectorAll('.city-btn').forEach(b=>b.classList.toggle('active', b.dataset.city===c));
  render();
}
function sortBy(k){
  if(sortKey===k) sortAsc=!sortAsc; else { sortKey=k; sortAsc=(k==='city'||k==='district'); }
  renderTable(getRows());
}
function getRows(){
  const key = document.getElementById('rangeSel').value + '|' + document.getElementById('groupSel').value;
  let rows = (PAYLOAD.stats[key] || []).slice();
  if(curCity !== 'ALL') rows = rows.filter(r => r.city === curCity);
  return rows;
}
function render(){
  const rows = getRows();
  renderKpis(rows);
  renderMap(rows);
  renderScatter(rows);
  renderTable(rows);
  renderVillages();
}
function renderKpis(rows){
  const valid = rows.filter(r => r.ratio_med != null);
  const avgRatio = valid.length ? (valid.reduce((a,r)=>a+r.ratio_med,0)/valid.length).toFixed(2) : '-';
  const sorted = valid.slice().sort((a,b)=>b.ratio_med-a.ratio_med);
  const hi = sorted[0], lo = sorted[sorted.length-1];
  const avgInc = rows.length ? (rows.reduce((a,r)=>a+r.med_inc_10k,0)/rows.length).toFixed(1) : '-';
  document.getElementById('kpiGrid').innerHTML = `
    <div class="kpi"><div class="lbl">平均房價所得比（各區簡單平均）</div><div class="val">${avgRatio} 倍</div><div class="note">共 ${valid.length} 個有效行政區</div></div>
    <div class="kpi"><div class="lbl">壓力最高行政區</div><div class="val" style="color:#dc2626">${hi?hi.district:'-'}</div><div class="note">${hi?hi.city+'・'+hi.ratio_med+' 倍':'-'}</div></div>
    <div class="kpi"><div class="lbl">相對最易負擔行政區</div><div class="val" style="color:#059669">${lo?lo.district:'-'}</div><div class="note">${lo?lo.city+'・'+lo.ratio_med+' 倍':'-'}</div></div>
    <div class="kpi"><div class="lbl">各區年所得中位數平均</div><div class="val">${avgInc} 萬</div><div class="note">綜所稅申報核定資料</div></div>
  `;
}
function renderMap(rows){
  markerLayer.clearLayers();
  const pts = [];
  rows.forEach(r => {
    if(r.lat==null || r.lon==null || r.ratio_med==null) return;
    pts.push([r.lat, r.lon]);
    const color = ratioColor(r.ratio_med);
    const radius = Math.max(8, Math.min(24, r.ratio_med * 1.1));
    L.circleMarker([r.lat, r.lon], { radius, color:'#fff', weight:1.5, fillColor:color, fillOpacity:0.82 })
      .bindPopup(`<b>${r.city} ${r.district}</b><br>房價所得比：<b>${r.ratio_med} 倍</b>（平均數基準 ${r.ratio_mean} 倍）<br>總價中位數：${fmt(r.med_price_10k)} 萬元<br>年所得中位數：${fmt(r.med_inc_10k)} 萬元<br>單價中位數：${fmt(r.med_unit,2)} 萬/坪<br>交易筆數：${fmt(r.tx_count,0)} 筆`)
      .addTo(markerLayer);
  });
  if(pts.length) map.fitBounds(pts, { padding:[28,28], maxZoom:12 });
}
function renderScatter(rows){
  if(scatterChart) scatterChart.destroy();
  const valid = rows.filter(r => r.ratio_med != null);
  scatterChart = new Chart(document.getElementById('scatterChart'), {
    type: 'bubble',
    data: {
      datasets: [{
        label: '行政區',
        data: valid.map(r => ({ x:r.med_inc_10k, y:r.med_price_10k, r:Math.max(5, Math.min(18, r.ratio_med*0.85)), meta:r })),
        backgroundColor: valid.map(r => ratioColor(r.ratio_med) + 'BB'),
        borderColor: valid.map(r => ratioColor(r.ratio_med)),
      }]
    },
    options: {
      responsive:true, maintainAspectRatio:false,
      plugins:{
        legend:{ display:false },
        tooltip:{ callbacks:{ label: ctx => { const m=ctx.raw.meta; return `${m.city}${m.district}：所得 ${m.med_inc_10k} 萬 / 房價 ${m.med_price_10k} 萬（${m.ratio_med} 倍）`; } } }
      },
      scales:{
        x:{ title:{ display:true, text:'年家戶所得中位數 (萬元)', color:cssVar('--muted') }, ticks:{ color:cssVar('--muted') }, grid:{ color:cssVar('--grid') } },
        y:{ title:{ display:true, text:'住宅總價中位數 (萬元)', color:cssVar('--muted') }, ticks:{ color:cssVar('--muted') }, grid:{ color:cssVar('--grid') } }
      }
    }
  });
}
function renderTable(rows){
  const sorted = rows.slice().sort((a,b) => {
    const va = a[sortKey], vb = b[sortKey];
    if(va==null && vb==null) return 0; if(va==null) return 1; if(vb==null) return -1;
    if(typeof va==='string') return sortAsc ? va.localeCompare(vb,'zh-Hant') : vb.localeCompare(va,'zh-Hant');
    return sortAsc ? va-vb : vb-va;
  });
  document.getElementById('tblBody').innerHTML = sorted.map(r => `
    <tr>
      <td>${r.city}</td>
      <td><b>${r.district}</b></td>
      <td>${r.ratio_med!=null?`<span class="badge" style="background:${ratioColor(r.ratio_med)}">${r.ratio_med} 倍</span>`:'-'}</td>
      <td>${r.ratio_mean!=null?r.ratio_mean+' 倍':'-'}</td>
      <td>${fmt(r.med_price_10k)}</td>
      <td>${fmt(r.med_inc_10k)}</td>
      <td>${fmt(r.mean_inc_10k)}</td>
      <td>${fmt(r.med_unit,2)}</td>
      <td>${fmt(r.households,0)}</td>
      <td>${fmt(r.tx_count,0)}</td>
    </tr>`).join('');
}
function renderVillages(){
  const group = (PAYLOAD.villages_by_city || {})[curCity] || (PAYLOAD.villages_by_city || {}).ALL;
  if(!group || !group.top || !group.top.length){
    document.getElementById('villageSection').style.display = 'none';
    return;
  }
  document.getElementById('villageSection').style.display = 'grid';
  const label = curCity === 'ALL' ? '北北基宜桃' : curCity;
  document.getElementById('topVilTitle').textContent = `🏆 ${label} 所得中位數最高 Top 15 村里（≥100戶）`;
  document.getElementById('botVilTitle').textContent = `📍 ${label} 所得中位數最低 Top 15 村里（≥100戶）`;
  const rowHtml = v => `<tr><td>${v.city}</td><td>${v.district}</td><td><b>${v.village}</b></td><td>${fmt(v.median_10k)}</td><td>${fmt(v.mean_10k)}</td><td>${fmt(v.households,0)}</td></tr>`;
  document.getElementById('topVilBody').innerHTML = group.top.map(rowHtml).join('');
  document.getElementById('botVilBody').innerHTML = group.bottom.map(rowHtml).join('');
}

initMap();
render();
</script>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--income-dir", default="data")
    parser.add_argument("--sales-parquet", default="../real-estate-tracker/data/sales.parquet")
    args = parser.parse_args()

    inc_dir = Path(args.income_dir)
    sales_path = Path(args.sales_parquet)
    if not (inc_dir / "income_districts.parquet").exists():
        raise SystemExit("找不到 data/income_districts.parquet，請先執行 python fetch_income.py")
    if not sales_path.exists():
        raise SystemExit(f"找不到 {sales_path}")

    payload = build_payload(inc_dir, sales_path)
    html = HTML_TEMPLATE.replace("__PAYLOAD__", json.dumps(payload, ensure_ascii=False))

    out_dash = inc_dir / "dashboard.html"
    out_docs = Path("docs/index.html")
    out_docs.parent.mkdir(parents=True, exist_ok=True)
    out_dash.write_text(html, encoding="utf-8")
    out_docs.write_text(html, encoding="utf-8")
    print(f"[OK] 已產生 {out_dash} ({len(html)/1024:.1f} KB) 與 {out_docs}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
