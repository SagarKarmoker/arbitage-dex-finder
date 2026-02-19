import os
from typing import Optional

# Redis Configuration
REDIS_HOST = os.getenv('REDIS_HOST', 'localhost')
REDIS_PORT = int(os.getenv('REDIS_PORT', 6379))
REDIS_PASSWORD = os.getenv('REDIS_PASSWORD', None)
REDIS_DB = int(os.getenv('REDIS_DB', 0))

# Cache TTLs (in seconds)
CACHE_TTL_PAIRS = 60  # Cache pair data for 60 seconds
CACHE_TTL_OPPORTUNITIES = 30  # Cache opportunities for 30 seconds

# Scanner Configuration
SCAN_INTERVAL = int(os.getenv('SCAN_INTERVAL', 120))  # Default 120 seconds
AUTO_SCAN_ENABLED = os.getenv('AUTO_SCAN_ENABLED', 'true').lower() == 'true'

# Flask Configuration
SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')
HOST = os.getenv('HOST', '0.0.0.0')
PORT = int(os.getenv('PORT', 5000))
DEBUG = os.getenv('DEBUG', 'false').lower() == 'true'

# Scanner Defaults
DEFAULT_MIN_DIFF = 0.5
DEFAULT_MIN_VOLUME = 1000
DEFAULT_MIN_LIQUIDITY = 10000
DEFAULT_MIN_TRADE_SIZE = 1000
DEFAULT_ALERT_THRESHOLD = 50
DEFAULT_MAX_TOKENS = 200

# Redis Keys
REDIS_KEY_OPPORTUNITIES = 'arbitrage:opportunities'
REDIS_KEY_SCAN_STATUS = 'arbitrage:scan_status'
REDIS_KEY_SCAN_STATS = 'arbitrage:scan_stats'
REDIS_KEY_CONFIG = 'arbitrage:config'
REDIS_CHANNEL_UPDATES = 'arbitrage:updates'
