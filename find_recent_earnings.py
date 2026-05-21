#!/usr/bin/env python3
"""
Find large companies with earnings reported in last 30 days
"""

import yfinance as yf
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')
import logging

logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger(__name__)

# Large cap companies across sectors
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
    "AMZN", "WMT", "TGT", "HD", "LOW", "MCD", "SBUX", "NKE",
    # Financials
    "V", "MA", "AXP", "DFS",
    # Telecom
    "VZ", "T",
]

# Remove duplicates
LARGE_CAP_UNIVERSE = list(set(LARGE_CAP_UNIVERSE))

def get_earnings_date(symbol):
    """Get the most recent earnings announcement date"""
    try:
        ticker = yf.Ticker(symbol)
        info = ticker.info

        # Try earningsTimestamp (actual announcement), then earningsTimestampStart
        earnings_timestamp = None

        if 'earningsTimestamp' in info and info['earningsTimestamp']:
            earnings_timestamp = info['earningsTimestamp']
        elif 'earningsTimestampStart' in info and info['earningsTimestampStart']:
            earnings_timestamp = info['earningsTimestampStart']

        if earnings_timestamp:
            if isinstance(earnings_timestamp, int):
                dt = datetime.fromtimestamp(earnings_timestamp)
                return dt.date()

        return None
    except Exception as e:
        return None

print("\n" + "=" * 100)
print("LARGE CAP COMPANIES WITH RECENT EARNINGS (Last 30 Days)")
print("=" * 100 + "\n")

results = []
today = datetime.now().date()
thirty_days_ago = today - timedelta(days=30)

for i, symbol in enumerate(LARGE_CAP_UNIVERSE):
    earnings_date = get_earnings_date(symbol)

    if earnings_date and thirty_days_ago <= earnings_date <= today:
        days_ago = (today - earnings_date).days
        results.append({
            'symbol': symbol,
            'earnings_date': earnings_date,
            'days_ago': days_ago,
        })

    if (i + 1) % 10 == 0:
        print(f"Checked {i + 1}/{len(LARGE_CAP_UNIVERSE)} symbols...")

# Sort by date (most recent first)
results = sorted(results, key=lambda x: x['earnings_date'], reverse=True)

print(f"\nFound {len(results)} companies with earnings in last 30 days\n")

print(f"{'#':<3} {'Symbol':<8} {'Earnings Date':<15} {'Days Ago':<10}")
print("-" * 100)

for i, r in enumerate(results, 1):
    print(f"{i:<3} {r['symbol']:<8} {str(r['earnings_date']):<15} {r['days_ago']:<10}")

print("\n" + "=" * 100)
print(f"Total: {len(results)} companies")
print("=" * 100 + "\n")

# Save to file for reference
with open('/Users/asifazeez/recent_earnings.txt', 'w') as f:
    f.write(f"Companies with earnings in last 30 days ({today}):\n\n")
    for r in results:
        f.write(f"{r['symbol']:<8} {str(r['earnings_date']):<15} ({r['days_ago']} days ago)\n")
    f.write(f"\nTotal: {len(results)} companies\n")

print("Saved to: /Users/asifazeez/recent_earnings.txt")
