import asyncio
import os
import json
import datetime
import logging
from logging.handlers import RotatingFileHandler
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request, Depends, Query, HTTPException
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
import secrets
from pathlib import Path
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from . import models
from .database import DATA_DIR, engine, get_db, SessionLocal
from .menu import MENU, PRICES

# ==========================================
# 📊 專業日誌系統 (Logging) 設定
# ==========================================
logger = logging.getLogger("OrderSystem")
logger.setLevel(logging.INFO)
formatter = logging.Formatter(fmt="[%(asctime)s] %(levelname)s [%(name)s.%(funcName)s:%(lineno)d] %(message)s", datefmt="%Y-%m-%d %H:%M:%S")

console_handler = logging.StreamHandler()
console_handler.setFormatter(formatter)
file_handler = RotatingFileHandler(DATA_DIR / "system.log", maxBytes=1024*1024, backupCount=5, encoding="utf-8")
file_handler.setFormatter(formatter)

logger.addHandler(console_handler)
logger.addHandler(file_handler)

models.Base.metadata.create_all(bind=engine)
app = FastAPI()
BASE_DIR = Path(__file__).parent
templates = Jinja2Templates(directory=BASE_DIR / "templates")
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

# ==========================================
# 🔐 廚房端登入保護
# ==========================================
KITCHEN_PASSWORD = os.environ.get("KITCHEN_PASSWORD")
if not KITCHEN_PASSWORD:
    raise RuntimeError("請先設定環境變數 KITCHEN_PASSWORD")
SESSION_KEY = secrets.token_urlsafe(32)  # 每次重啟都會換新
basic_auth = HTTPBasic()

def is_staff(cookie: str | None) -> bool:
    return bool(cookie) and secrets.compare_digest(cookie.encode(), SESSION_KEY.encode())

def require_staff(request: Request):
    if not is_staff(request.cookies.get("kitchen_session")):
        raise HTTPException(status_code=401, detail="請重新整理廚房頁面並登入")

# ==========================================
# 🧹 背景自動清理任務
# ==========================================
async def auto_clean_expired_qr():
    while True:
        await asyncio.sleep(600)  
        try:
            db = SessionLocal()
            now = datetime.datetime.now()
            expired_records = db.query(models.ActiveToken).filter(models.ActiveToken.expiry_time < now).all()
            for record in expired_records:
                file_path = DATA_DIR / "qr" / f"qr_{record.table_id}.png"
                if os.path.exists(file_path): os.remove(file_path)
                db.delete(record)
            db.commit()
            db.close()
        except Exception as e:
            logger.error(f"⚠️ [背景清理] 發生異常: {e}")

@app.on_event("startup")
async def startup_event():
    asyncio.create_task(auto_clean_expired_qr())
    logger.info("🚀 系統啟動成功：背景清理任務已上線！")

# ==========================================
# 📡 WebSocket 管理器
# ==========================================
class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
    async def broadcast(self, message: dict):
        for connection in list(self.active_connections):
            try:
                await connection.send_json(message)
            except Exception:
                self.disconnect(connection)

manager = ConnectionManager()

# ==========================================
# 🌐 網頁路由
# ==========================================
@app.get("/order/{table_id}")
async def customer_page(request: Request, table_id: str, token: str = Query(None), db: Session = Depends(get_db)):
    if not token: raise HTTPException(status_code=403, detail="缺少安全憑證")
    record = db.query(models.ActiveToken).filter(models.ActiveToken.table_id == table_id, models.ActiveToken.token == token).first()
    if not record or datetime.datetime.now() > record.expiry_time:
        raise HTTPException(status_code=403, detail="QR Code 已過期，請重新掃描。")
    return templates.TemplateResponse(request=request, name="customer.html", context={"table_id": table_id, "token": token, "menu": MENU})

@app.get("/kitchen")
async def kitchen_page(request: Request, credentials: HTTPBasicCredentials = Depends(basic_auth)):
    if not secrets.compare_digest(credentials.password.encode(), KITCHEN_PASSWORD.encode()):
        raise HTTPException(status_code=401, detail="密碼錯誤", headers={"WWW-Authenticate": "Basic"})
    response = templates.TemplateResponse(request=request, name="kitchen.html")
    response.set_cookie("kitchen_session", SESSION_KEY, httponly=True, samesite="strict")
    return response


# ==========================================
# ⚙️ API 接口
# ==========================================

