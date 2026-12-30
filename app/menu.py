"""菜單設定：改品項和價格只需要改這個檔案。"""

MENU = [
    {
        "category": "麵類",
        "id": "noodle",
        "items": [
            {"name": "鱔魚意麵", "price": 120},
            {"name": "鍋燒意麵", "price": 80},
            {"name": "紅燒牛肉麵", "price": 150},
            {"name": "清燉牛肉麵", "price": 150},
            {"name": "陽春麵", "price": 40},
        ],
    },
    {
        "category": "飯類",
        "id": "rice",
        "items": [
            {"name": "肉燥飯", "price": 40},
            {"name": "爌肉飯", "price": 60},
            {"name": "排骨飯", "price": 90},
            {"name": "牛肉炒飯", "price": 90},
        ],
    },
    {
        "category": "湯與火鍋",
        "id": "soup",
        "items": [
            {"name": "溫體牛肉湯", "price": 150},
            {"name": "虱目魚肚湯", "price": 100},
            {"name": "大腸臭臭鍋", "price": 150},
            {"name": "薑母鴨(單人)", "price": 220},
        ],
    },
    {
        "category": "小菜炸物",
        "id": "sides",
        "items": [
            {"name": "歸仁黑輪", "price": 25},
            {"name": "燙青菜", "price": 40},
            {"name": "台式香雞排", "price": 80},
            {"name": "鹹酥雞", "price": 60},
        ],
    },
]

PRICES = {item["name"]: item["price"] for cat in MENU for item in cat["items"]}
