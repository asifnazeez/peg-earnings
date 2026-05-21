#!/usr/bin/env python3
"""
Validate PEG criteria for companies with recent earnings
"""

import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')
import logging

logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger(__name__)

# Large cap companies
LARGE_CAP_UNIVERSE = [
    # Tech
    "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA", "NFLX",
    "CRM", "ADBE", "INTC", "AMD", "QCOM", "ASML", "TSM", "ARM",
    "MU", "AVGO", "SMCI", "MRVL",
    # Cloud/SaaS
    "SNOW", "DDOG", "NET", "CRWD", "OKTA", "ZS", "SHOP", "UPST",
    # Other Tech
    "COIN", "RBLX", "DOCS", "SQ", "UBER", "DASH", "ABNB", "ROKU",
    # Finance
    "JPM", "BAC", "WFC", "GS", "BLK", "SCHW", "SOFI",
    # Healthcare
    "JNJ", "UNH", "PFE", "ABBV", "LLY", "MRK", "AZN", "BMY",
    # Industrials/Energy
    "BA", "CAT", "GE", "XOM", "CVX", "COP", "SLB",
    # Consumer
    "WMT", "TGT", "HD", "LOW", "MCD", "SBUX", "NKE",
    # Financials
    "V", "MA", "AXP", "DFS",
    # Telecom
    "VZ", "T",
]

LARGE_CAP_UNIVERSE = list(set(LARGE_CAP_UNIVERSE))

def get_earnings_date(symbol):
    """Get the most recent earnings announcement date"""
    try:
        ticker = yf.Ticker(symbol)
        info = ticker.info

        earnings_timestamp = None
        if 'earningsTimestamp' in info and info['earningsTimestamp']:
            earnings_timestamp = info['earningsTimestamp']
        elif 'earningsTimestampStart' in info and info['earningsTimestampStart']:
            earnings_timestamp = info['earningsTimestampStart']

        if earnings_timestamp and isinstance(earnings_timestamp, int):
            dt = datetime.fromtimestamp(earnings_timestamp)
            return dt.date()

        return None
    except:
        return None

def check_peg_criteria(symbol, earnings_date):
    """Check if stock meets all PEG criteria
    Gap = Close on earnings day (3 PM CST) vs Open next day (8:30 AM CST)
    """
    try:
        # Fetch data starting from earnings date
        start_date = earnings_date - timedelta(days=60)
        end_date = datetime.now()

        df = yf.download(symbol, start=start_date, end=end_date, progress=False)

        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        if df.empty or len(df) < 20:
            return None

        # ===== CRITERIA 1: GAP > 2% (post-earnings gap) =====
        # Post-earnings gap: day before earnings close → earnings day open
        # Earnings announced after market close, gap shows at next open
        earnings_day_idx = None

        for i, date in enumerate(df.index):
            if date.date() == earnings_date:
                earnings_day_idx = i
                break

        if earnings_day_idx is None or earnings_day_idx == 0:
            return None

        # Get close on day BEFORE earnings (previous trading day close)
        prev_close = df.iloc[earnings_day_idx - 1]['Close']
        # Get open on earnings day (8:30 AM CST = market open on earnings announcement)
        earnings_open = df.iloc[earnings_day_idx]['Open']

        # Calculate gap: (earnings day open - previous day close) / previous day close
        gap_percent = ((earnings_open - prev_close) / prev_close) * 100

        # Only accept gaps >= 2% (up gaps preferred for momentum)
        if abs(gap_percent) < 2.0:
            return None

        gap_date = df.index[earnings_day_idx].date()

        # ===== CRITERIA 2: ADR > 2% =====
        df['High_Low'] = df['High'] - df['Low']
        df['ADR_Percent'] = (df['High_Low'] / df['Close']) * 100
        df['ADR_Avg'] = df['ADR_Percent'].rolling(window=14).mean()

        current = df.iloc[-1]
        adr = current['ADR_Avg']

        if adr <= 2.0:
            return None

        # ===== CRITERIA 3: Volume > 500k =====
        df['Vol_Avg'] = df['Volume'].rolling(window=20).mean()
        vol_avg = current['Vol_Avg']

        if vol_avg <= 500000:
            return None

        # ===== CRITERIA 4: Price > EMA50 =====
        df['EMA_50'] = df['Close'].ewm(span=50, adjust=False).mean()
        ema_50 = current['EMA_50']
        price = current['Close']

        if price <= ema_50:
            return None

        # All criteria met!
        above_ema_pct = ((price - ema_50) / ema_50) * 100

        return {
            'symbol': symbol,
            'earnings_date': earnings_date,
            'prev_close': round(prev_close, 2),
            'earnings_open': round(earnings_open, 2),
            'gap_date': gap_date,
            'gap_percent': round(gap_percent, 2),
            'price': round(price, 2),
            'adr': round(adr, 2),
            'volume_avg': int(vol_avg),
            'ema_50': round(ema_50, 2),
            'above_ema': round(above_ema_pct, 1),
        }

    except Exception as e:
        return None


