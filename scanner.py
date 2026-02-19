"""
Background scanner service that continuously monitors for arbitrage opportunities
"""
import threading
import time
import logging
from datetime import datetime
from typing import Dict

import config
from cache import RedisCache
from dex import get_base_pairs, analyze_arbitrage_opportunities

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ArbitrageScanner:
    def __init__(self):
        self.cache = RedisCache()
        self.running = False
        self.thread = None
        self.scan_count = 0
        self.last_scan_time = None
        self.last_scan_duration = 0
        
    def start(self):
        """Start the background scanner"""
        if self.running:
            logger.warning("Scanner already running")
            return
            
        self.running = True
        self.thread = threading.Thread(target=self._scan_loop, daemon=True)
        self.thread.start()
        logger.info("Scanner started")
        
    def stop(self):
        """Stop the background scanner"""
        self.running = False
        if self.thread:
            self.thread.join(timeout=5)
        logger.info("Scanner stopped")
        
    def _scan_loop(self):
        """Main scanning loop"""
        while self.running:
            try:
                self._perform_scan()
                
                # Get scan interval from config
                scan_config = self.cache.get_config()
                interval = scan_config.get('scan_interval', config.SCAN_INTERVAL)
                
                # Wait for next scan
                time.sleep(interval)
                
            except Exception as e:
                logger.error(f"Error in scan loop: {e}", exc_info=True)
                time.sleep(10)  # Wait before retrying on error
                
    def _perform_scan(self):
        """Perform a single scan"""
        start_time = time.time()
        self.scan_count += 1
        
        # Update scan status
        self.cache.set_scan_status({
            'status': 'scanning',
            'scan_count': self.scan_count,
            'started_at': datetime.now().isoformat()
        })
        
        # Publish scanning event
        self.cache.publish_update('scan_started', {
            'scan_count': self.scan_count
        })
        
        try:
            # Get configuration
            scan_config = self.cache.get_config()
            
            # Fetch pairs
            logger.info(f"Scan #{self.scan_count}: Fetching pairs...")
            pairs = get_base_pairs(
                verbose=False,
                max_tokens=scan_config.get('max_tokens', config.DEFAULT_MAX_TOKENS)
            )
            
            # Analyze opportunities
            logger.info(f"Scan #{self.scan_count}: Analyzing {len(pairs)} pairs...")
            opportunities = analyze_arbitrage_opportunities(
                pairs,
                min_diff=scan_config.get('min_diff', config.DEFAULT_MIN_DIFF),
                min_volume=scan_config.get('min_volume', config.DEFAULT_MIN_VOLUME),
                min_liquidity=scan_config.get('min_liquidity', config.DEFAULT_MIN_LIQUIDITY),
                min_trade_size=scan_config.get('min_trade_size', config.DEFAULT_MIN_TRADE_SIZE),
            )
            
            # Convert to dict format
            opportunities_data = [opp.to_dict() for opp in opportunities]
            
            # Store in cache
            self.cache.set_opportunities(opportunities_data)
            
            # Calculate stats
            scan_duration = time.time() - start_time
            self.last_scan_time = datetime.now()
            self.last_scan_duration = scan_duration
            
            total_profit = sum(opp.estimated_profit_usd for opp in opportunities)
            high_value = [o for o in opportunities if o.estimated_profit_usd >= scan_config.get('alert_threshold', 50)]
            
            stats = {
                'scan_count': self.scan_count,
                'last_scan': self.last_scan_time.isoformat(),
                'scan_duration': round(scan_duration, 2),
                'pairs_analyzed': len(pairs),
                'opportunities_found': len(opportunities),
                'high_value_count': len(high_value),
                'total_profit': round(total_profit, 2),
                'best_opportunity': opportunities[0].to_dict() if opportunities else None
            }
            
            self.cache.set_scan_stats(stats)
            
            # Update scan status
            self.cache.set_scan_status({
                'status': 'idle',
                'scan_count': self.scan_count,
                'last_scan': self.last_scan_time.isoformat(),
                'duration': round(scan_duration, 2)
            })
            
            # Publish completion event
            self.cache.publish_update('scan_completed', stats)
            
            logger.info(
                f"Scan #{self.scan_count} completed: "
                f"{len(opportunities)} opportunities found, "
                f"{len(high_value)} high-value, "
                f"took {scan_duration:.2f}s"
            )
            
        except Exception as e:
            logger.error(f"Error during scan: {e}", exc_info=True)
            self.cache.set_scan_status({
                'status': 'error',
                'error': str(e),
                'scan_count': self.scan_count
            })
            self.cache.publish_update('scan_error', {
                'error': str(e)
            })
            
    def trigger_manual_scan(self) -> Dict:
        """Trigger a manual scan immediately"""
        if not self.running:
            return {'success': False, 'message': 'Scanner not running'}
            
        # Create a separate thread for manual scan
        scan_thread = threading.Thread(target=self._perform_scan, daemon=True)
        scan_thread.start()
        
        return {'success': True, 'message': 'Manual scan triggered'}
