#!/usr/bin/env python3
"""
Arbitrage Opportunity Finder for Base Chain DEXes

Features:
- Continuous monitoring mode
- Support for multiple DEXes
- Configurable parameters via CLI
- Color-coded output
- Profit estimation with fees
- Export to CSV/JSON
- Alert thresholds with sound
"""

import requests
import json
import time
import argparse
import csv
import os
import sys
from datetime import datetime
from collections import defaultdict
from dataclasses import dataclass
from typing import List, Dict, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed
import logging

# API Endpoints
BASE_URL = "https://api.dexscreener.com/latest/dex"
TOKEN_PAIRS_BASE_URL = "https://api.dexscreener.com/token-pairs/v1"

# Supported DEXes on Base
SUPPORTED_DEXES = [
    'uniswap', 'uniswapv2', 'uniswapv3',
    'aerodrome', 'aerodrome-cl', 'aerodrome-slipstream',
    'sushiswap', 'sushiswapv3',
    'baseswap', 'swapbased',
    'pancakeswap', 'pancakeswapv3',
    'alienbase', 'maverick',
    'balancer', 'curve',
]

# Fee estimates (in percentage)
DEX_FEES = {
    'uniswapv3': 0.3,
    'uniswapv2': 0.3,
    'uniswap': 0.3,
    'aerodrome': 0.2,
    'aerodrome-cl': 0.2,
    'aerodrome-slipstream': 0.05,
    'sushiswap': 0.3,
    'sushiswapv3': 0.3,
    'baseswap': 0.25,
    'swapbased': 0.3,
    'pancakeswap': 0.25,
    'pancakeswapv3': 0.25,
    'alienbase': 0.3,
    'maverick': 0.1,
    'balancer': 0.1,
    'curve': 0.04,
}

# Estimated gas cost in USD for Base chain
GAS_COST_USD = 0.05

# Flashloan fee (typically 0.09% on AAVE)
FLASHLOAN_FEE_PCT = 0.09

# Flashloan-compatible base currencies (can be borrowed for arbitrage)
FLASHLOAN_CURRENCIES = {'WETH', 'USDC', 'USDBC', 'DAI', 'USDT', 'CBETH', 'WSTETH'}

# Minimum liquidity for flashloan arbitrage (10% of trade size as safety margin)
MIN_LIQUIDITY_MULTIPLIER = 10

# API Configuration
API_TIMEOUT = 10
API_BATCH_SIZE = 20
MAX_WORKERS = 10
RATE_LIMIT_DELAY = 0.3

