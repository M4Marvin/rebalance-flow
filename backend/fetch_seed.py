#!/usr/bin/env python3
"""Build the bundled seed snapshot from free public sources - all real data.

Sources (no API keys, polite UA, cached into data/seed_public.json):
  * Wikipedia "List of S&P 500 companies"  -> ticker, CIK, date added (membership truth)
  * Nasdaq public API                      -> ~60 daily OHLCV bars per ticker (real)
  * SEC EDGAR companyconcept               -> latest dei shares outstanding (real)

Free-float % is NOT a public-API fact, so it is never invented here: the seed
records `free_float_pct: null` and the app treats float as a user input with a
clearly labelled assumption. Anything not fetched stays null.

Usage:
    python3 backend/fetch_seed.py [--tickers PLTR,CRWD,...] [--bars 60]

Writes backend/data/seed_public.json. Safe to re-run (pure fetch + derive).
"""
from __future__ import annotations

import argparse
import socket
import datetime as dt
import json
import pathlib
import re
import time
import urllib.request
import gzip
from html.parser import HTMLParser

socket.setdefaulttimeout(12)  # global hard cap - no hanging sockets

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "data" / "seed_public.json"
UA = {"User-Agent": "rebalance-flow seed builder (contact: marvinprakash@gmail.com)"}
SEC_UA = {"User-Agent": "Marvin Prakash marvinprakash@gmail.com (rebalance-flow demo)"}  # SEC requires a declared UA
BROWSER_UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/146.0 Safari/537.36", "Accept-Encoding": "gzip"}  # api.nasdaq.com stalls on unknown UAs


def http_json(url: str, headers: dict | None = None, timeout: int = 40):
    h = dict(UA)
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
        return json.loads(raw.decode("utf-8", "replace"))


def http_text(url: str, headers: dict | None = None, timeout: int = 40) -> str:
    h = dict(UA)
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
        if r.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
        return raw.decode("utf-8", "replace")


# ---- Wikipedia S&P 500 membership -------------------------------------------

class SPTableParser(HTMLParser):
    """Extract (symbol, security, cik, date_added) rows from the constituents table.
    Header-aware: column order differs between the API HTML and the classic page."""

    def __init__(self):
        super().__init__()
        self.rows: list[dict] = []
        self._row: list[str] | None = None
        self._cell: list[str] | None = None
        self._header: list[str] | None = None
        self.idx = {"symbol": 0, "security": 1, "date_added": 5, "cik": 6}
        self._in_header = False

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._row = []
            if not self.rows and not self._header:
                self._in_header = True
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            self._row.append(re.sub(r"\s+", " ", "".join(self._cell)).strip())
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if self._in_header:
                lower = [c.lower() for c in self._row]
                if "symbol" in lower:
                    self.idx = {
                        "symbol": lower.index("symbol"),
                        "security": lower.index("security") if "security" in lower else 1,
                        "date_added": lower.index("date added") if "date added" in lower else 5,
                        "cik": lower.index("cik") if "cik" in lower else 6,
                    }
                    self._header = self._row
                self._in_header = False
            else:
                need = max(self.idx.values())
                if len(self._row) > need and re.match(r"^[A-Z.]{1,6}$", self._row[self.idx["symbol"]] or ""):
                    self.rows.append(
                        {
                            "symbol": self._row[self.idx["symbol"]],
                            "security": self._row[self.idx["security"]],
                            "date_added": self._row[self.idx["date_added"]],
                            "cik": re.sub(r"\D", "", self._row[self.idx["cik"]]) or "",
                        }
                    )
            self._row = None
        if tag == "td" or tag == "th":
            self._cell = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


def fetch_sp500_membership() -> list[dict]:
    html = http_text("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies")
    p = SPTableParser()
    p.feed(html)
    return p.rows


def norm_date(s: str) -> str:
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s or "")
    if m:
        return m.group(0)
    for fmt in ("%b %d, %Y", "%B %d, %Y"):
        try:
            return dt.datetime.strptime((s or "").strip(), fmt).date().isoformat()
        except ValueError:
            continue
    return ""


# ---- Nasdaq bars --------------------------------------------------------------

def fetch_bars(ticker: str, days: int = 90, retries: int = 3) -> list[dict]:
    start = (dt.date.today() - dt.timedelta(days=days * 2)).isoformat()
    end = dt.date.today().isoformat()
    url = (
        f"https://api.nasdaq.com/api/quote/{ticker}/historical"
        f"?assetclass=stocks&fromdate={start}&todate={end}&limit=9999"
    )
    d = None
    for attempt in range(retries):
        try:
            d = http_json(url, headers=BROWSER_UA)
            break
        except Exception:
            time.sleep(4 * (attempt + 1))
    if d is None:
        return []
    rows = (d.get("data") or {}).get("tradesTable", {}).get("rows") or []
    bars = []
    for r in rows:
        close = float(r["close"].replace("$", "").replace(",", "")) if r.get("close") else None
        vol = int(r["volume"].replace(",", "")) if r.get("volume") else None
        m = re.match(r"(\d{2})/(\d{2})/(\d{4})", r.get("date", ""))
        if not (close and vol is not None and m):
            continue
        bars.append(
            {
                "trade_date": f"{m.group(3)}-{m.group(1)}-{m.group(2)}",
                "close_usd": close,
                "volume": vol,
            }
        )
    bars.sort(key=lambda b: b["trade_date"])
    return bars


