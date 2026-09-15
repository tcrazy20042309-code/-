"""Категории товаров, которые отслеживает бот."""

CATEGORIES = {
    # ============ Apple ============
    "iphone": {
        "name": "📱 iPhone",
        "query": "iPhone",
        "model_re": r"iPhone\s*(\d{1,2})(?:\s*(Pro|Max|Mini|Plus))?",
        "fake_re": r"iPhone\s*(1[7-9]|[2-9]\d)\b",
        "has_battery": True,
        "min_price": 200, "max_price": 5000,
    },
    "macbook": {
        "name": "💻 MacBook",
        "query": "MacBook",
        "model_re": r"MacBook\s*(Air|Pro)?\s*(M\d(?:\s*(?:Pro|Max))?|\d{2}(?:\.\d)?)?",
        "fake_re": r"MacBook\s*M[6-9]",
        "has_battery": True,
        "min_price": 500, "max_price": 15000,
    },
    "ipad": {
        "name": "📱 iPad",
        "query": "iPad",
        "model_re": r"iPad\s*(Air|Pro|Mini)?\s*(\d{1,2})?",
        "fake_re": None,
        "has_battery": True,
        "min_price": 200, "max_price": 5000,
    },
    "apple_watch": {
        "name": "⌚ Apple Watch",
        "query": "Apple Watch",
        "model_re": r"(?:Apple\s*Watch\s*)?(Series\s*\d+|SE|Ultra(?:\s*\d)?)",
        "fake_re": r"Series\s*(1[0-9]|[2-9]\d)",
        "has_battery": True,
        "min_price": 100, "max_price": 3000,
    },

    # ============ Компьютеры и ноутбуки ============
    "laptop": {
        "name": "💻 Ноутбуки",
        "query": "ноутбук",
        "model_re": r"(ASUS|Acer|Lenovo|HP|Dell|MSI|Huawei|Xiaomi|Samsung|Sony|Toshiba|Fujitsu|Honor|Realme)\s+\S+",
        "fake_re": None,
        "has_battery": True,
        "min_price": 200, "max_price": 15000,
    },
    "pc": {
        "name": "🖥 Компьютеры",
        "query": "компьютер",
        "model_re": r"(Intel\s*Core\s*i\d|Ryzen\s*\d|RTX\s*\d{4}|GTX\s*\d{3,4})",
        "fake_re": None,
        "has_battery": False,
        "min_price": 200, "max_price": 15000,
    },

    # ============ Комплектующие ПК ============
    "gpu": {
        "name": "🎮 Видеокарты",
        "query": "видеокарта",
        "model_re": (
            r"\b((?:RTX|GTX)\s*\d{4}(?:\s*(?:Ti|Super|XT))?"
            r"|RX\s*\d{4}(?:\s*(?:XT|XTX))?"
            r"|Arc\s*A\d{3})"
        ),
        "fake_re": r"RTX\s*(?:[6-9]\d{3,4})|RX\s*(?:9\d{3})",
        "has_battery": False,
        "min_price": 100, "max_price": 10000,
    },
    "cpu": {
        "name": "⚙️ Процессоры",
        "query": "процессор",
        "model_re": (
            r"((?:Intel\s*)?Core\s*i[3579][\s\-]?\d{4,5}[A-Z]{0,2}"
            r"|Ryzen\s*[3579]\s*\d{4}[A-Z]{0,2}"
            r"|Threadripper\s*\d+"
            r"|i[3579][\s\-]?\d{4,5}[A-Z]{0,2})"
        ),
        "fake_re": None,
        "has_battery": False,
        "min_price": 50, "max_price": 5000,
    },
    "motherboard": {
        "name": "🔌 Материнские платы",
        "query": "материнская плата",
        "model_re": (
            r"\b([A-Z]\d{3}[A-Z]?"
            r"|B\d{3}[A-Z]?"
            r"|X\d{3}[A-Z]?"
            r"|H\d{3}[A-Z]?"
            r"|Z\d{3}[A-Z]?)\b"
        ),
        "fake_re": None,
        "has_battery": False,
        "min_price": 50, "max_price": 3000,
    },
    "ram": {
        "name": "🧠 Оперативная память",
        "query": "оперативная память DDR",
        "model_re": r"(DDR[345]|SO-?DIMM|DIMM)\s*\d{0,5}",
        "fake_re": None,
        "has_battery": False,
        "min_price": 20, "max_price": 2000,
    },
    "ssd": {
        "name": "💾 SSD",
        "query": "SSD",
        "model_re": (
            r"((?:Samsung|Kingston|WD|Western\s*Digital|Crucial|Intel|ADATA|Seagate"
            r"|Patriot|Transcend|Silicon\s*Power|Team|KingSpec|Lexar|Netac)"
            r"\s+\S+)"
        ),
        "fake_re": None,
        "has_battery": False,
        "min_price": 20, "max_price": 2000,
    },
    "psu": {
        "name": "🔋 Блоки питания",
        "query": "блок питания",
        "model_re": (
            r"((?:be\s*quiet|Corsair|Cooler\s*Master|Seasonic|Chieftec|Thermaltake"
            r"|Aerocool|Cougar|Aerocool|DeepCool|Zalman|FSP|Chiftec|Super\s*Flower)"
            r"[\s\S]{1,30}?\d{3,4}\s*(?:W|Вт))"
        ),
        "fake_re": None,
        "has_battery": False,
        "min_price": 30, "max_price": 1500,
    },
    "case": {
        "name": "🖥 Корпуса",
        "query": "корпус",
        "model_re": (
            r"((?:NZXT|Fractal|Corsair|Cooler\s*Master|DeepCool|Zalman|Aerocool"
            r"|Thermaltake|Lian\s*Li|be\s*quiet|Cougar|Chieftec)\s+\S+)"
        ),
        "fake_re": None,
        "has_battery": False,
        "min_price": 30, "max_price": 2000,
    },
    "cooler": {
        "name": "❄️ Кулеры / СЖО",
        "query": "кулер процессорный",
        "model_re": (
            r"((?:Noctua|be\s*quiet|DeepCool|Cooler\s*Master|Zalman|Thermalright"
            r"|Arctic|ID-Cooling|PCCooler|Scythe)\s+\S+)"
        ),
        "fake_re": None,
        "has_battery": False,
        "min_price": 20, "max_price": 1500,
    },

    # ============ Периферия и аксессуары ============
    "monitor": {
        "name": "🖥 Мониторы",
        "query": "монитор",
        "model_re": (
            r"((?:LG|Samsung|Dell|Asus|Acer|HP|AOC|MSI|BenQ|Philips|Xiaomi"
            r"|Huawei|Gigabyte|ViewSonic|iiyama)\s+\S+)"
        ),
        "fake_re": None,
        "has_battery": False,
        "min_price": 100, "max_price": 5000,
    },
    "keyboard": {
        "name": "⌨️ Клавиатуры",
        "query": "клавиатура",
        "model_re": (
            r"((?:Logitech|Razer|HyperX|Corsair|SteelSeries|Keychron|Apple"
            r"|A4Tech|Rapoo|Defender|Oklick|Genius|Ducky|Akko|Varmilo)\s+\S+)"
        ),
        "fake_re": None,
        "has_battery": True,
        "min_price": 20, "max_price": 1500,
    },
    "mouse": {
        "name": "🖱 Мыши",
        "query": "мышь беспроводная",
        "model_re": (
            r"((?:Logitech|Razer|HyperX|Corsair|SteelSeries|A4Tech|Rapoo"
            r"|Defender|Oklick|Genius|Xiaomi|Apple)\s+\S+)"
        ),
        "fake_re": None,
        "has_battery": True,
        "min_price": 15, "max_price": 800,
    },
    "headphones": {
        "name": "🎧 Наушники",
        "query": "наушники",
        "model_re": (
            r"((?:AirPods|Sony|Bose|Sennheiser|JBL|Beats|HyperX|Razer|Logitech"
            r"|Marshall|Huawei|Xiaomi|Samsung|Anker|Soundcore|Edifier)\s+\S+)"
        ),
        "fake_re": None,
        "has_battery": True,
        "min_price": 30, "max_price": 2000,
    },

    # ============ Игровые консоли ============
    "console": {
        "name": "🎮 PlayStation / Xbox",
        "query": "PlayStation",
        "model_re": r"(PlayStation\s*[345]|PS\s*[345]|Xbox\s*(?:Series\s*[XS]|One))",
        "fake_re": r"PlayStation\s*[6-9]",
        "has_battery": False,
        "min_price": 100, "max_price": 5000,
    },
    "nintendo": {
        "name": "🎮 Nintendo",
        "query": "Nintendo",
        "model_re": r"(Switch(?:\s*(?:Lite|OLED))?|Nintendo\s*\S+)",
        "fake_re": None,
        "has_battery": True,
        "min_price": 100, "max_price": 2000,
    },
}


def all_category_keys():
    return list(CATEGORIES.keys())


def category_name(key: str) -> str:
    return CATEGORIES.get(key, {}).get("name", key)