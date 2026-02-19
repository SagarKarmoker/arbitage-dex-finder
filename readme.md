# Run once with defaults (min $1000 flashloan, $10K liquidity)
python dex.py

# Continuous monitoring every 60 seconds
python dex.py --monitor --interval 60

# High liquidity pairs only (can handle $5K+ flashloans)
python dex.py --min-liquidity 50000 --min-trade-size 5000

# Lower thresholds to find more opportunities
python dex.py --min-diff 0.3 --min-volume 500

# Only show high-profit opportunities ($100+ estimated profit)
python dex.py --alert-threshold 100

# Export results for analysis
python dex.py --export-csv arbitrage_results

# Show all opportunities (not just top 25)
python dex.py --all

# Quiet mode (less verbose)
python dex.py -q --monitor
