#!/usr/bin/env python3
"""
Final PEG Scan - Companies with recent earnings meeting all criteria
"""

import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

# Large cap companies (added TXN, STX, FLEX, CARR, RKLB, XYPI, MNST, FTNT, PWR, CVS, DELL)
SYMBOLS = [
    "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA", "NFLX",
    "CRM", "ADBE", "INTC", "AMD", "QCOM", "ASML", "TSM", "ARM",
    "MU", "AVGO", "SMCI", "MRVL", "SNOW", "DDOG", "NET", "CRWD",
    "OKTA", "ZS", "SHOP", "UPST", "COIN", "RBLX", "DOCS", "SQ",
    "UBER", "DASH", "ABNB", "ROKU", "JPM", "BAC", "WFC", "GS",
    "JNJ", "UNH", "PFE", "ABBV", "LLY", "MRK", "BA", "CAT", "GE",
    "XOM", "CVX", "COP", "WMT", "TGT", "HD", "LOW", "MCD", "SBUX",
    "V", "MA", "AXP", "DFS", "VZ", "T", "SLB", "SOFI",
    "TXN", "STX", "FLEX", "CARR", "RKLB", "XYPI", "MNST", "FTNT", "PWR", "CVS", "DELL"
]

today = datetime.now().date()
thirty_days_ago = today - timedelta(days=30)

results = []

print("\n" + "="*150)
print("PEG SCAN - Post-Earnings Gap Setups")
print("Criteria: Gap >2% | ADR >2% | Volume >500k | Price >EMA50")
print("="*150 + "\n")

for i, symbol in enumerate(SYMBOLS):
    try:
        # Get earnings date
        ticker = yf.Ticker(symbol)
        info = ticker.info

        earnings_ts = info.get('earningsTimestamp')
        if not earnings_ts or not isinstance(earnings_ts, int):
            continue

        earnings_date = datetime.fromtimestamp(earnings_ts).date()

        # Must be within 30 days
        if not (thirty_days_ago <= earnings_date <= today):
            continue

        # Fetch price data
        start_date = earnings_date - timedelta(days=60)
        df = yf.download(symbol, start=start_date, end=datetime.now(), progress=False)

        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        if len(df) < 20:
            continue

        # Find earnings day
        earnings_day_idx = None
        for j, date in enumerate(df.index):
            if date.date() == earnings_date:
                earnings_day_idx = j
                break

        if earnings_day_idx is None or earnings_day_idx == 0:
            continue

        # Calculate gap: day before close → earnings day open
        prev_close = df.iloc[earnings_day_idx - 1]['Close']
        earnings_open = df.iloc[earnings_day_idx]['Open']
        gap_pct = ((earnings_open - prev_close) / prev_close) * 100

        # Must be UP gap > 2% (no down gaps)
        if gap_pct < 2.0:
            continue

        # Calculate indicators
        df['High_Low'] = df['High'] - df['Low']
        df['ADR_Percent'] = (df['High_Low'] / df['Close']) * 100
        df['ADR_Avg'] = df['ADR_Percent'].rolling(window=14).mean()
        df['Vol_Avg'] = df['Volume'].rolling(window=20).mean()
        df['EMA_50'] = df['Close'].ewm(span=50, adjust=False).mean()

        current = df.iloc[-1]

        # Check ADR > 2%
        if current['ADR_Avg'] <= 2.0:
            continue

        # Check Volume > 500k
        if current['Vol_Avg'] <= 500000:
            continue

        # Check Price > EMA50
        if current['Close'] <= current['EMA_50']:
            continue

        # All criteria met!
        above_ema_pct = ((current['Close'] - current['EMA_50']) / current['EMA_50']) * 100

        results.append({
            'symbol': symbol,
            'earnings_date': earnings_date,
            'prev_close': prev_close,
            'earnings_open': earnings_open,
            'gap_pct': gap_pct,
            'price': current['Close'],
            'adr': current['ADR_Avg'],
            'volume': current['Vol_Avg'],
            'ema_50': current['EMA_50'],
            'above_ema': above_ema_pct,
        })

    except Exception as e:
        pass

    if (i + 1) % 10 == 0:
        print(f"Checked {i + 1}/{len(SYMBOLS)}... Found {len(results)} so far")

# Sort by gap size
results = sorted(results, key=lambda x: abs(x['gap_pct']), reverse=True)

print(f"\n✓ QUALIFIED: {len(results)} PEG setups\n")

if results:
    print(f"{'#':<3} {'Symbol':<8} {'Earnings':<12} {'Prev Close':<11} {'Earn Open':<11} {'Gap %':<8} {'ADR %':<8} {'Volume':<13} {'Price':<10} {'Above EMA':<11}")
    print("-" * 150)

    for i, r in enumerate(results, 1):
        print(f"{i:<3} {r['symbol']:<8} {str(r['earnings_date']):<12} ${r['prev_close']:<10.2f} ${r['earnings_open']:<10.2f} {r['gap_pct']:>6.2f}% {r['adr']:>6.2f}% {r['volume']:>12.0f} ${r['price']:<9.2f} +{r['above_ema']:>9.1f}%")

print("\n" + "="*150)
print(f"Results: {len(results)} qualified PEG setups")
print("="*150 + "\n")
