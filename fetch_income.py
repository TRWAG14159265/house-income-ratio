#!/usr/bin/env python3
"""Fetch & normalize 財政部「綜稅綜合所得總額全國各縣市鄉鎮村里統計分析表」CSV.

Usage:
  1. Download CSV from data.gov.tw (搜尋「綜稅綜合所得總額全國各縣市鄉鎮村里統計分析表」)
     and place it at data/income_raw.csv, then run:
       python fetch_income.py
  2. Or pass a local path / URL:
       python fetch_income.py --input path/to/file.csv
       python fetch_income.py --url "https://..."
"""

from __future__ import annotations

import argparse
import io
import re
import sys
import urllib.request
from pathlib import Path

import pandas as pd

TARGET_CITIES = {"臺北市", "台北市", "新北市", "基隆市", "宜蘭縣", "桃園市"}


def norm_city(name: str) -> str:
    s = str(name or "").strip().replace("臺", "台")
    return s


def read_csv_auto(raw_bytes: bytes) -> pd.DataFrame:
    for enc in ("utf-8-sig", "utf-8", "cp950", "big5"):
        try:
            text = raw_bytes.decode(enc)
            df = pd.read_csv(io.StringIO(text), dtype=str)
            if len(df.columns) >= 4:
                return df
        except Exception:
            continue
    raise ValueError("無法解析 CSV 編碼（已嘗試 UTF-8 / Big5 / CP950）。")


def find_col(cols: list[str], patterns: list[str]) -> str | None:
    for pat in patterns:
        for c in cols:
            if re.search(pat, str(c).strip()):
                return c
    return None


def to_num(series: pd.Series) -> pd.Series:
    return pd.to_numeric(
        series.astype(str).str.replace(",", "", regex=False).str.strip(),
        errors="coerce",
    )


def parse_income_df(df: pd.DataFrame) -> pd.DataFrame:
    cols = [str(c).strip() for c in df.columns]
    df.columns = cols

    col_area = find_col(cols, [r"^縣市別$", r"縣市鄉鎮", r"縣市", r"區域"])
    col_dist = find_col(cols, [r"鄉鎮市區", r"鄉鎮"])
    col_vil = find_col(cols, [r"村里"])
    col_hh = find_col(cols, [r"納稅單位", r"戶數"])
    col_total = find_col(cols, [r"綜合所得總額"])
    col_mean = find_col(cols, [r"平均數", r"平均"])
    col_median = find_col(cols, [r"中位數"])
    col_q1 = find_col(cols, [r"第一分位數", r"第1分位數", r"Q1"])
    col_q3 = find_col(cols, [r"第三分位數", r"第3分位數", r"Q3"])

    if not col_median or not col_mean or not col_area:
        raise ValueError(f"找不到必要欄位，目前欄位：{cols}")

    out = pd.DataFrame()
    if col_dist:
        out["city"] = df[col_area].map(norm_city)
        out["district"] = df[col_dist].astype(str).str.strip()
        out["village"] = df[col_vil].astype(str).str.strip() if col_vil else ""
    else:
        # 常見格式：「縣市別」欄含「臺北市大安區」或「臺北市大安區」+「村里」
        area_s = df[col_area].astype(str).str.strip().str.replace("臺", "台", regex=False)
        out["city"] = area_s.str.slice(0, 3)
        out["district"] = area_s.str.slice(3).str.strip()
        out["village"] = df[col_vil].astype(str).str.strip() if col_vil else ""

    out = out[out["city"].isin({"台北市", "新北市", "基隆市", "宜蘭縣", "桃園市"})].copy()
    out["households"] = to_num(df.loc[out.index, col_hh]) if col_hh else None
    out["total_k"] = to_num(df.loc[out.index, col_total]) if col_total else None
    # 財政部 CSV 單位為「千元」，換算為「萬元」（÷ 10）
    out["mean_10k"] = to_num(df.loc[out.index, col_mean]) / 10.0
    out["median_10k"] = to_num(df.loc[out.index, col_median]) / 10.0
    out["q1_10k"] = to_num(df.loc[out.index, col_q1]) / 10.0 if col_q1 else None
    out["q3_10k"] = to_num(df.loc[out.index, col_q3]) / 10.0 if col_q3 else None

    out = out.dropna(subset=["median_10k", "mean_10k"])
    # 排除區層級為空或「其他」
    out = out[out["district"].ne("") & out["district"].ne("nan") & out["district"].ne("其他")]
    return out.reset_index(drop=True)