# ---- SEC shares outstanding ---------------------------------------------------

def fetch_shares_outstanding(cik: str) -> tuple[int | None, str]:
    """Latest shares outstanding from SEC XBRL (dei first, us-gaap fallback).
    Some filers (PLTR, DELL) tag CommonStockSharesOutstanding only under us-gaap."""
    if not cik:
        return None, ""
    cik = cik.zfill(10)
    for ns, tag in (("dei", "EntityCommonStockSharesOutstanding"),
                    ("us-gaap", "CommonStockSharesOutstanding")):
        try:
            d = http_json(
                f"https://data.sec.gov/api/xbrl/companyconcept/CIK{cik}/{ns}/{tag}.json",
                headers=SEC_UA,
            )
        except Exception:
            continue
        units = d.get("units", {}).get("shares", [])
        if units:
            latest = max(units, key=lambda u: u.get("end", ""))
            return int(latest["val"]), latest.get("end", "")
    return None, ""


def fetch_price(ticker: str) -> float | None:
    try:
        d = http_json(f"https://api.nasdaq.com/api/quote/{ticker}/info?assetclass=stocks", headers=BROWSER_UA)
        s = (d.get("data") or {}).get("primaryData", {}).get("lastSalePrice") or ""
        return float(s.replace("$", "").replace(",", "")) if s else None
    except Exception:
        return None


def build(tickers: list[str], bars: int) -> dict:
    membership = fetch_sp500_membership()
    by_symbol = {m["symbol"]: m for m in membership}
    out = {"built_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "sources": {
               "membership": "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies",
               "bars": "https://api.nasdaq.com/api/quote/{t}/historical",
               "shares": "https://data.sec.gov/api/xbrl/companyconcept/CIK{cik}/dei/EntityCommonStockSharesOutstanding",
           },
           "instruments": [], "index_membership": [], "ipo_presets": [
               {"name": "Tight-Float Large IPO ($150B cap, 12% float)",
                "total_market_cap_bn": 150.0, "free_float_pct": 12.0},
               {"name": "Standard Large IPO ($60B cap, 25% float)",
                "total_market_cap_bn": 60.0, "free_float_pct": 25.0},
           ]}

    for t in tickers:
        m = by_symbol.get(t)
        # For historical inclusion events, fetch bars back past the effective
        # date so the drift series covers T-10..T+10 around it (real data).
        added = norm_date((m or {}).get("date_added", ""))
        days = bars
        if added:
            try:
                back = (dt.date.today() - dt.date.fromisoformat(added)).days + 45
                if 0 < back <= 1100:
                    days = max(days, back)
            except ValueError:
                pass
        rec = {"ticker": t,
               "name": (m or {}).get("security", t),
               "in_sp500": m is not None,
               "cik": (m or {}).get("cik", ""),
               "date_added": added,
               "shares_outstanding": None,
               "shares_as_of": "",
               "free_float_pct": None,  # never invented; user input in the app
               "bars": fetch_bars(t, days)}
        rec["shares_outstanding"], rec["shares_as_of"] = fetch_shares_outstanding(rec["cik"])
        time.sleep(1.5)  # pace nasdaq/sec - burst calls get dropped
        out["instruments"].append(rec)
        if rec["in_sp500"]:
            out["index_membership"].append({"ticker": t, "index": "S&P 500",
                                            "date_added": rec["date_added"]})
        print(f"  {t}: bars={len(rec['bars'])} shares={rec['shares_outstanding']} cik={rec['cik'] or '-'} in_sp500={rec['in_sp500']}")

    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tickers", default="PLTR,CRWD,DELL,ERIE,SMCI,VST,AAPL,MSFT,NVDA,ABNB,CZR,JWN,TSLA,BRK.B,LULU,EXPE,CTLT,PVH,FL")
    ap.add_argument("--bars", type=int, default=90)
    args = ap.parse_args()

    tickers = [t.strip() for t in args.tickers.split(",") if t.strip()]
    data = build(tickers, args.bars)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    ok = sum(1 for i in data["instruments"] if i["shares_outstanding"])
    print(f"wrote {OUT} ({ok}/{len(tickers)} with SEC shares)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