# ANSI color codes
class Colors:
    RED = '\033[91m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    MAGENTA = '\033[95m'
    CYAN = '\033[96m'
    WHITE = '\033[97m'
    BOLD = '\033[1m'
    RESET = '\033[0m'


@dataclass
class ArbitrageOpportunity:
    token_address: str
    symbol: str
    quote_symbol: str  # Flashloan currency (WETH, USDC, etc.)
    pair: str  # TOKEN/WETH or TOKEN/USDC
    buy_dex: str
    sell_dex: str
    buy_price: float
    sell_price: float
    price_diff_pct: float
    net_profit_pct: float
    buy_volume_24h: float
    sell_volume_24h: float
    buy_liquidity: float
    sell_liquidity: float
    max_trade_size: float  # Maximum flashloan size this pair can handle
    estimated_profit_usd: float  # Estimated profit for max trade size
    timestamp: str
    
    def to_dict(self) -> dict:
        return {
            'token_address': self.token_address,
            'symbol': self.symbol,
            'quote_symbol': self.quote_symbol,
            'pair': self.pair,
            'buy_dex': self.buy_dex,
            'sell_dex': self.sell_dex,
            'buy_price': self.buy_price,
            'sell_price': self.sell_price,
            'price_diff_pct': self.price_diff_pct,
            'net_profit_pct': self.net_profit_pct,
            'buy_volume_24h': self.buy_volume_24h,
            'sell_volume_24h': self.sell_volume_24h,
            'buy_liquidity': self.buy_liquidity,
            'sell_liquidity': self.sell_liquidity,
            'max_trade_size': self.max_trade_size,
            'estimated_profit_usd': self.estimated_profit_usd,
            'timestamp': self.timestamp,
        }


def colorize(text: str, color: str, bold: bool = False) -> str:
    """Add color to text for terminal output."""
    if bold:
        return f"{Colors.BOLD}{color}{text}{Colors.RESET}"
    return f"{color}{text}{Colors.RESET}"


def format_number(num: float, decimals: int = 2) -> str:
    """Format large numbers with K, M, B suffixes."""
    if num >= 1_000_000_000:
        return f"{num / 1_000_000_000:.{decimals}f}B"
    elif num >= 1_000_000:
        return f"{num / 1_000_000:.{decimals}f}M"
    elif num >= 1_000:
        return f"{num / 1_000:.{decimals}f}K"
    return f"{num:.{decimals}f}"


def alert_sound():
    """Play alert sound (cross-platform)."""
    try:
        print('\a', end='', flush=True)  # Terminal bell
    except:
        pass


def is_flashloan_pair(base_symbol: str, quote_symbol: str) -> tuple:
    """
    Check if pair contains a flashloan-compatible currency.
    Returns (is_valid, token_symbol, quote_symbol) where token is the non-flashloan token.
    """
    base_upper = base_symbol.upper().strip()
    quote_upper = quote_symbol.upper().strip()
    
    # Check if quote token is a flashloan currency (exact match)
    if quote_upper in FLASHLOAN_CURRENCIES:
        return (True, base_symbol, quote_upper)
    
    # Check if base token is a flashloan currency (swap positions)
    if base_upper in FLASHLOAN_CURRENCIES:
        return (True, quote_symbol, base_upper)
    
    return (False, None, None)


def get_base_pairs(verbose: bool = True, max_tokens: int = 200) -> List[dict]:
    """Fetch Base pairs with flashloan-compatible currencies (WETH, USDC, etc.)."""
    all_pairs = []
    seen_addresses = set()
    token_addresses = set()
    
    search_queries = [
        "base", "uniswap", "aerodrome", "base swap", "WETH",
        "sushiswap", "pancakeswap", "balancer", "USDC", "USDbC",
        "DAI", "cbETH", "wstETH",
    ]
    
    if verbose:
        print(colorize("\n📡 Step 1: Collecting token addresses...", Colors.CYAN, bold=True))
        print(colorize(f"   Flashloan currencies: {', '.join(FLASHLOAN_CURRENCIES)}", Colors.YELLOW))
    
    for query in search_queries:
        url = f"{BASE_URL}/search/?q={query}"
        try:
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                data = response.json()
                pairs = data.get('pairs', [])
                
                base_pairs_count = 0
                for pair in pairs:
                    chain_id = pair.get('chainId', '').lower()
                    pair_address = pair.get('pairAddress')
                    
                    if chain_id == 'base':
                        base_token_symbol = pair.get('baseToken', {}).get('symbol', '')
                        quote_token_symbol = pair.get('quoteToken', {}).get('symbol', '')
                        
                        is_valid, _, _ = is_flashloan_pair(base_token_symbol, quote_token_symbol)
                        if not is_valid:
                            continue
                        
                        base_pairs_count += 1
                        if pair_address and pair_address not in seen_addresses:
                            all_pairs.append(pair)
                            seen_addresses.add(pair_address)
                        
                        base_token = pair.get('baseToken', {}).get('address')
                        quote_token = pair.get('quoteToken', {}).get('address')
                        if base_token:
                            token_addresses.add(base_token)
                        if quote_token:
                            token_addresses.add(quote_token)
                
                if verbose:
                    print(f"  ✓ '{query}': {base_pairs_count} Base pairs")
            else:
                if verbose:
                    print(f"  ✗ '{query}': Error {response.status_code}")
        except Exception as e:
            if verbose:
                print(f"  ✗ '{query}': {e}")
    
    if verbose:
        print(colorize(f"\n🔍 Step 2: Querying {len(token_addresses)} tokens...", Colors.CYAN, bold=True))
    
    token_list = list(token_addresses)[:max_tokens]
    
    def fetch_token_pairs(token_addr: str) -> List[dict]:
        """Fetch pairs for a single token with error handling."""
        try:
            url = f"{TOKEN_PAIRS_BASE_URL}/base/{token_addr}"
            response = requests.get(url, timeout=API_TIMEOUT)
            if response.status_code == 200:
                data = response.json()
                pairs = data if isinstance(data, list) else data.get('pairs', [])
                
                valid_pairs = []
                for pair in pairs:
                    base_token_symbol = pair.get('baseToken', {}).get('symbol', '')
                    quote_token_symbol = pair.get('quoteToken', {}).get('symbol', '')
                    
                    is_valid, _, _ = is_flashloan_pair(base_token_symbol, quote_token_symbol)
                    if is_valid:
                        pair_address = pair.get('pairAddress')
                        if pair_address:
                            valid_pairs.append(pair)
                
                return valid_pairs
            elif response.status_code == 429:
                time.sleep(1)  # Rate limited, wait longer
        except requests.exceptions.RequestException as e:
            if verbose:
                logging.debug(f"Error fetching {token_addr[:8]}: {e}")
        except Exception as e:
            if verbose:
                logging.debug(f"Unexpected error for {token_addr[:8]}: {e}")
        return []
    
    # Use ThreadPoolExecutor for concurrent requests
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = {executor.submit(fetch_token_pairs, token): token for token in token_list}
        completed = 0
        
        for future in as_completed(futures):
            completed += 1
            try:
                pairs = future.result()
                for pair in pairs:
                    pair_address = pair.get('pairAddress')
                    if pair_address and pair_address not in seen_addresses:
                        all_pairs.append(pair)
                        seen_addresses.add(pair_address)
                
                if verbose and completed % 20 == 0:
                    print(f"  Progress: {completed}/{len(token_list)} tokens, {len(all_pairs)} pairs")
            except Exception as e:
                if verbose:
                    logging.debug(f"Future error: {e}")
            
            time.sleep(RATE_LIMIT_DELAY)  # Rate limiting
    
    sorted_pairs = sorted(
        all_pairs, 
        key=lambda p: float(p.get('volume', {}).get('h24', 0) or 0), 
        reverse=True
    )[:500]
    
    if verbose:
        print(colorize(f"\n✅ Collected {len(sorted_pairs)} pairs\n", Colors.GREEN, bold=True))
    
    return sorted_pairs


def calculate_max_trade_size(buy_liquidity: float, sell_liquidity: float) -> float:
    """
    Calculate maximum safe trade size based on pool liquidity.
    Uses 10% of minimum liquidity as safe trade size to minimize slippage.
    """
    min_liquidity = min(buy_liquidity, sell_liquidity)
    return min_liquidity / MIN_LIQUIDITY_MULTIPLIER


def analyze_arbitrage_opportunities(
    pairs: List[dict],
    min_diff: float = 0.5,
    min_volume: float = 1000,
    min_liquidity: float = 5000,
    min_trade_size: float = 1000,  # Minimum flashloan size worth executing
    include_all_dexes: bool = True,
) -> List[ArbitrageOpportunity]:
    """Find arbitrage opportunities across all DEX pairs."""
    
    # Group pairs by token AND quote currency (for same-pair comparison)
    # Key: (token_address, quote_symbol) -> ensures we compare same trading pairs
    token_data = defaultdict(list)
    
    for pair in pairs:
        base_symbol = pair.get('baseToken', {}).get('symbol', '')
        quote_symbol = pair.get('quoteToken', {}).get('symbol', '')
        
        is_valid, token_symbol, fl_currency = is_flashloan_pair(base_symbol, quote_symbol)
        if not is_valid:
            continue
        
        # Get price information
        price_usd = float(pair.get('priceUsd', 0) or 0)
        price_native = float(pair.get('priceNative', 0) or 0)
        
        # Determine which is the token and which is the flashloan currency
        if base_symbol.upper().strip() == token_symbol.upper().strip():
            # Token is base, use USD price directly
            token_addr = pair.get('baseToken', {}).get('address')
            price = price_usd
        else:
            # Token is quote, use native price (quote/base ratio)
            token_addr = pair.get('quoteToken', {}).get('address')
            price = price_native if price_native > 0 else (1 / price_usd if price_usd > 0 else 0)
        
        dex_id = pair.get('dexId', '').lower()
        volume_24h = float(pair.get('volume', {}).get('h24', 0) or 0)
        liquidity = float(pair.get('liquidity', {}).get('usd', 0) or 0)
        
        if price > 0 and volume_24h >= min_volume and liquidity >= min_liquidity:
            # Group by token + quote currency to compare same pairs
            key = (token_addr, fl_currency)
            token_data[key].append({
                'dex': dex_id,
                'price': price,
                'volume': volume_24h,
                'liquidity': liquidity,
                'symbol': token_symbol,
                'quote_symbol': fl_currency,
                'pair': f"{token_symbol}/{fl_currency}",
                'token_addr': token_addr,
            })
    
    opportunities = []
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    for (token_addr, quote_sym), dex_entries in token_data.items():
        if len(dex_entries) < 2:
            continue
        
        # Compare all DEX pairs for same token/quote combination
        for i, entry1 in enumerate(dex_entries):
            for entry2 in dex_entries[i+1:]:
                # Skip if same DEX (no arbitrage possible)
                if entry1['dex'] == entry2['dex']:
                    continue
                
                # Skip if either price is invalid
                if entry1['price'] <= 0 or entry2['price'] <= 0:
                    continue
                
                # Determine buy/sell direction
                if entry1['price'] < entry2['price']:
                    buy_entry, sell_entry = entry1, entry2
                else:
                    buy_entry, sell_entry = entry2, entry1
                
                # Calculate maximum safe trade size
                max_trade = calculate_max_trade_size(
                    buy_entry['liquidity'],
                    sell_entry['liquidity']
                )
                
                # Skip if trade size too small for flashloan
                if max_trade < min_trade_size:
                    continue
                
                price_diff_pct = ((sell_entry['price'] - buy_entry['price']) / buy_entry['price']) * 100
                
                # Calculate net profit after fees
                buy_fee = DEX_FEES.get(buy_entry['dex'], 0.3)
                sell_fee = DEX_FEES.get(sell_entry['dex'], 0.3)
                total_fee_pct = buy_fee + sell_fee + FLASHLOAN_FEE_PCT
                
                # Net profit = price difference - trading fees - flashloan fee
                net_profit_pct = price_diff_pct - total_fee_pct
                
                # Calculate estimated profit in USD for max trade size
                estimated_profit = (max_trade * net_profit_pct / 100) - GAS_COST_USD
                
                # Skip if estimated profit is negative after gas
                if estimated_profit <= 0:
                    continue
                
                if price_diff_pct >= min_diff:
                    opportunities.append(ArbitrageOpportunity(
                        token_address=token_addr,
                        symbol=buy_entry['symbol'],
                        quote_symbol=buy_entry['quote_symbol'],
                        pair=buy_entry['pair'],
                        buy_dex=buy_entry['dex'],
                        sell_dex=sell_entry['dex'],
                        buy_price=buy_entry['price'],
                        sell_price=sell_entry['price'],
                        price_diff_pct=price_diff_pct,
                        net_profit_pct=net_profit_pct,
                        buy_volume_24h=buy_entry['volume'],
                        sell_volume_24h=sell_entry['volume'],
                        buy_liquidity=buy_entry['liquidity'],
                        sell_liquidity=sell_entry['liquidity'],
                        max_trade_size=max_trade,
                        estimated_profit_usd=estimated_profit,
                        timestamp=timestamp,
                    ))
    
    # Sort by estimated profit in USD (most profitable first)
    return sorted(opportunities, key=lambda x: x.estimated_profit_usd, reverse=True)


def truncate_address(addr: str, length: int = 8) -> str:
    """Truncate address to show first and last few characters."""
    if len(addr) <= length * 2 + 3:
        return addr
    return f"{addr[:length]}...{addr[-length:]}"


def print_opportunities(
    opportunities: List[ArbitrageOpportunity],
    show_all: bool = False,
    alert_threshold: float = 2.0,
) -> None:
    """Display arbitrage opportunities in a formatted table."""
    
    if not opportunities:
        print(colorize("\n⚠️  No arbitrage opportunities found with current filters.\n", Colors.YELLOW))
        return
    
    # Check for high-value opportunities
    high_value_opps = [o for o in opportunities if o.estimated_profit_usd >= alert_threshold]
    if high_value_opps:
        alert_sound()
        print(colorize(f"\n🚨 ALERT: {len(high_value_opps)} HIGH-VALUE OPPORTUNITIES (>${alert_threshold:.0f} profit)! 🚨", Colors.RED, bold=True))
    
    print(colorize(f"\n{'═'*160}", Colors.BLUE))
    print(colorize(f"📊 ARBITRAGE OPPORTUNITIES ({len(opportunities)} found) - {datetime.now().strftime('%H:%M:%S')}", Colors.CYAN, bold=True))
    print(colorize(f"{'═'*160}", Colors.BLUE))
    
    # Header
    header = (
        f"{'#':<4} "
        f"{'Pair':<14} "
        f"{'Route':<22} "
        f"{'Buy $':<14} "
        f"{'Sell $':<14} "
        f"{'Diff %':<10} "
        f"{'Net %':<10} "
        f"{'Max FL $':<12} "
        f"{'Est Profit':<12} "
        f"{'Status':<8}"
    )
    print(colorize(header, Colors.WHITE, bold=True))
    print(colorize("─" * 140, Colors.BLUE))
    
    display_opps = opportunities if show_all else opportunities[:25]
    
    for idx, opp in enumerate(display_opps, 1):
        # Color code based on estimated profit in USD
        if opp.estimated_profit_usd >= 100:
            row_color = Colors.GREEN
            profit_indicator = "🔥 HOT"
        elif opp.estimated_profit_usd >= 50:
            row_color = Colors.YELLOW
            profit_indicator = "✨ GOOD"
        elif opp.estimated_profit_usd >= 10:
            row_color = Colors.WHITE
            profit_indicator = "📈 OK"
        else:
            row_color = Colors.CYAN
            profit_indicator = "💡"
        
        # Create route string (buy_dex → sell_dex)
        route_str = f"{opp.buy_dex[:9]}→{opp.sell_dex[:9]}"
        
        row = (
            f"{idx:<4} "
            f"{opp.pair:<14} "
            f"{route_str:<22} "
            f"${opp.buy_price:<13.6f} "
            f"${opp.sell_price:<13.6f} "
            f"{opp.price_diff_pct:>+8.2f}% "
            f"{opp.net_profit_pct:>+8.2f}% "
            f"${format_number(opp.max_trade_size):<11} "
            f"${format_number(opp.estimated_profit_usd):<11} "
            f"{profit_indicator}"
        )
        print(colorize(row, row_color))
    
    print(colorize("─" * 140, Colors.BLUE))
    
    if not show_all and len(opportunities) > 25:
        print(colorize(f"\n... and {len(opportunities) - 25} more. Use --all to show all.", Colors.YELLOW))
    
    # Summary box
    total_profit = sum(o.estimated_profit_usd for o in opportunities)
    print(colorize(f"\n┌{'─'*90}┐", Colors.CYAN))
    print(colorize(f"│ 📈 Summary: {len(opportunities)} flashloan-ready opportunities{' '*(91-45-len(str(len(opportunities))))}│", Colors.CYAN))
    print(colorize(f"│ 💰 Total potential profit: ${format_number(total_profit)}{' '*(91-27-len(format_number(total_profit)))}│", Colors.CYAN))
    
    if opportunities:
        best = opportunities[0]
        best_line = f"│ 🏆 Best: {best.pair} | {best.buy_dex}→{best.sell_dex} | ${format_number(best.estimated_profit_usd)} profit"
        padding = 91 - len(best_line)
        print(colorize(f"{best_line}{' '*padding}│", Colors.GREEN))
        
        # Show flashloan details
        fl_line = f"│ 🔄 Flashloan size: ${format_number(best.max_trade_size)} {best.quote_symbol}"
        padding2 = 91 - len(fl_line)
        print(colorize(f"{fl_line}{' '*padding2}│", Colors.YELLOW))
        
        fl_line2 = f"│ 📊 Net profit after fees: {best.net_profit_pct:+.2f}% | Gas: ${GAS_COST_USD:.2f}"
        padding3 = 91 - len(fl_line2)
        print(colorize(f"{fl_line2}{' '*padding3}│", Colors.YELLOW))
    
    print(colorize(f"└{'─'*90}┘", Colors.CYAN))


def export_to_csv(opportunities: List[ArbitrageOpportunity], filename: str) -> None:
    """Export opportunities to CSV file."""
    if not opportunities:
        print("No opportunities to export.")
        return
    
    with open(filename, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=opportunities[0].to_dict().keys())
        writer.writeheader()
        for opp in opportunities:
            writer.writerow(opp.to_dict())
    
    print(colorize(f"\n💾 Exported {len(opportunities)} opportunities to {filename}", Colors.GREEN))


def export_to_json(opportunities: List[ArbitrageOpportunity], filename: str) -> None:
    """Export opportunities to JSON file."""
    if not opportunities:
        print("No opportunities to export.")
        return
    
    with open(filename, 'w') as f:
        json.dump([opp.to_dict() for opp in opportunities], f, indent=2)
    
    print(colorize(f"\n💾 Exported {len(opportunities)} opportunities to {filename}", Colors.GREEN))


def run_monitor(
    interval: int,
    min_diff: float,
    min_volume: float,
    min_liquidity: float,
    min_trade_size: float,
    alert_threshold: float,
    export_csv: Optional[str],
    export_json: Optional[str],
    quiet: bool,
) -> None:
    """Run continuous monitoring mode."""
    print(colorize("\n🔄 Starting continuous monitoring mode...", Colors.CYAN, bold=True))
    print(f"   Interval: {interval}s | Min Diff: {min_diff}% | Min Vol: ${min_volume}")
    print(f"   Min Liquidity: ${min_liquidity} | Min Flashloan: ${min_trade_size}")
    print(colorize("   Press Ctrl+C to stop\n", Colors.YELLOW))
    
    iteration = 0
    while True:
        try:
            iteration += 1
            print(colorize(f"\n{'='*60}", Colors.BLUE))
            print(colorize(f"🔄 Scan #{iteration} - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", Colors.CYAN, bold=True))
            print(colorize(f"{'='*60}", Colors.BLUE))
            
            pairs = get_base_pairs(verbose=not quiet)
            opportunities = analyze_arbitrage_opportunities(
                pairs,
                min_diff=min_diff,
                min_volume=min_volume,
                min_liquidity=min_liquidity,
                min_trade_size=min_trade_size,
            )
            
            print_opportunities(opportunities, alert_threshold=alert_threshold)
            
            # Export if specified
            if export_csv:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                export_to_csv(opportunities, f"{export_csv}_{timestamp}.csv")
            
            if export_json:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                export_to_json(opportunities, f"{export_json}_{timestamp}.json")
            
            print(colorize(f"\n⏳ Next scan in {interval} seconds...", Colors.YELLOW))
            time.sleep(interval)
            
        except KeyboardInterrupt:
            print(colorize("\n\n👋 Monitoring stopped.", Colors.CYAN))
            break


def main():
    # Configure logging
    logging.basicConfig(
        level=logging.WARNING,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )
    
    parser = argparse.ArgumentParser(
        description="🔍 Arbitrage Opportunity Finder for Base Chain DEXes",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python dex.py                          # Run once with defaults
  python dex.py --monitor --interval 60  # Monitor every 60 seconds
  python dex.py --min-diff 1.0           # Only show >1% price differences
  python dex.py --export-csv arb         # Export results to CSV
  python dex.py --all                    # Show all opportunities
        """
    )
    
    parser.add_argument('--monitor', '-m', action='store_true',
                        help='Enable continuous monitoring mode')
    parser.add_argument('--interval', '-i', type=int, default=120,
                        help='Monitoring interval in seconds (default: 120)')
    parser.add_argument('--min-diff', '-d', type=float, default=0.5,
                        help='Minimum price difference %% (default: 0.5)')
    parser.add_argument('--min-volume', '-v', type=float, default=1000,
                        help='Minimum 24h volume in USD (default: 1000)')
    parser.add_argument('--min-liquidity', '-l', type=float, default=10000,
                        help='Minimum liquidity in USD (default: 10000)')
    parser.add_argument('--min-trade-size', '-t', type=float, default=1000,
                        help='Minimum flashloan trade size in USD (default: 1000)')
    parser.add_argument('--alert-threshold', '-a', type=float, default=50,
                        help='Estimated profit USD threshold for alerts (default: 50)')
    parser.add_argument('--export-csv', type=str, default=None,
                        help='Export results to CSV (provide base filename)')
    parser.add_argument('--export-json', type=str, default=None,
                        help='Export results to JSON (provide base filename)')
    parser.add_argument('--all', action='store_true',
                        help='Show all opportunities (default: top 25)')
    parser.add_argument('--quiet', '-q', action='store_true',
                        help='Reduce output verbosity')
    parser.add_argument('--debug', action='store_true',
                        help='Enable debug logging')
    
    args = parser.parse_args()
    
    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)
    
    print(colorize("""
    ╔═══════════════════════════════════════════════════════════╗
    ║     🚀 BASE CHAIN ARBITRAGE FINDER v2.0                  ║
    ║     Scanning: Uniswap, Aerodrome, SushiSwap, & more      ║
    ╚═══════════════════════════════════════════════════════════╝
    """, Colors.CYAN, bold=True))
    
    if args.monitor:
        run_monitor(
            interval=args.interval,
            min_diff=args.min_diff,
            min_volume=args.min_volume,
            min_liquidity=args.min_liquidity,
            min_trade_size=args.min_trade_size,
            alert_threshold=args.alert_threshold,
            export_csv=args.export_csv,
            export_json=args.export_json,
            quiet=args.quiet,
        )
    else:
        # Single run
        pairs = get_base_pairs(verbose=not args.quiet)
        opportunities = analyze_arbitrage_opportunities(
            pairs,
            min_diff=args.min_diff,
            min_volume=args.min_volume,
            min_liquidity=args.min_liquidity,
            min_trade_size=args.min_trade_size,
        )
        
        print_opportunities(
            opportunities,
            show_all=args.all,
            alert_threshold=args.alert_threshold,
        )
        
        if args.export_csv:
            export_to_csv(opportunities, f"{args.export_csv}.csv")
        
        if args.export_json:
            export_to_json(opportunities, f"{args.export_json}.json")


if __name__ == "__main__":
    main()
