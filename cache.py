"""
Redis cache manager for arbitrage opportunities
"""
import json
import redis
from typing import List, Dict, Optional
import config

class RedisCache:
    def __init__(self):
        self.redis_client = redis.Redis(
            host=config.REDIS_HOST,
            port=config.REDIS_PORT,
            password=config.REDIS_PASSWORD,
            db=config.REDIS_DB,
            decode_responses=True
        )
        self.pubsub = self.redis_client.pubsub()
        
    def set_opportunities(self, opportunities: List[Dict], ttl: int = config.CACHE_TTL_OPPORTUNITIES):
        """Store opportunities in Redis with TTL"""
        data = json.dumps(opportunities)
        self.redis_client.setex(config.REDIS_KEY_OPPORTUNITIES, ttl, data)
        
    def get_opportunities(self) -> Optional[List[Dict]]:
        """Retrieve opportunities from Redis"""
        data = self.redis_client.get(config.REDIS_KEY_OPPORTUNITIES)
        if data:
            return json.loads(data)
        return None
    
    def set_scan_status(self, status: Dict):
        """Store scan status"""
        data = json.dumps(status)
        self.redis_client.set(config.REDIS_KEY_SCAN_STATUS, data)
        
    def get_scan_status(self) -> Optional[Dict]:
        """Get scan status"""
        data = self.redis_client.get(config.REDIS_KEY_SCAN_STATUS)
        if data:
            return json.loads(data)
        return None
    
    def set_scan_stats(self, stats: Dict):
        """Store scan statistics"""
        data = json.dumps(stats)
        self.redis_client.set(config.REDIS_KEY_SCAN_STATS, data)
        
    def get_scan_stats(self) -> Optional[Dict]:
        """Get scan statistics"""
        data = self.redis_client.get(config.REDIS_KEY_SCAN_STATS)
        if data:
            return json.loads(data)
        return None
    
    def set_config(self, config_data: Dict):
        """Store configuration"""
        data = json.dumps(config_data)
        self.redis_client.set(config.REDIS_KEY_CONFIG, data)
        
    def get_config(self) -> Optional[Dict]:
        """Get configuration"""
        data = self.redis_client.get(config.REDIS_KEY_CONFIG)
        if data:
            return json.loads(data)
        return {
            'min_diff': config.DEFAULT_MIN_DIFF,
            'min_volume': config.DEFAULT_MIN_VOLUME,
            'min_liquidity': config.DEFAULT_MIN_LIQUIDITY,
            'min_trade_size': config.DEFAULT_MIN_TRADE_SIZE,
            'alert_threshold': config.DEFAULT_ALERT_THRESHOLD,
            'scan_interval': config.SCAN_INTERVAL,
            'max_tokens': config.DEFAULT_MAX_TOKENS,
        }
    
    def publish_update(self, event_type: str, data: Dict):
        """Publish update to subscribers"""
        message = json.dumps({
            'type': event_type,
            'data': data
        })
        self.redis_client.publish(config.REDIS_CHANNEL_UPDATES, message)
        
    def subscribe_updates(self):
        """Subscribe to updates channel"""
        self.pubsub.subscribe(config.REDIS_CHANNEL_UPDATES)
        return self.pubsub
    
    def ping(self) -> bool:
        """Check Redis connection"""
        try:
            return self.redis_client.ping()
        except:
            return False
