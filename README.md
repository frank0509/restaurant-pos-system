# 🍔 饗宴點餐系統與 KDS 廚房看板 (Restaurant POS & KDS)

這是一個具備現代化 UI、即時通訊與 Docker 容器化部署的餐廳點餐解決方案。專為解決傳統餐廳漏單、點餐效率低落以及硬體綁定等痛點而設計，具備從前端點餐、後端 API 處理到廚房端 WebSocket 即時推播的完整生態鏈。

![Python](https://img.shields.io/badge/Python-3.10-3776AB?logo=python&logoColor=white) ![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white) ![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)

[功能](#-核心亮點功能-core-features) ・ [快速啟動](#-快速啟動-quick-start) ・ [API](#-api-介面文件-api-endpoints) ・ [完整實作畫面](docs/demo.pdf)

## 📸 實作畫面

| 顧客點餐 | 點餐明細 |
|:---:|:---:|
| ![顧客點餐](docs/images/order.png) | ![點餐明細](docs/images/cart.png) |
| **廚房看板** | **營業報表** |
| ![廚房看板](docs/images/kitchen.png) | ![營業報表](docs/images/report.png) |

---

## 🔄 系統架構與業務流程 (System Architecture & Flow)

### 1. 系統架構圖
透過 Docker 容器化隔離環境，並利用 Volume 達成資料持久化。

```mermaid
graph LR
    subgraph DockerContainer ["🐳 Docker 容器 (Python 3.10)"]
        API["⚙️ FastAPI 伺服器"]
        WS["📡 WebSocket 管理器"]
        GC["🧹 背景清理任務"]
    end

    DB[("🗄️ SQLite orders.db")]
    Disk["📁 QR 圖檔 data/qr/"]

    Customer["📱 顧客手機"] -- "1. 掃碼點餐" --> API
    API -- "2. 寫入訂單" --> DB
    API -- "3. 觸發推播" --> WS
    WS -. "4. 即時連線" .-> KDS["👨‍🍳 廚房看板"]
    KDS -- "5. 更改狀態" --> API
    
    GC -. "刪除過期資料" .-> DB
    GC -. "刪除實體圖檔" .-> Disk
```

### 2. 核心點餐時序圖 (Sequence Diagram)
展示從顧客掃碼到廚房接單的完整生命週期與 WebSocket 互動。

```mermaid
sequenceDiagram
    participant C as 📱 顧客端 (Browser)
    participant S as ⚙️ FastAPI (Server)
    participant DB as 🗄️ SQLite (Database)
    participant K as 👨‍🍳 廚房端 (KDS)

    C->>S: 1. 掃描 QR Code (攜帶 Token 驗證)
    S-->>C: 2. 驗證成功，載入前端點餐 UI
    C->>S: 3. 送出購物車訂單 (/api/submit_order)
    S->>DB: 4. 建立訂單紀錄
    DB-->>S: 儲存成功
    S->>K: 5. WebSocket 廣播新訂單 (JSON)
    K-->>K: 6. 前端 DOM 渲染 (新單置頂與音效)
    K->>S: 7. 廚師點擊「接單/出餐」
    S->>DB: 8. 更新訂單狀態 (Pending -> Cooking -> Done)
    S->>K: 9. WebSocket 廣播狀態同步
```

---

## ✨ 核心亮點功能 (Core Features)

* **📱 掃碼點餐 (Mobile-First UI)：** 顧客掃描桌號 QR Code 即可進入網頁點餐，支援購物車增減、歷史餐點累計與即時總額計算，無須下載 App。
* **👨‍🍳 廚房即時看板 (KDS - Kitchen Display System)：** 透過 WebSocket 達成零延遲的訂單推播。具備「待接單 / 製作中 / 出餐完成」的 Kanban 狀態流轉，新訂單自動置頂，並內建斷線自動重連機制。
* **🛡️ 動態 Token 安全防護：** 每個 QR Code 皆綁定 2 小時有效期的隨機 Token，過期後即無法下單；金額由後端依菜單計算，廚房端需密碼登入。
* **📊 營業報表系統：** 支援依「日期」動態篩選歷史訂單明細，並自動加總計算當日總營收，協助餐廳進行財務對帳。
* **🧹 背景垃圾回收 (GC Task)：** 內建 Asyncio 背景非同步任務，每 10 分鐘自動巡視並清理過期 QR Code 實體圖檔與廢棄 Token，確保伺服器硬碟空間不被佔滿。

---

## 🛠️ 技術棧 (Tech Stack)

* **Backend:** Python 3.10, FastAPI, WebSockets
* **Database:** SQLite + SQLAlchemy (ORM)
* **Frontend:** HTML5, Bootstrap 5, Vanilla JavaScript
* **DevOps / Infra:** Docker, Docker Compose, Python Logging (RotatingFileHandler)

---

## 🗄️ 資料庫設計 (Database Schema)

系統採用關聯式資料庫，主要包含以下兩張核心資料表：

1. **`active_tokens` (動態憑證表)**
   * 負責管理各桌的開桌狀態與安全驗證。
   * 欄位：`id`, `table_id` (桌號), `token` (安全金鑰), `expiry_time` (過期時間)。
2. **`order_records` (訂單紀錄表)**
   * 負責記錄所有點餐明細與廚房製作狀態。
   * 欄位：`id`, `session_seq` (當日流水號), `table_id` (桌號), `items_json` (餐點明細陣列), `total_price` (總價), `status` (狀態：pending/cooking/done), `created_at` (建立時間)。

---

## 📡 API 介面文件 (API Endpoints)

### 顧客端 (Customer API)
* `GET /order/{table_id}`：驗證 Token 並載入顧客專屬點餐頁面。
* `GET /api/my_orders`：獲取該桌當日「已送出」的餐點明細與累計總額。
* `POST /api/submit_order`：提交新訂單 (需攜帶 Table ID 與有效 Token 進行雙重驗證)。

### 廚房端 (Kitchen API & WebSocket)
* `GET /kitchen`：載入廚房看板 UI。
* `WS /ws/kitchen`：WebSocket 通道，負責伺服器與廚房看板間的雙向即時通訊。
* `GET /api/active_orders`：獲取目前未完成 (pending/cooking) 的訂單列表。
* `GET /api/history_orders?target_date={date}`：依日期獲取歷史訂單與營業報表。
* `POST /api/update_status/{order_id}`：更新訂單狀態 (接單/出餐)，並觸發 WebSocket 廣播。

---

## 🚀 快速啟動 (Quick Start)

需先安裝 Docker Desktop。

```bash
git clone https://github.com/frank0509/restaurant-pos-system.git
cd restaurant-pos-system
cp .env.example .env      # 填入 KITCHEN_PASSWORD 和 BASE_URL
docker compose up -d --build
docker exec -it order_system_app python -m scripts.generate_qr
```

* 廚房看板：`http://localhost:8000/kitchen` (帳號任意，密碼為 `KITCHEN_PASSWORD`)
* QR Code 圖片：`data/qr/`
* 即時日誌：`docker logs -f order_system_app`
* 修改菜單：編輯 `app/menu.py` 後重新執行 `docker compose up -d --build`

> ⚠️ 本系統使用 HTTP，適合店內區網。要開放到網際網路前，請先加上 HTTPS。

---

## 📁 專案架構 (Project Structure)

```text
├── app/
│   ├── main.py          # API 與 WebSocket 路由
│   ├── menu.py          # 菜單與價格
│   ├── models.py        # ORM 資料模型
│   ├── database.py      # 資料庫連線
│   ├── templates/       # HTML
│   └── static/          # CSS / JavaScript
├── scripts/generate_qr.py
├── docs/                # 實作畫面
├── data/                # 執行時產生 (不上傳)
├── Dockerfile
└── docker-compose.yml
```
