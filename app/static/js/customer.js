const menuData = JSON.parse(document.getElementById('menu-data').textContent);
const { tableId, token } = document.body.dataset;
const query = new URLSearchParams({ table_id: tableId, token });

const navList = document.getElementById('nav-list');
const container = document.getElementById('menu-container');

menuData.forEach((cat, index) => {
    navList.innerHTML += `<li class="nav-item"><a class="nav-link ${index===0?'active':''}" href="#${cat.id}">${cat.category}</a></li>`;
    let itemsHtml = cat.items.map(item => `
        <div class="food-card bg-white">
            <div>
                <div class="food-name">${item.name}</div>
                <div class="food-price">$${item.price}</div>
            </div>
            <button class="btn btn-add" onclick="updateCart('${item.name}', ${item.price}, 1)">選購</button>
        </div>
    `).join('');
    container.innerHTML += `<div id="${cat.id}" class="category-section"><h4 class="cat-title">${cat.category}</h4>${itemsHtml}</div>`;
});

let cart = {}; 
let submittedTotal = 0; // 已送出的總額

// 💡 載入頁面時，去後端抓取這桌今天已經點過的東西
async function fetchMyOrders() {
    try {
        const res = await fetch(`/api/my_orders?${query}`);
        if(res.ok) {
            const data = await res.json();
            submittedTotal = data.total;

            if(data.items.length > 0) {
                document.getElementById('submitted-box').classList.remove('d-none');
                // 計算每種餐點點了幾次
                let counts = {};
                data.items.forEach(i => counts[i] = (counts[i] || 0) + 1);

                let html = '';
                for(let name in counts) {
                    html += `<div class="d-flex justify-content-between border-bottom border-light pb-1 mb-1">
                        <span>${name}</span> <span class="fw-bold text-success">x${counts[name]}</span>
                    </div>`;
                }
                document.getElementById('submitted-list').innerHTML = html;
                document.getElementById('submitted-total').innerText = submittedTotal;
                document.getElementById('footer-submitted').innerText = submittedTotal;
            }
            updateAllTotals();
        }
    } catch(e) { console.error("獲取歷史訂單失敗", e); }
}

function updateCart(name, price, change) {
    if (!cart[name]) cart[name] = { price: price, qty: 0 };
    cart[name].qty += change;
    if (cart[name].qty <= 0) delete cart[name];
    renderCartUI();
}

function renderCartUI() {
    let currentQty = 0;
    let currentPrice = 0;
    const container = document.getElementById('cart-items-container');
    container.innerHTML = ''; 

    const itemNames = Object.keys(cart);
    if (itemNames.length === 0) {
        container.innerHTML = '<div class="text-center text-muted mt-4">還沒有選擇新餐點喔！</div>';
        document.getElementById('submit-btn').disabled = true;
    } else {
        document.getElementById('submit-btn').disabled = false;
        itemNames.forEach(name => {
            const item = cart[name];
            currentQty += item.qty;
            currentPrice += (item.price * item.qty);
            container.innerHTML += `
                <div class="d-flex justify-content-between align-items-center mb-3 pb-3 border-bottom">
                    <div>
                        <div class="fw-bold fs-5">${name}</div>
                        <div class="text-danger fw-bold">$${item.price}</div>
                    </div>
                    <div class="d-flex align-items-center">
                        <button class="qty-btn text-danger" onclick="updateCart('${name}', ${item.price}, -1)">−</button>
                        <span class="mx-3 fw-bold fs-5">${item.qty}</span>
                        <button class="qty-btn text-success" onclick="updateCart('${name}', ${item.price}, 1)">+</button>
                    </div>
                </div>
            `;
        });
    }

    document.getElementById('cart-badge').innerText = currentQty;
    document.getElementById('cart-total-modal').innerText = currentPrice;
    updateAllTotals(currentPrice);
}

function updateAllTotals(currentPrice = 0) {
    // 最下方的浮動 Bar 顯示的總金額 = 過去已送出 + 現在購物車
    document.getElementById('total-accumulated').innerText = submittedTotal + currentPrice;
}

async function submitOrder() {
    let finalItems = [];
    for (const [name, data] of Object.entries(cart)) {
        for (let i = 0; i < data.qty; i++) finalItems.push(name);
    }

    if (finalItems.length === 0) return;

    const btn = document.getElementById('submit-btn');
    btn.disabled = true;
    btn.innerText = "⏳ 訂單傳送中...";

    try {
        const res = await fetch('/api/submit_order', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ table_id: tableId, token, items: finalItems })
        });
        if(res.ok) {
            alert("✅ 點餐成功！廚房已開始製作。");
            cart = {}; // 清空當下購物車
            renderCartUI(); // 重繪畫面
            fetchMyOrders(); // 重新抓取累計資料
            // 關閉 Offcanvas
            var myOffcanvas = bootstrap.Offcanvas.getInstance(document.getElementById('cartOffcanvas'));
            myOffcanvas.hide();
            btn.innerText = "✅ 確認無誤，送出訂單";
        } else {
            const result = await res.json();
            alert("❌ 錯誤: " + result.detail);
            btn.disabled = false;
        }
    } catch (error) {
        alert("❌ 網路異常，請確認連線！");
        btn.disabled = false;
    }
}

// 網頁一打開，立刻抓取已送出的紀錄
fetchMyOrders();
renderCartUI();
