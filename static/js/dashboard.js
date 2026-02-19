// Socket.IO connection
const socket = io();

// Global state
let allOpportunities = [];
let filteredOpportunities = [];
let currentConfig = {};

// ============================================================================
// Socket.IO Event Handlers
// ============================================================================

socket.on('connect', () => {
    console.log('Connected to server');
    updateConnectionStatus(true);
    loadInitialData();
});

socket.on('disconnect', () => {
    console.log('Disconnected from server');
    updateConnectionStatus(false);
});

socket.on('update', (data) => {
    console.log('Update received:', data.type);
    
    if (data.type === 'scan_started') {
        showScanningIndicator();
    } else if (data.type === 'scan_completed') {
        hideScanningIndicator();
        loadOpportunities();
        loadStats();
        showNotification('Scan completed', `Found ${data.data.opportunities_found} opportunities`);
    } else if (data.type === 'scan_error') {
        hideScanningIndicator();
        showNotification('Scan error', data.data.error, 'error');
    }
});

// ============================================================================
// Data Loading Functions
// ============================================================================

async function loadInitialData() {
    await Promise.all([
        loadOpportunities(),
        loadStats(),
        loadConfig()
    ]);
}

async function loadOpportunities() {
    try {
        const response = await fetch('/api/opportunities');
        const data = await response.json();
        
        if (data.success) {
            allOpportunities = data.opportunities;
            applyFilters();
        } else {
            document.getElementById('opportunities-tbody').innerHTML = `
                <tr>
                    <td colspan="10" class="text-center text-muted py-5">
                        <i class="fas fa-info-circle fa-2x mb-3"></i>
                        <p>${data.message}</p>
                    </td>
                </tr>
            `;
        }
    } catch (error) {
        console.error('Error loading opportunities:', error);
    }
}

async function loadStats() {
    try {
        const response = await fetch('/api/stats');
        const data = await response.json();
        
        if (data.success && data.stats) {
            const stats = data.stats;
            document.getElementById('stat-opportunities').textContent = stats.opportunities_found || 0;
            document.getElementById('stat-profit').textContent = '$' + formatNumber(stats.total_profit || 0);
            document.getElementById('stat-highvalue').textContent = stats.high_value_count || 0;
            
            if (stats.last_scan) {
                const lastScan = new Date(stats.last_scan);
                document.getElementById('stat-lastscan').textContent = formatTime(lastScan);
                document.getElementById('stat-duration').textContent = `(${stats.scan_duration}s)`;
            }
        }
    } catch (error) {
        console.error('Error loading stats:', error);
    }
}

async function loadConfig() {
    try {
        const response = await fetch('/api/config');
        const data = await response.json();
        
        if (data.success) {
            currentConfig = data.config;
            populateSettingsForm(currentConfig);
        }
    } catch (error) {
        console.error('Error loading config:', error);
    }
}

// ============================================================================
// Display Functions
// ============================================================================

function renderOpportunities(opportunities) {
    const tbody = document.getElementById('opportunities-tbody');
    
    if (opportunities.length === 0) {
        tbody.innerHTML = `
            <tr>
                <td colspan="10" class="text-center text-muted py-5">
                    <i class="fas fa-search fa-2x mb-3"></i>
                    <p>No opportunities found matching your filters</p>
                </td>
            </tr>
        `;
        return;
    }
    
    tbody.innerHTML = opportunities.map((opp, index) => {
        const statusBadge = getStatusBadge(opp.estimated_profit_usd);
        const rowClass = getRowClass(opp.estimated_profit_usd);
        
        return `
            <tr class="${rowClass}">
                <td>${index + 1}</td>
                <td><strong>${opp.pair}</strong></td>
                <td>
                    <span class="badge bg-primary">${opp.buy_dex}</span>
                    <i class="fas fa-arrow-right mx-1"></i>
                    <span class="badge bg-success">${opp.sell_dex}</span>
                </td>
                <td>$${opp.buy_price.toFixed(6)}</td>
                <td>$${opp.sell_price.toFixed(6)}</td>
                <td><span class="badge bg-info">${opp.price_diff_pct.toFixed(2)}%</span></td>
                <td><span class="badge bg-warning">${opp.net_profit_pct.toFixed(2)}%</span></td>
                <td>$${formatNumber(opp.max_trade_size)}</td>
                <td class="fw-bold text-success">$${formatNumber(opp.estimated_profit_usd)}</td>
                <td>${statusBadge}</td>
            </tr>
        `;
    }).join('');
}

function getStatusBadge(profit) {
    if (profit >= 100) return '<span class="badge bg-danger">🔥 HOT</span>';
    if (profit >= 50) return '<span class="badge bg-warning">✨ GOOD</span>';
    if (profit >= 10) return '<span class="badge bg-success">📈 OK</span>';
    return '<span class="badge bg-secondary">💡</span>';
}

function getRowClass(profit) {
    if (profit >= 100) return 'table-danger';
    if (profit >= 50) return 'table-warning';
    return '';
}

// ============================================================================
// Filter Functions
// ============================================================================

