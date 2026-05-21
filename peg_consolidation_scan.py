#!/usr/bin/env python3
"""
PEG Consolidation Scanner - Checks consolidation patterns for trading entries
Runs daily to find PEG setups + analyze consolidation readiness
"""

import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')
import requests
import json

# Large cap companies
SYMBOLS = [
    "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA", "NFLX",
    "CRM", "ADBE", "INTC", "AMD", "QCOM", "ASML", "TSM", "ARM",
    "MU", "AVGO", "SMCI", "MRVL", "SNOW", "DDOG", "NET", "CRWD",
    "OKTA", "ZS", "SHOP", "UPST", "COIN", "RBLX", "DOCS", "SQ",
    "UBER", "DASH", "ABNB", "ROKU", "JPM", "BAC", "WFC", "GS",
    "JNJ", "UNH", "PFE", "ABBV", "LLY", "MRK", "BA", "CAT", "GE",
    "XOM", "CVX", "COP", "WMT", "TGT", "HD", "LOW", "MCD", "SBUX",
    "V", "MA", "AXP", "DFS", "VZ", "T", "SLB", "SOFI",
    "TXN", "STX", "FLEX", "CARR", "RKLB", "MNST", "FTNT", "PWR", "CVS", "DELL"
]

today = datetime.now().date()
thirty_days_ago = today - timedelta(days=30)

peg_stocks = []

print("\n" + "="*180)
print("PEG CONSOLIDATION SCANNER - Morning Scan")
print("Step 1: Find PEG setups | Step 2: Analyze Consolidation | Step 3: Identify Entry Points")
print("="*180 + "\n")

# STEP 1: Find all PEG setups
for i, symbol in enumerate(SYMBOLS):
    try:
        ticker = yf.Ticker(symbol)
        info = ticker.info
        earnings_ts = info.get('earningsTimestamp')

        if not earnings_ts or not isinstance(earnings_ts, int):
            continue

        earnings_date = datetime.fromtimestamp(earnings_ts).date()
        if not (thirty_days_ago <= earnings_date <= today):
            continue

        # Fetch data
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

        # Calculate gap
        prev_close = df.iloc[earnings_day_idx - 1]['Close']
        earnings_open = df.iloc[earnings_day_idx]['Open']
        gap_pct = ((earnings_open - prev_close) / prev_close) * 100

        # Must be UP gap > 2%
        if gap_pct < 2.0:
            continue

        # Calculate indicators
        df['High_Low'] = df['High'] - df['Low']
        df['ADR_Percent'] = (df['High_Low'] / df['Close']) * 100
        df['ADR_Avg'] = df['ADR_Percent'].rolling(window=14).mean()
        df['Vol_Avg'] = df['Volume'].rolling(window=20).mean()
        df['EMA_8'] = df['Close'].ewm(span=8, adjust=False).mean()
        df['EMA_21'] = df['Close'].ewm(span=21, adjust=False).mean()
        df['EMA_50'] = df['Close'].ewm(span=50, adjust=False).mean()

        current = df.iloc[-1]

        # Check criteria
        if current['ADR_Avg'] <= 2.0:
            continue
        if current['Vol_Avg'] <= 500000:
            continue
        if current['Close'] <= current['EMA_50']:
            continue

        # ===== STEP 2: CONSOLIDATION ANALYSIS =====
        gap_high = df.iloc[earnings_day_idx]['High']
        current_price = current['Close']
        pullback_pct = ((gap_high - current_price) / gap_high) * 100
        above_ema50_pct = ((current_price - current['EMA_50']) / current['EMA_50']) * 100

        # Distance from key moving averages
        from_8ema = ((current_price - current['EMA_8']) / current['EMA_8']) * 100
        from_21ema = ((current_price - current['EMA_21']) / current['EMA_21']) * 100

        # Recent volume vs average
        recent_vol = df.iloc[-1]['Volume']
        vol_ratio = recent_vol / current['Vol_Avg']

        # Days since earnings
        days_since_earnings = (today - earnings_date).days

        # 5-day range tightness (consolidation indicator)
        five_day_high = df.tail(5)['High'].max()
        five_day_low = df.tail(5)['Low'].min()
        five_day_range = ((five_day_high - five_day_low) / current_price) * 100

        # Entry readiness score (0-100)
        readiness = 0
        if from_8ema < 2.0:  # Near 8 DEMA
            readiness += 30
        if from_8ema > -2.0 and from_8ema < 5.0:  # Just above 8 DEMA
            readiness += 20
        if vol_ratio < 1.0:  # Volume declining (consolidation)
            readiness += 20
        if 2.0 < pullback_pct < 10.0:  # Healthy pullback depth
            readiness += 15
        if five_day_range < 5.0:  # Tight consolidation
            readiness += 15

        # Determine status
        if readiness >= 70:
            status = "🟢 READY FOR ENTRY"
        elif readiness >= 50:
            status = "🟡 IN CONSOLIDATION"
        elif readiness >= 30:
            status = "🔵 EARLY CONSOLIDATION"
        else:
            status = "⚪ EARLY STAGE"

        peg_stocks.append({
            'symbol': symbol,
            'earnings_date': earnings_date,
            'days_since': days_since_earnings,
            'gap_pct': gap_pct,
            'gap_high': gap_high,
            'price': current_price,
            'pullback_pct': pullback_pct,
            'adr': current['ADR_Avg'],
            'volume': current['Vol_Avg'],
            'ema_8': current['EMA_8'],
            'ema_21': current['EMA_21'],
            'ema_50': current['EMA_50'],
            'from_8ema': from_8ema,
            'from_21ema': from_21ema,
            'vol_ratio': vol_ratio,
            'five_day_range': five_day_range,
            'above_ema50': above_ema50_pct,
            'readiness': readiness,
            'status': status,
        })

    except Exception as e:
        pass

    if (i + 1) % 10 == 0:
        print(f"Scanned {i + 1}/{len(SYMBOLS)}... Found {len(peg_stocks)} PEG setups")

