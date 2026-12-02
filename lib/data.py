"""ดึงราคา/volume รายวันจาก Yahoo Finance แบบเบาต่อ rate-limit"""
import random, time
import pandas as pd

def _session():
    try:
        from curl_cffi import requests as cr
        return cr.Session(impersonate="chrome")
    except Exception:
        return None

def fetch_daily(symbol_bk: str, retries: int = 2):
    import yfinance as yf
    sess = _session()
    for i in range(retries + 1):
        try:
            t = yf.Ticker(symbol_bk, session=sess) if sess else yf.Ticker(symbol_bk)
            df = t.history(period="6mo", interval="1d", auto_adjust=False)
            if df is not None and len(df) >= 25:
                return df[["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Close"])
        except Exception:
            pass
        time.sleep(1.5 + random.random())
    return None
