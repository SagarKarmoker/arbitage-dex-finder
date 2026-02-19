"""
Flask web server for arbitrage opportunity dashboard
"""
from flask import Flask, render_template, jsonify, request
from flask_socketio import SocketIO, emit
from flask_cors import CORS
import logging
import threading

import config
from cache import RedisCache
from scanner import ArbitrageScanner

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = config.SECRET_KEY
CORS(app)

# Initialize SocketIO
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# Initialize cache and scanner
cache = RedisCache()
scanner = ArbitrageScanner()


# ============================================================================
# WebSocket Event Handlers
# ============================================================================

@socketio.on('connect')
def handle_connect():
    """Handle client connection"""
    logger.info(f"Client connected: {request.sid}")
    emit('connected', {'message': 'Connected to arbitrage scanner'})


@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection"""
    logger.info(f"Client disconnected: {request.sid}")


def redis_listener():
    """Listen for Redis pub/sub messages and broadcast to clients"""
    pubsub = cache.subscribe_updates()
    for message in pubsub.listen():
        if message['type'] == 'message':
            import json
            data = json.loads(message['data'])
            socketio.emit('update', data)


# ============================================================================
# REST API Endpoints
# ============================================================================

@app.route('/')
def index():
    """Serve main dashboard"""
    return render_template('index.html')


@app.route('/api/health')
def health():
    """Health check endpoint"""
    redis_ok = cache.ping()
    scanner_ok = scanner.running
    
    return jsonify({
        'status': 'healthy' if (redis_ok and scanner_ok) else 'degraded',
        'redis': redis_ok,
        'scanner': scanner_ok
    })


@app.route('/api/opportunities')
def get_opportunities():
    """Get latest arbitrage opportunities"""
    opportunities = cache.get_opportunities()
    
    if opportunities is None:
        return jsonify({
            'success': False,
            'message': 'No data available yet. Scanner is warming up.'
        }), 404
        
    return jsonify({
        'success': True,
        'count': len(opportunities),
        'opportunities': opportunities
    })


@app.route('/api/stats')
def get_stats():
    """Get scan statistics"""
    stats = cache.get_scan_stats()
    status = cache.get_scan_status()
    
    return jsonify({
        'success': True,
        'stats': stats,
        'status': status
    })


@app.route('/api/config', methods=['GET'])
def get_config():
    """Get current configuration"""
    config_data = cache.get_config()
    return jsonify({
        'success': True,
        'config': config_data
    })


@app.route('/api/config', methods=['POST'])
def update_config():
    """Update configuration"""
    try:
        data = request.get_json()
        
        # Validate input
        required_fields = ['min_diff', 'min_volume', 'min_liquidity', 'min_trade_size', 'scan_interval']
        for field in required_fields:
            if field not in data:
                return jsonify({
                    'success': False,
                    'message': f'Missing required field: {field}'
                }), 400
        
        # Store config
        cache.set_config(data)
        
        return jsonify({
            'success': True,
            'message': 'Configuration updated successfully'
        })
        
    except Exception as e:
        logger.error(f"Error updating config: {e}")
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500


@app.route('/api/scan', methods=['POST'])
def trigger_scan():
    """Trigger manual scan"""
    result = scanner.trigger_manual_scan()
    return jsonify(result)


@app.route('/api/scanner/start', methods=['POST'])
def start_scanner():
    """Start the scanner"""
    try:
        scanner.start()
        return jsonify({
            'success': True,
            'message': 'Scanner started'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500


@app.route('/api/scanner/stop', methods=['POST'])
def stop_scanner():
    """Stop the scanner"""
    try:
        scanner.stop()
        return jsonify({
            'success': True,
            'message': 'Scanner stopped'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500


# ============================================================================
# Application Startup
# ============================================================================

def initialize_app():
    """Initialize application on startup"""
    logger.info("Initializing Arbitrage Dashboard...")
    
    # Check Redis connection
    if not cache.ping():
        logger.error("Cannot connect to Redis!")
        return False
    
    logger.info("Redis connection OK")
    
    # Initialize default config if not exists
    if cache.get_config() is None:
        cache.set_config({
            'min_diff': config.DEFAULT_MIN_DIFF,
            'min_volume': config.DEFAULT_MIN_VOLUME,
            'min_liquidity': config.DEFAULT_MIN_LIQUIDITY,
            'min_trade_size': config.DEFAULT_MIN_TRADE_SIZE,
            'alert_threshold': config.DEFAULT_ALERT_THRESHOLD,
            'scan_interval': config.SCAN_INTERVAL,
            'max_tokens': config.DEFAULT_MAX_TOKENS,
        })
    
    # Start scanner if auto-scan enabled
    if config.AUTO_SCAN_ENABLED:
        scanner.start()
        logger.info("Auto-scan enabled - scanner started")
    
    # Start Redis listener in background
    listener_thread = threading.Thread(target=redis_listener, daemon=True)
    listener_thread.start()
    logger.info("Redis listener started")
    
    logger.info("Application initialized successfully!")
    return True


if __name__ == '__main__':
    if initialize_app():
        socketio.run(
            app,
            host=config.HOST,
            port=config.PORT,
            debug=config.DEBUG,
            allow_unsafe_werkzeug=True
        )
    else:
        logger.error("Failed to initialize application")
        exit(1)