# Sort by readiness score
peg_stocks = sorted(peg_stocks, key=lambda x: x['readiness'], reverse=True)

print(f"\n\n{'='*180}")
print(f"RESULTS: {len(peg_stocks)} PEG Setups Found")
print(f"{'='*180}\n")

if peg_stocks:
    print(f"{'#':<3} {'Symbol':<8} {'Status':<20} {'Earnings':<12} {'Gap %':<8} {'Price':<10} {'Pullback':<10} {'From 8EMA':<12} {'Vol Ratio':<10} {'Readiness':<10}")
    print("-" * 180)

    for i, r in enumerate(peg_stocks, 1):
        print(f"{i:<3} {r['symbol']:<8} {r['status']:<20} {str(r['earnings_date']):<12} {r['gap_pct']:>6.2f}% ${r['price']:<9.2f} {r['pullback_pct']:>8.2f}% {r['from_8ema']:>10.2f}% {r['vol_ratio']:>9.2f}x {r['readiness']:>9.0f}/100")

    print("\n" + "="*180)
    print("ENTRY CATEGORIES:")
    print("="*180)

    ready = [s for s in peg_stocks if s['readiness'] >= 70]
    consolidating = [s for s in peg_stocks if 50 <= s['readiness'] < 70]
    early = [s for s in peg_stocks if s['readiness'] < 50]

    if ready:
        print(f"\n🟢 READY FOR ENTRY ({len(ready)}):")
        for r in ready:
            print(f"   {r['symbol']:<8} - Price ${r['price']:.2f} | {r['pullback_pct']:.1f}% pullback | {r['from_8ema']:.1f}% from 8 DEMA | Readiness: {r['readiness']:.0f}/100")

    if consolidating:
        print(f"\n🟡 IN CONSOLIDATION ({len(consolidating)}):")
        for r in consolidating:
            print(f"   {r['symbol']:<8} - Price ${r['price']:.2f} | {r['pullback_pct']:.1f}% pullback | {r['from_8ema']:.1f}% from 8 DEMA | Readiness: {r['readiness']:.0f}/100")

    if early:
        print(f"\n🔵 EARLY STAGE ({len(early)}):")
        for r in early:
            print(f"   {r['symbol']:<8} - Price ${r['price']:.2f} | {r['pullback_pct']:.1f}% pullback | {r['from_8ema']:.1f}% from 8 DEMA | Readiness: {r['readiness']:.0f}/100")

print("\n" + "="*180 + "\n")

# Send Discord webhook notification
DISCORD_WEBHOOK = "https://discord.com/api/webhooks/1505911301510004819/PxdSVbkL8WbV3oeU4LaXqyXjnMYVy4PgCguTJbFvdGOp2GnSDa2j9mORepfANLqc2mXX"

if peg_stocks:
    ready = [s for s in peg_stocks if s['readiness'] >= 70]
    consolidating = [s for s in peg_stocks if 50 <= s['readiness'] < 70]
    early = [s for s in peg_stocks if s['readiness'] < 50]

    embed = {
        "title": "📊 PEG Consolidation Scanner Results",
        "description": f"Found {len(peg_stocks)} Post-Earnings Gap setups",
        "color": 3066993,
        "fields": [],
        "timestamp": datetime.now().isoformat()
    }

    if ready:
        ready_list = "\n".join([f"**{r['symbol']}** - ${r['price']:.2f} | {r['pullback_pct']:.1f}% pullback | {r['from_8ema']:.1f}% from 8EMA | Score: {r['readiness']:.0f}/100" for r in ready])
        embed["fields"].append({
            "name": f"🟢 READY FOR ENTRY ({len(ready)})",
            "value": ready_list,
            "inline": False
        })

    if consolidating:
        consolidating_list = "\n".join([f"**{r['symbol']}** - ${r['price']:.2f} | {r['pullback_pct']:.1f}% pullback | {r['from_8ema']:.1f}% from 8EMA | Score: {r['readiness']:.0f}/100" for r in consolidating])
        embed["fields"].append({
            "name": f"🟡 IN CONSOLIDATION ({len(consolidating)})",
            "value": consolidating_list,
            "inline": False
        })

    if early:
        early_list = "\n".join([f"**{r['symbol']}** - ${r['price']:.2f} | {r['pullback_pct']:.1f}% pullback | {r['from_8ema']:.1f}% from 8EMA | Score: {r['readiness']:.0f}/100" for r in early])
        embed["fields"].append({
            "name": f"🔵 EARLY STAGE ({len(early)})",
            "value": early_list,
            "inline": False
        })

    try:
        payload = {"embeds": [embed]}
        response = requests.post(DISCORD_WEBHOOK, json=payload)
        if response.status_code == 204:
            print("✓ Discord notification sent")
    except Exception as e:
        print(f"Discord webhook error: {str(e)}")
