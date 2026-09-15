import re
import os
import aiohttp
from typing import List, Dict, Any, Optional, Tuple

from categories import CATEGORIES

SEARCH_URL = "https://api.kufar.by/search-api/v1/search/rendered-paginated"

BAD_WORDS = ["обмен", "обменяю", "куплю", "выкуп", "вышлю", "разбор", "запчаст", "восстановлен"]

CITY_TO_REGION = {
    "Брест": 1, "Барановичи": 1, "Берёза": 1, "Береза": 1, "Кобрин": 1, "Пинск": 1,
    "Витебск": 2, "Орша": 2, "Новополоцк": 2, "Полоцк": 2,
    "Гомель": 3, "Мозырь": 3, "Жлобин": 3, "Речица": 3, "Светлогорск": 3,
    "Гродно": 4, "Лида": 4, "Слоним": 4, "Волковыск": 4,
    "Борисов": 5, "Жодино": 5, "Молодечно": 5, "Солигорск": 5, "Слуцк": 5,
    "Смолевичи": 5, "Фаниполь": 5, "Осиповичи": 5,
    "Могилёв": 6, "Могилев": 6, "Бобруйск": 6,
    "Минск": 7,
}


class KufarClient:
    def __init__(self, email: str = "", password: str = "", state_path: str = "kufar_state.json"):
        self.email = email
        self.password = password

    async def init(self):
        print(f"[Kufar] Клиент готов. Категорий: {len(CATEGORIES)}")

    async def close(self):
        pass

    async def search_category(self, cat_key: str, size: int = 40) -> List[Dict[str, Any]]:
        cat = CATEGORIES.get(cat_key)
        if not cat:
            return []

        params = {"query": cat["query"], "size": size, "lang": "ru"}
        headers = {
            "User-Agent": "Kufar/4.4.2 (Android)",
            "Accept": "application/json",
            "X-Segmentation": "routing=android_generalist;application=ad_view;platform=android",
            "X-MCHack": "true",
            "Origin": "https://www.kufar.by",
            "Referer": "https://www.kufar.by/",
        }

        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(SEARCH_URL, params=params, headers=headers) as resp:
                    if resp.status != 200:
                        print(f"[Kufar:{cat_key}] HTTP {resp.status}")
                        return []
                    data = await resp.json()
        except Exception as e:
            print(f"[Kufar:{cat_key}] Ошибка запроса: {e}")
            return []

        items = data.get("ads") or data.get("items") or []
        ads = []
        skipped = 0

        for item in items:
            if not isinstance(item, dict):
                continue

            ad_id = str(item.get("ad_id") or item.get("id") or "")
            price = item.get("price_byn") or item.get("price")
            title = item.get("subject") or item.get("title") or ""
            body = item.get("body") or item.get("description") or ""
            params_list = item.get("ad_parameters") or []

            if not ad_id or price is None:
                continue

            try:
                price = float(price) / 100
            except (TypeError, ValueError):
                continue

            if price <= 0:
                skipped += 1
                continue
            if price < cat["min_price"] or price > cat["max_price"]:
                skipped += 1
                continue

            title_lower = title.lower()
            if any(w in title_lower for w in BAD_WORDS):
                skipped += 1
                continue

            if cat.get("fake_re") and re.search(cat["fake_re"], title, re.IGNORECASE):
                skipped += 1
                continue

            m = re.search(cat["model_re"], title, re.IGNORECASE)
            if not m:
                skipped += 1
                continue
            parts = [g for g in m.groups() if g]
            model = " ".join(str(p).strip() for p in parts)
            if not model:
                continue

            score, battery, has_kit, condition = self._score_ad(
                title, body, params_list, cat.get("has_battery", False)
            )

            location = ""
            loc = item.get("location")
            if isinstance(loc, dict):
                location = loc.get("name", "")
            elif isinstance(loc, str):
                location = loc

            region = self._detect_region(location)
            image_url = self._extract_image(item)
            seller_id = self._extract_seller_id(item)
            views = self._extract_views(item)

            ads.append({
                "ad_id": ad_id,
                "title": title,
                "body": body[:500],
                "price": price,
                "category": cat_key,
                "model": model,
                "location": location,
                "url": f"https://www.kufar.by/item/{ad_id}",
                "image": image_url,
                "seller_id": seller_id,
                "views": views,
                "region": region,
                "score": score,
                "battery": battery,
                "has_kit": has_kit,
                "condition": condition,
            })

        print(f"[Kufar:{cat_key}] Всего: {len(items)}, прошло: {len(ads)}, отсеяно: {skipped}")
        return ads

    @staticmethod
    def _detect_region(location: str) -> Optional[int]:
        if not location:
            return None
        loc_lower = location.lower()
        for city, code in CITY_TO_REGION.items():
            if city.lower() in loc_lower:
                return code
        return None

    @staticmethod
    def _extract_image(item: Dict[str, Any]) -> Optional[str]:
        """Извлекает URL картинки и строит полный путь."""
        images = item.get("images")
        if isinstance(images, list) and images:
            first = images[0]
            path = None
            if isinstance(first, dict):
                # Kufar отдаёт {"media_storage": "rms", "path": "adim1/xxx.jpg"}
                media = first.get("media_storage") or ""
                raw_path = first.get("path") or first.get("url") or first.get("image")
                if raw_path:
                    return KufarClient._build_image_url(str(raw_path), media)
            elif isinstance(first, str):
                return KufarClient._build_image_url(first)

        img = item.get("image")
        if isinstance(img, str) and img:
            return KufarClient._build_image_url(img)
        if isinstance(img, dict):
            raw_path = img.get("path") or img.get("url")
            if raw_path:
                return KufarClient._build_image_url(str(raw_path))

        for key in ("image_url", "photo", "thumbnail", "picture"):
            v = item.get(key)
            if isinstance(v, str) and v:
                return KufarClient._build_image_url(v)

        return None

    @staticmethod
    def _build_image_url(path: str, media_storage: str = "") -> str:
        """
        Строит полный URL картинки из относительного пути Kufar.
        Пример: "adim1/xxx.jpg" → "https://rms.kufar.by/v1/gallery/adim1/xxx.jpg"
        """
        if not path:
            return ""
        path = str(path).strip()
        if path.startswith("http://") or path.startswith("https://"):
            return path
        # Kufar отдаёт пути без ведущего слэша: "adim1/xxx.jpg"
        path = path.lstrip("/")
        return f"https://rms.kufar.by/v1/gallery/{path}"

    @staticmethod
    def _extract_seller_id(item: Dict[str, Any]) -> Optional[str]:
        for key in ("account_id", "seller_id", "user_id", "accountId"):
            v = item.get(key)
            if v:
                return str(v)
        seller = item.get("seller") or item.get("account")
        if isinstance(seller, dict):
            for key in ("id", "account_id", "user_id"):
                v = seller.get(key)
                if v:
                    return str(v)
        return None

    @staticmethod
    def _extract_views(item: Dict[str, Any]) -> Optional[int]:
        for key in ("views", "view_count", "viewCount", "ad_views"):
            v = item.get(key)
            if isinstance(v, (int, float)):
                return int(v)
            if isinstance(v, str) and v.isdigit():
                return int(v)
        return None

    def _score_ad(self, title: str, body: str, params_list: List[Dict],
                  has_battery: bool = True) -> Tuple[float, Optional[int], int, str]:
        text = f"{title} {body}".lower()
        score = 0.0
        condition = ""
        battery = None

        for p in params_list:
            if not isinstance(p, dict):
                continue
            key = str(p.get("p") or "").lower()
            raw = p.get("vl")
            if isinstance(raw, list):
                val = " ".join(str(x) for x in raw).lower()
            else:
                val = str(raw or "").lower()

            if has_battery and any(k in key for k in ("battery", "аккумулятор", "ёмкость", "емкость")):
                num = re.search(r"\d+", val)
                if num:
                    b = int(num.group())
                    if 50 <= b <= 100:
                        battery = b

            if "condition" in key or "состояние" in key:
                if "нов" in val:
                    score += 2
                    condition = "новый"
                elif "отлич" in val:
                    score += 1.5
                    condition = "отличное"
                elif "хорош" in val:
                    score += 1
                    condition = "хорошее"

        if any(w in text for w in ["новый", "новое", "запечатан", "не вскрыт"]):
            score += 3
            condition = condition or "новый"
        elif any(w in text for w in ["как новый", "идеальное", "идеальный", "отличное", "отличный"]):
            score += 2
            condition = condition or "отличное"
        elif any(w in text for w in ["хорошее", "хороший"]):
            score += 1
            condition = condition or "хорошее"

        if has_battery:
            if battery is None:
                battery = self._extract_battery(text)
            if battery is not None:
                score += self._battery_score(battery)

        has_kit = self._kit_flag(text)
        score += self._kit_score(text)
        score += self._desc_score(body)

        return score, battery, has_kit, condition

    @staticmethod
    def _battery_score(pct: int) -> float:
        if pct >= 95: return 3
        if pct >= 90: return 2.5
        if pct >= 85: return 2
        if pct >= 80: return 0.5
        return -3

    @staticmethod
    def _extract_battery(text: str) -> Optional[int]:
        patterns = [
            r"(?:акб|аккумулятор|батаре[яи]|battery|ёмкость|емкость)[^\d]{0,15}(\d{2,3})\s*%?",
            r"(\d{2,3})\s*%\s*(?:акб|аккумулятор|батаре)",
        ]
        for pat in patterns:
            m = re.search(pat, text)
            if m:
                val = int(m.group(1))
                if 50 <= val <= 100:
                    return val
        return None

    @staticmethod
    def _kit_flag(text: str) -> int:
        kit_words = ["коробка", "коробк", "комплект", "зарядк", "зарядное", "чек",
                     "документ", "накладн", "чехол", "плёнка", "пленка"]
        return 1 if sum(1 for w in kit_words if w in text) >= 2 else 0

    @staticmethod
    def _kit_score(text: str) -> float:
        kit_words = ["коробка", "коробк", "полный комплект", "пк", "зарядк",
                     "чек", "документ", "гарант"]
        hits = sum(1 for w in kit_words if w in text)
        if hits >= 3: return 3
        if hits == 2: return 2
        if hits == 1: return 1
        return 0

    @staticmethod
    def _desc_score(body: str) -> float:
        if not body: return -1
        length = len(body)
        if length > 200: return 1.5
        if length > 80: return 1
        if length > 30: return 0.5
        return 0