# 💡 新增：客人查詢自己「已送出」的餐點
@app.get("/api/my_orders")
def get_my_orders(table_id: str, token: str, db: Session = Depends(get_db)):
    # 驗證 Token 是否合法
    valid = db.query(models.ActiveToken).filter(models.ActiveToken.table_id == table_id, models.ActiveToken.token == token).first()
    if not valid or datetime.datetime.now() > valid.expiry_time:
        raise HTTPException(status_code=403, detail="無效操作")
    
    # 抓取該桌今天的訂單
    today_start = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    orders = db.query(models.OrderRecord).filter(
        models.OrderRecord.table_id == table_id,
        models.OrderRecord.created_at >= today_start,
        # 只顯示本次開桌後的訂單，避免看到上一組客人的紀錄
        models.OrderRecord.created_at >= valid.expiry_time - models.TOKEN_LIFETIME
    ).all()
    
    items = []
    total = 0
    for o in orders:
        items.extend(json.loads(o.items_json))
        total += o.total_price
    return {"items": items, "total": total}

@app.get("/api/active_orders", dependencies=[Depends(require_staff)])
def get_active_orders(db: Session = Depends(get_db)):
    orders = db.query(models.OrderRecord).filter(models.OrderRecord.status.in_(["pending", "cooking"])).order_by(models.OrderRecord.id.asc()).all()
    return [{"id": o.id, "seq": o.session_seq, "table": o.table_id, "items": json.loads(o.items_json), "total": o.total_price, "status": o.status} for o in orders]

# 💡 修改：歷史紀錄加入「日期篩選」
@app.get("/api/history_orders", dependencies=[Depends(require_staff)])
def get_history_orders(target_date: str = Query(None), db: Session = Depends(get_db)):
    # 若沒有提供日期，預設抓取「今天」
    if not target_date:
        target_date = datetime.date.today().strftime("%Y-%m-%d")
        
    try:
        dt = datetime.datetime.strptime(target_date, "%Y-%m-%d")
    except ValueError:
        dt = datetime.datetime.now()
        
    start_of_day = dt.replace(hour=0, minute=0, second=0, microsecond=0)
    end_of_day = start_of_day + datetime.timedelta(days=1)
    
    # 抓出當天的所有訂單
    orders = db.query(models.OrderRecord).filter(
        models.OrderRecord.created_at >= start_of_day,
        models.OrderRecord.created_at < end_of_day
    ).order_by(models.OrderRecord.id.desc()).all()
    
    return [{
        "id": o.id, "seq": o.session_seq, "table": o.table_id, 
        "items": json.loads(o.items_json), "total": o.total_price, "status": o.status,
        "time": o.created_at.strftime("%H:%M:%S")
    } for o in orders]

@app.post("/api/update_status/{order_id}", dependencies=[Depends(require_staff)])
async def update_status(order_id: int, status: str = Query(..., pattern="^(pending|cooking|done)$"), db: Session = Depends(get_db)):
    order = db.query(models.OrderRecord).filter(models.OrderRecord.id == order_id).first()
    if order:
        order.status = status
        db.commit()
        await manager.broadcast({"type": "update", "id": order_id, "status": status})
    return {"status": "success"}

@app.post("/api/submit_order")
async def submit_order(data: dict, db: Session = Depends(get_db)):
    valid = db.query(models.ActiveToken).filter(models.ActiveToken.table_id == data.get('table_id'), models.ActiveToken.token == data.get('token')).first()
    if not valid or datetime.datetime.now() > valid.expiry_time:
        raise HTTPException(status_code=403, detail="訂單送出失敗：QR Code 已過期")

    # 價格一律由後端計算，不信任手機傳來的金額
    items = data.get("items")
    if not isinstance(items, list) or not 0 < len(items) <= 100 or not all(isinstance(i, str) and i in PRICES for i in items):
        raise HTTPException(status_code=400, detail="餐點內容有誤，請重新整理頁面")
    total = sum(PRICES[i] for i in items)

    today_start = datetime.datetime.combine(datetime.date.today(), datetime.time())
    last = db.query(models.OrderRecord).filter(models.OrderRecord.created_at >= today_start).order_by(models.OrderRecord.id.desc()).first()

    new_order = models.OrderRecord(
        session_seq=(last.session_seq + 1) if last else 1,
        table_id=data['table_id'],
        items_json=json.dumps(items, ensure_ascii=False),
        total_price=total
    )
    db.add(new_order)
    db.commit()
    db.refresh(new_order) 
    
    logger.info(f"💰 [新訂單] 流水號: #{new_order.session_seq} | 桌號: {data['table_id']} | 總計: ${total}")
    
    await manager.broadcast({
        "type": "new",
        "data": {"id": new_order.id, "seq": new_order.session_seq, "table": data['table_id'], "items": items, "total": total, "status": "pending"}
    })
    return {"status": "success"}

@app.websocket("/ws/kitchen")
async def kitchen_socket(websocket: WebSocket):
    if not is_staff(websocket.cookies.get("kitchen_session")):
        await websocket.close(code=1008)
        return
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)