def aggregate_district(villages: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (city, dist), grp in villages.groupby(["city", "district"]):
        # 若 CSV 內已有「合計」列，優先使用官方區合計
        total_row = grp[grp["village"].isin({"合計", "總計", "", "nan"})]
        if not total_row.empty:
            r = total_row.iloc[0]
            rows.append({
                "city": city,
                "district": dist,
                "households": int(r["households"]) if pd.notna(r["households"]) else None,
                "mean_10k": round(float(r["mean_10k"]), 2),
                "median_10k": round(float(r["median_10k"]), 2),
                "q1_10k": round(float(r["q1_10k"]), 2) if pd.notna(r["q1_10k"]) else None,
                "q3_10k": round(float(r["q3_10k"]), 2) if pd.notna(r["q3_10k"]) else None,
                "village_count": int(grp[~grp["village"].isin({"合計", "總計", "", "nan"})]["village"].nunique()),
            })
        else:
            # 否則以納稅戶數加權估計平均數，以村里中位數之加權/中位數估計區中位數
            hh = grp["households"].fillna(0)
            w_mean = float((grp["mean_10k"] * hh).sum() / hh.sum()) if hh.sum() > 0 else float(grp["mean_10k"].mean())
            w_med = float((grp["median_10k"] * hh).sum() / hh.sum()) if hh.sum() > 0 else float(grp["median_10k"].median())
            rows.append({
                "city": city,
                "district": dist,
                "households": int(hh.sum()) if hh.sum() > 0 else None,
                "mean_10k": round(w_mean, 2),
                "median_10k": round(w_med, 2),
                "q1_10k": round(float(grp["q1_10k"].median()), 2) if grp["q1_10k"].notna().any() else None,
                "q3_10k": round(float(grp["q3_10k"].median()), 2) if grp["q3_10k"].notna().any() else None,
                "village_count": int(grp["village"].nunique()),
            })
    return pd.DataFrame(rows)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="data/income_raw.csv", help="本地 CSV 路徑")
    parser.add_argument("--url", help="直接從 URL 下載 CSV")
    parser.add_argument("--out-dir", default="data", help="輸出資料夾")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    raw_path = out_dir / "income_raw.csv"

    if args.url:
        print(f"[DL] {args.url}")
        req = urllib.request.Request(args.url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw_bytes = resp.read()
        raw_path.write_bytes(raw_bytes)
        print(f"[OK] 已儲存至 {raw_path} ({len(raw_bytes)/1024:.1f} KB)")
    else:
        src = Path(args.input)
        if not src.exists():
            print(
                f"[ERR] 找不到 {src}\n"
                "請先到政府資料開放平臺 data.gov.tw 搜尋：\n"
                "  「綜稅綜合所得總額全國各縣市鄉鎮村里統計分析表」\n"
                "下載最新年度 CSV 並放到 data/income_raw.csv，或執行：\n"
                "  python fetch_income.py --url <CSV下載網址>",
                file=sys.stderr,
            )
            return 1
        raw_bytes = src.read_bytes()

    raw_df = read_csv_auto(raw_bytes)
    print(f"[INFO] 原始資料筆數：{len(raw_df):,}，欄位：{list(raw_df.columns)}")
    clean = parse_income_df(raw_df)
    print(f"[INFO] 北北基宜桃篩選後：{len(clean):,} 筆（含村里明細）")

    # 儲存村里級（不含「合計」列）
    v_only = clean[~clean["village"].isin({"合計", "總計", "", "nan"})].copy()
    v_only.to_parquet(out_dir / "income_villages.parquet", index=False)

    # 儲存鄉鎮市區級
    dist_df = aggregate_district(clean)
    dist_df.to_parquet(out_dir / "income_districts.parquet", index=False)
    print(f"[OK] 輸出 {len(dist_df)} 行政區 -> {out_dir / 'income_districts.parquet'}")
    print(f"[OK] 輸出 {len(v_only):,} 村里 -> {out_dir / 'income_villages.parquet'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
