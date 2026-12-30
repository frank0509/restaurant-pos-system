// 避免訂單文字被當成 HTML 執行 (XSS)
const escapeHtml = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);

// 取得今天的日期，格式為 YYYY-MM-DD
function getTodayStr() {
    const tzoffset = (new Date()).getTimezoneOffset() * 60000;
    return (new Date(Date.now() - tzoffset)).toISOString().split('T')[0];
}

async function fetchActiveOrders() {
    const res = await fetch('/api/active_orders');
    const orders = await res.json();
    document.getElementById('pending-list').innerHTML = '';
    document.getElementById('cooking-list').innerHTML = '';
    // 因為是撈全部，我們照順序畫出來
    orders.forEach(order => renderCard(order, true));
}

// 💡 修改：isInit 決定是加在最下面，還是擠到最上面
function renderCard(order, isInit = false) {
    const existingCard = document.getElementById(`order-card-${order.id}`);
    if (existingCard) existingCard.remove(); 

    if (order.status === 'done') return; 

    const isPending = order.status === 'pending';
    const container = document.getElementById(isPending ? 'pending-list' : 'cooking-list');

    const card = document.createElement('div');
    card.id = `order-card-${order.id}`;
    card.className = `order-card ${isPending ? 'pending-card' : 'cooking-card'}`;

    card.innerHTML = `
        <div class="d-flex justify-content-between">
            <span class="seq-num">#${order.seq}</span>
            <span class="text-muted">ID: ${order.id}</span>
        </div>
        <div class="table-num">桌號：${escapeHtml(order.table)}</div>
        <div class="items">${order.items.map(escapeHtml).join('<br>')}</div>
        <hr style="border-color: #555;">
        <button class="btn ${isPending ? 'btn-danger' : 'btn-success'} btn-action" 
                onclick="updateStatus(${order.id}, '${isPending ? 'cooking' : 'done'}')">
            ${isPending ? '✅ 接單並開始製作' : '🍽️ 出餐完成'}
        </button>
    `;

    // 💡 關鍵修復：新訂單來的時候，強制插在最上方 (prepend)
    if (isInit) {
        container.appendChild(card);
    } else {
        container.prepend(card);
    }
}

async function updateStatus(orderId, newStatus) {
    await fetch(`/api/update_status/${orderId}?status=${newStatus}`, { method: 'POST' });
}

// 💡 關鍵修復：具備斷線自動重連的 WebSocket
let ws;
function connectWebSocket() {
    const statusEl = document.getElementById('ws-status');
    ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws/kitchen`);

    ws.onopen = function() {
        statusEl.innerText = "🟢 即時連線正常";
        statusEl.className = "bg-online";
        fetchActiveOrders(); // 連線成功時刷新一下畫面確保沒漏單
    };

    ws.onmessage = function(event) {
        const msg = JSON.parse(event.data);
        if (msg.type === "new") {
            renderCard(msg.data, false); // false = prepend 置頂
            new Audio('https://actions.google.com/sounds/v1/alarms/beep_short.ogg').play().catch(()=>{});
        } else if (msg.type === "update") {
            fetchActiveOrders(); 
        }
    };

    ws.onclose = function() {
        statusEl.innerText = "🔴 連線中斷，重新連線中...";
        statusEl.className = "bg-offline";
        // 3秒後自動嘗試重新連線
        setTimeout(connectWebSocket, 3000);
    };
}

// --- 營業報表邏輯 ---
function openHistoryModal() {
    // 打開時，預設填入今天的日期
    document.getElementById('history-date').value = getTodayStr();
    loadHistory();
    new bootstrap.Modal(document.getElementById('historyModal')).show();
}

async function loadHistory() {
    const targetDate = document.getElementById('history-date').value;
    const res = await fetch(`/api/history_orders?target_date=${targetDate}`);
    const orders = await res.json();

    let dailyTotal = 0;
    const tbody = document.getElementById('history-table-body');
    tbody.innerHTML = orders.map(o => {
        dailyTotal += o.total; // 加總當日營收
        return `
        <tr>
            <td>#${o.seq}</td>
            <td class="fw-bold text-danger fs-5">${escapeHtml(o.table)}</td>
            <td>${o.time}</td>
            <td>${o.items.map(escapeHtml).join(', ')}</td>
            <td class="fw-bold">$${o.total}</td>
            <td>${o.status === 'done' ? '<span class="badge bg-success">✅已完成</span>' : '<span class="badge bg-warning text-dark">🔥未完成</span>'}</td>
        </tr>
    `}).join('');

    // 更新畫面上方的總額
    document.getElementById('daily-revenue').innerText = dailyTotal;
}

// 啟動 WebSocket
connectWebSocket();