print("\n" + "=" * 130)
print("PEG CRITERIA VALIDATION - Companies with Recent Earnings")
print("Criteria: Gap >2% (post-earnings) | ADR >2% | Volume >500k | Price >EMA50")
print("=" * 130 + "\n")

results = []
today = datetime.now().date()
thirty_days_ago = today - timedelta(days=30)

for i, symbol in enumerate(LARGE_CAP_UNIVERSE):
    # Get earnings date
    earnings_date = get_earnings_date(symbol)

    # Only check if earnings were in last 30 days
    if earnings_date and thirty_days_ago <= earnings_date <= today:
        # Check all criteria
        result = check_peg_criteria(symbol, earnings_date)
        if result:
            results.append(result)

    if (i + 1) % 10 == 0:
        print(f"Validated {i + 1}/{len(LARGE_CAP_UNIVERSE)} symbols... ({len(results)} qualify so far)")

# Sort by gap percent (largest first)
results = sorted(results, key=lambda x: abs(x['gap_percent']), reverse=True)

print(f"\n✓ PASSED ALL CRITERIA: {len(results)} stocks\n")

if results:
    print(f"{'#':<3} {'Symbol':<8} {'Earnings':<12} {'Prev Close':<11} {'Earn Open':<11} {'Gap %':<8} {'ADR %':<8} {'Volume':<12} {'Price':<10} {'Above EMA':<12}")
    print("-" * 150)

    for i, r in enumerate(results, 1):
        print(f"{i:<3} {r['symbol']:<8} {str(r['earnings_date']):<12} ${r['prev_close']:<10.2f} ${r['earnings_open']:<10.2f} {r['gap_percent']:>6.2f}% {r['adr']:>6.2f}% {r['volume_avg']:>11,} ${r['price']:<9.2f} +{r['above_ema']:>10.1f}%")

print("\n" + "=" * 130)
print(f"SUMMARY: {len(results)} PEG setups qualify for trading")
print("=" * 130 + "\n")

if results:
    # Save to file
    with open('/Users/asifazeez/peg_qualified.txt', 'w') as f:
        f.write(f"PEG SETUPS THAT QUALIFY ({today})\n")
        f.write(f"Criteria: Gap >2% | ADR >2% | Volume >500k | Price >EMA50\n\n")
        for r in results:
            f.write(f"{r['symbol']:<8} | Earnings: {r['earnings_date']} | Gap: {r['gap_percent']:>6.2f}% on {r['gap_date']} | ADR: {r['adr']:>6.2f}% | Vol: {r['volume_avg']:>10,} | Price: ${r['price']} | Above EMA: +{r['above_ema']:.1f}%\n")
        f.write(f"\nTotal: {len(results)} qualified setups\n")

    print(f"Results saved to: /Users/asifazeez/peg_qualified.txt")
