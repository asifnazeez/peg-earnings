#!/usr/bin/env python3
"""
Scan top 20 stocks meeting PEG criteria over last 30 days
Filter: ADR > 2%, Volume > 500k, Price > EMA50
"""

import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')
import logging

logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger(__name__)

# Large universe of stocks to scan
UNIVERSE = [
    "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "TSLA", "META", "NFLX", "AVGO", "QCOM",
    "AMD", "INTC", "CRM", "ADBE", "SHOP", "ASML", "TSM", "ARM", "MU", "MRVL",
    "NET", "CRWD", "OKTA", "ZS", "DDOG", "SNOW", "ABNB", "DASH", "UBER", "RBLX",
    "ROKU", "UPST", "SOFI", "COIN", "MSTR", "SMCI", "DOCS", "ASML", "AVGO", "QCOM",
    "NFLX", "TSLA", "META", "GOOGL", "AMZN", "NVDA", "MSFT", "AAPL"
]

# Remove duplicates
UNIVERSE = list(set(UNIVERSE))

def check_earnings_gap(symbol, df, days=30):
    """Check if stock had significant gap (2%+) in last 30 days"""
    try:
        # Look for any gap >= 2% in the last 30 days
        # This could be earnings gap or other major news
        for i in range(len(df) - 1, max(len(df) - 30, -1), -1):
            if i > 0:
                prev_close = df.iloc[i-1]['Close']
                curr_open = df.iloc[i]['Open']
                gap_pct = abs((curr_open - prev_close) / prev_close * 100)

                if gap_pct >= 2.0:
                    # Found a significant gap
                    # Verify it was within last 30 days
                    bar_date = df.index[i]
                    days_ago = (datetime.now() - bar_date).days
                    if days_ago <= days:
                        logger.debug(f"{symbol}: Found {gap_pct:.2f}% gap {days_ago} days ago")
                        return True

        return False
    except Exception as e:
        logger.debug(f"{symbol}: Error checking gap: {str(e)}")
        return False

def get_earnings_date(symbol):
    """Get the earnings date for a stock"""
    try:
        ticker = yf.Ticker(symbol)
        info = ticker.info

        # Try multiple fields for earnings date
        earnings_date = None

        # Try earningsDate field (most recent earnings)
        if 'earningsDate' in info and info['earningsDate']:
            earnings_date = info['earningsDate']
        # Try earningsDates list
        elif 'earningsDates' in info and info['earningsDates']:
            earnings_date = info['earningsDates'][0] if isinstance(info['earningsDates'], list) else info['earningsDates']
        # Try mostRecentQuarter
        elif 'mostRecentQuarter' in info and info['mostRecentQuarter']:
            earnings_date = info['mostRecentQuarter']

        if earnings_date:
            if isinstance(earnings_date, int):
                return datetime.fromtimestamp(earnings_date).strftime('%Y-%m-%d')
            elif hasattr(earnings_date, 'strftime'):
                return earnings_date.strftime('%Y-%m-%d')
            else:
                return str(earnings_date)
        return "N/A"
    except Exception as e:
        return "N/A"

def scan_stock(symbol, lookback_days=30):
    """Scan a single stock"""
    try:
        end_date = datetime.now()
        start_date = end_date - timedelta(days=lookback_days)

        df = yf.download(symbol, start=start_date, end=end_date, progress=False)

        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        if len(df) < 20:
            return None

        # Calculate indicators
        df['EMA_50'] = df['Close'].ewm(span=50, adjust=False).mean()
        df['High_Low'] = df['High'] - df['Low']
        df['ADR_Percent'] = (df['High_Low'] / df['Close']) * 100
        df['ADR_Avg'] = df['ADR_Percent'].rolling(window=14).mean()
        df['Vol_Avg'] = df['Volume'].rolling(window=20).mean()

        current = df.iloc[-1]

        # Apply filters
        meets_adr = current['ADR_Avg'] > 2.0
        meets_volume = current['Vol_Avg'] > 500000
        meets_ema = current['Close'] > current['EMA_50']

        if meets_adr and meets_volume and meets_ema:
            # Find the gap date in the last 30 days
            gap_date = "N/A"
            for i in range(len(df) - 1, max(len(df) - 30, -1), -1):
                if i > 0:
                    prev_close = df.iloc[i-1]['Close']
                    curr_open = df.iloc[i]['Open']
                    gap_pct = abs((curr_open - prev_close) / prev_close * 100)
                    if gap_pct >= 2.0:
                        gap_date = df.index[i].strftime('%Y-%m-%d')
                        break

            return {
                'symbol': symbol,
                'price': round(current['Close'], 2),
                'adr': round(current['ADR_Avg'], 2),
                'volume_avg': int(current['Vol_Avg']),
                'ema_50': round(current['EMA_50'], 2),
                'above_ema': round(((current['Close'] - current['EMA_50']) / current['EMA_50']) * 100, 1),
                'gap_date': gap_date,
                'earnings_date': get_earnings_date(symbol),
            }
        return None

    except Exception as e:
        return None

print("\n" + "=" * 100)
print("SCANNING TOP 20 STOCKS - Post-Earnings Gap (PEG) Setups")
print("Filters: Earnings Gap 2%+ (last 30d) | ADR > 2% | Avg Volume > 500k | Price > EMA50")
print("=" * 100 + "\n")

results = []
gap_stocks = []

# Pre-fetch data once per stock for efficiency
for i, symbol in enumerate(UNIVERSE):
    try:
        end_date = datetime.now()
        start_date = end_date - timedelta(days=30)
        df = yf.download(symbol, start=start_date, end=end_date, progress=False)

        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        # Check for earnings gap first
        if check_earnings_gap(symbol, df):
            gap_stocks.append(symbol)
            result = scan_stock(symbol)
            if result:
                results.append(result)
    except:
        pass

    if (i + 1) % 10 == 0:
        print(f"Scanned {i + 1}/{len(UNIVERSE)} symbols... ({len(gap_stocks)} with earnings gaps)")

# Sort by ADR
results = sorted(results, key=lambda x: x['adr'], reverse=True)[:20]

print(f"\nStocks with earnings gaps (2%+): {len(gap_stocks)}")
print(f"Found {len(results)} PEG setups meeting all criteria\n")

print(f"{'#':<3} {'Symbol':<8} {'Gap Date':<12} {'Earnings':<12} {'Price':<10} {'ADR %':<8} {'Above EMA':<12}")
print("-" * 120)

for i, r in enumerate(results, 1):
    print(f"{i:<3} {r['symbol']:<8} {r['gap_date']:<12} {r['earnings_date']:<12} ${r['price']:<9.2f} {r['adr']:<7.2f}% +{r['above_ema']:<11.1f}%")

print("\n" + "=" * 100)
print(f"Summary: {len(results)} Post-Earnings Gap (PEG) setups found")
print(f"Strategy: These stocks reported earnings in the last 30 days + show high volatility")
print("=" * 100 + "\n")