function applyFilters() {
    const minProfit = parseFloat(document.getElementById('filter-profit').value);
    const minTradeSize = parseFloat(document.getElementById('filter-tradesize').value);
    const quoteFilter = document.getElementById('filter-quote').value;
    
    filteredOpportunities = allOpportunities.filter(opp => {
        if (opp.estimated_profit_usd < minProfit) return false;
        if (opp.max_trade_size < minTradeSize) return false;
        if (quoteFilter && opp.quote_symbol !== quoteFilter) return false;
        return true;
    });
    
    renderOpportunities(filteredOpportunities);
}

// ============================================================================
// Settings Functions
// ============================================================================

function populateSettingsForm(config) {
    document.getElementById('setting-mindiff').value = config.min_diff;
    document.getElementById('setting-minvolume').value = config.min_volume;
    document.getElementById('setting-minliquidity').value = config.min_liquidity;
    document.getElementById('setting-mintradesize').value = config.min_trade_size;
    document.getElementById('setting-scaninterval').value = config.scan_interval;
    document.getElementById('setting-alertthreshold').value = config.alert_threshold;
}

async function saveSettings() {
    const newConfig = {
        min_diff: parseFloat(document.getElementById('setting-mindiff').value),
        min_volume: parseFloat(document.getElementById('setting-minvolume').value),
        min_liquidity: parseFloat(document.getElementById('setting-minliquidity').value),
        min_trade_size: parseFloat(document.getElementById('setting-mintradesize').value),
        scan_interval: parseInt(document.getElementById('setting-scaninterval').value),
        alert_threshold: parseFloat(document.getElementById('setting-alertthreshold').value),
        max_tokens: currentConfig.max_tokens || 200
    };
    
    try {
        const response = await fetch('/api/config', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(newConfig)
        });
        
        const data = await response.json();
        
        if (data.success) {
            showNotification('Success', 'Settings saved successfully');
            bootstrap.Modal.getInstance(document.getElementById('settingsModal')).hide();
            currentConfig = newConfig;
        } else {
            showNotification('Error', data.message, 'error');
        }
    } catch (error) {
        showNotification('Error', 'Failed to save settings', 'error');
        console.error(error);
    }
}

// ============================================================================
// Action Functions
// ============================================================================

async function triggerManualScan() {
    try {
        const response = await fetch('/api/scan', { method: 'POST' });
        const data = await response.json();
        
        if (data.success) {
            showNotification('Scan triggered', 'Manual scan started');
        } else {
            showNotification('Error', data.message, 'error');
        }
    } catch (error) {
        showNotification('Error', 'Failed to trigger scan', 'error');
        console.error(error);
    }
}

function exportToCSV() {
    if (filteredOpportunities.length === 0) {
        showNotification('No data', 'No opportunities to export', 'warning');
        return;
    }
    
    const headers = ['Pair', 'Buy DEX', 'Sell DEX', 'Buy Price', 'Sell Price', 'Price Diff %', 'Net Profit %', 'Max Trade Size', 'Est. Profit'];
    const rows = filteredOpportunities.map(opp => [
        opp.pair,
        opp.buy_dex,
        opp.sell_dex,
        opp.buy_price,
        opp.sell_price,
        opp.price_diff_pct,
        opp.net_profit_pct,
        opp.max_trade_size,
        opp.estimated_profit_usd
    ]);
    
    let csv = headers.join(',') + '\n';
    csv += rows.map(row => row.join(',')).join('\n');
    
    const blob = new Blob([csv], { type: 'text/csv' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `arbitrage_opportunities_${new Date().toISOString()}.csv`;
    a.click();
}

// ============================================================================
// Utility Functions
// ============================================================================

function formatNumber(num) {
    if (num >= 1000000) return (num / 1000000).toFixed(2) + 'M';
    if (num >= 1000) return (num / 1000).toFixed(2) + 'K';
    return num.toFixed(2);
}

function formatTime(date) {
    const now = new Date();
    const diff = Math.floor((now - date) / 1000);
    
    if (diff < 60) return `${diff}s ago`;
    if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
    if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
    return date.toLocaleString();
}

function updateConnectionStatus(connected) {
    const status = document.getElementById('connection-status');
    if (connected) {
        status.className = 'badge bg-success me-3';
        status.innerHTML = '<i class="fas fa-circle"></i> Connected';
    } else {
        status.className = 'badge bg-danger me-3';
        status.innerHTML = '<i class="fas fa-circle"></i> Disconnected';
    }
}

function showScanningIndicator() {
    // Could add a loading spinner or progress indicator
}

function hideScanningIndicator() {
    // Remove loading indicator
}

function showNotification(title, message, type = 'success') {
    // Browser notification if permitted
    if ('Notification' in window && Notification.permission === 'granted') {
        new Notification(title, { body: message });
    }
    
    // Console log for debugging
    console.log(`[${type.toUpperCase()}] ${title}: ${message}`);
}

// Request notification permission on load
if ('Notification' in window && Notification.permission === 'default') {
    Notification.requestPermission();
}

// Auto-refresh every 30 seconds as backup
setInterval(() => {
    loadOpportunities();
    loadStats();
}, 30000);
