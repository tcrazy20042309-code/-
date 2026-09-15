import aiosqlite
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any

DB_PATH = "kufar_bot.db"


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS ads (
                ad_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                price REAL NOT NULL,
                model TEXT NOT NULL,
                location TEXT,
                url TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        for col, typ in [
            ("body", "TEXT"),
            ("category", "TEXT"),
            ("image", "TEXT"),
            ("seller_id", "TEXT"),
            ("views", "INTEGER"),
            ("region", "INTEGER"),
            ("score", "REAL"),
            ("battery", "INTEGER"),
            ("has_kit", "INTEGER"),
            ("condition", "TEXT"),
            ("first_seen", "TIMESTAMP"),
            ("last_seen", "TIMESTAMP"),
            ("is_active", "INTEGER DEFAULT 1"),
            ("last_price", "REAL"),
        ]:
            try:
                await db.execute(f"ALTER TABLE ads ADD COLUMN {col} {typ}")
            except Exception:
                pass

        await db.execute("""
            CREATE TABLE IF NOT EXISTS price_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ad_id TEXT NOT NULL,
                price REAL NOT NULL,
                recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("""
            CREATE INDEX IF NOT EXISTS idx_price_history_ad
            ON price_history(ad_id)
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS user_settings (
                user_id INTEGER PRIMARY KEY,
                notifications INTEGER DEFAULT 1,
                min_price REAL DEFAULT 300,
                max_price REAL DEFAULT 5000,
                deal_threshold INTEGER DEFAULT 20,
                min_score REAL DEFAULT 3,
                min_battery INTEGER DEFAULT 80,
                categories TEXT DEFAULT 'iphone'
            )
        """)
        for col, typ, default in [
            ("regions", "TEXT", "''"),
            ("cities", "TEXT", "''"),
        ]:
            try:
                await db.execute(
                    f"ALTER TABLE user_settings ADD COLUMN {col} {typ} DEFAULT {default}"
                )
            except Exception:
                pass
        await db.commit()


# ================= ОБЪЯВЛЕНИЯ =================

async def ad_exists(ad_id: str) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT 1 FROM ads WHERE ad_id = ?", (ad_id,)) as cur:
            return await cur.fetchone() is not None


async def save_ad(ad: Dict[str, Any]):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT OR IGNORE INTO ads
              (ad_id, title, body, price, model, location, url,
               category, image, seller_id, views, region,
               score, battery, has_kit, condition,
               first_seen, last_seen, is_active, last_price)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                    CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 1, ?)
        """, (
            ad["ad_id"], ad["title"], ad.get("body", ""), ad["price"], ad["model"],
            ad.get("location", ""), ad["url"], ad.get("category", ""),
            ad.get("image"), ad.get("seller_id"), ad.get("views"), ad.get("region"),
            ad.get("score"), ad.get("battery"), ad.get("has_kit"), ad.get("condition"),
            ad["price"],
        ))
        await db.execute(
            "INSERT INTO price_history (ad_id, price) VALUES (?, ?)",
            (ad["ad_id"], ad["price"]),
        )
        await db.commit()


async def touch_ad(ad_id: str, current_price: float,
                   views: Optional[int] = None) -> Optional[float]:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT price FROM ads WHERE ad_id = ?", (ad_id,)) as cur:
            row = await cur.fetchone()
        old_price = float(row[0]) if row else None

        if views is not None:
            await db.execute("""
                UPDATE ads SET last_seen = CURRENT_TIMESTAMP, is_active = 1, views = ?
                WHERE ad_id = ?
            """, (views, ad_id))
        else:
            await db.execute("""
                UPDATE ads SET last_seen = CURRENT_TIMESTAMP, is_active = 1
                WHERE ad_id = ?
            """, (ad_id,))

        if old_price is not None and abs(old_price - current_price) > 0.01:
            await db.execute(
                "INSERT INTO price_history (ad_id, price) VALUES (?, ?)",
                (ad_id, current_price),
            )
            await db.execute(
                "UPDATE ads SET price = ?, last_price = ? WHERE ad_id = ?",
                (current_price, old_price, ad_id),
            )
            await db.commit()
            return old_price

        await db.commit()
        return None


async def mark_inactive_ads(found_ids: List[str], categories: List[str]):
    if not categories:
        return
    cat_ph = ",".join("?" * len(categories))
    async with aiosqlite.connect(DB_PATH) as db:
        if found_ids:
            id_ph = ",".join("?" * len(found_ids))
            await db.execute(f"""
                UPDATE ads SET is_active = 0
                WHERE is_active = 1
                  AND category IN ({cat_ph})
                  AND ad_id NOT IN ({id_ph})
            """, (*categories, *found_ids))
        else:
            await db.execute(f"""
                UPDATE ads SET is_active = 0
                WHERE is_active = 1 AND category IN ({cat_ph})
            """, categories)
        await db.commit()


# ================= ЦЕНЫ И СТАТИСТИКА =================

async def get_average_price_and_count(category: str, model: str, days: int = 7,
                                       min_score: float = 0):
    cutoff = (datetime.now() - timedelta(days=days)).isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("""
            SELECT AVG(price), COUNT(*) FROM ads
            WHERE category = ? AND model = ? AND created_at >= ?
              AND (score IS NULL OR score >= ?)
        """, (category, model, cutoff, min_score)) as cur:
            row = await cur.fetchone()
            if row and row[0]:
                return float(row[0]), int(row[1])
            return None, 0


async def get_price_trend(category: str, model: str, days: int = 7) -> Optional[float]:
    now = datetime.now()
    mid = now - timedelta(days=days // 2)
    start = now - timedelta(days=days)
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("""
            SELECT AVG(price) FROM ads
            WHERE category = ? AND model = ?
              AND created_at >= ? AND created_at < ?
              AND (score IS NULL OR score >= 3)
        """, (category, model, start.isoformat(), mid.isoformat())) as cur:
            old_avg = (await cur.fetchone())[0]
        async with db.execute("""
            SELECT AVG(price) FROM ads
            WHERE category = ? AND model = ?
              AND created_at >= ?
              AND (score IS NULL OR score >= 3)
        """, (category, model, mid.isoformat())) as cur:
            new_avg = (await cur.fetchone())[0]
    if not old_avg or not new_avg or old_avg == 0:
        return None
    return round((new_avg - old_avg) / old_avg * 100, 1)


async def get_stats() -> List[Dict[str, Any]]:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("""
            SELECT category, model, COUNT(*), AVG(price)
            FROM ads
            WHERE category IS NOT NULL AND category != ''
            GROUP BY category, model
            ORDER BY COUNT(*) DESC LIMIT 30
        """) as cur:
            return [{"category": r[0], "model": r[1], "count": r[2], "avg_price": r[3]}
                    for r in await cur.fetchall()]


async def get_ads_by_model(category: str, model: str, limit: int = 5,
                            active_only: bool = True) -> List[Dict[str, Any]]:
    async with aiosqlite.connect(DB_PATH) as db:
        where = "WHERE category = ? AND model = ?"
        if active_only:
            where += " AND is_active = 1"
        async with db.execute(f"""
            SELECT ad_id, title, price, location, url, image, region,
                   score, battery, condition, created_at
            FROM ads
            {where}
            ORDER BY created_at DESC
            LIMIT ?
        """, (category, model, limit)) as cur:
            rows = await cur.fetchall()
    return [{
        "ad_id": r[0], "title": r[1], "price": r[2], "location": r[3],
        "url": r[4], "image": r[5], "region": r[6], "score": r[7],
        "battery": r[8], "condition": r[9], "created_at": r[10],
    } for r in rows]


async def get_sale_speed(days: int = 7) -> List[Dict[str, Any]]:
    cutoff = f"-{days} days"
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("""
            SELECT category, model, COUNT(*),
                   AVG(julianday(COALESCE(last_seen, created_at))
                     - julianday(COALESCE(first_seen, created_at))) AS avg_days
            FROM ads
            WHERE is_active = 0
              AND COALESCE(last_seen, created_at) >= datetime('now', ?)
            GROUP BY category, model
        """, (cutoff,)) as cur:
            sold_rows = await cur.fetchall()
        async with db.execute("""
            SELECT category, model, COUNT(*) FROM ads
            WHERE is_active = 1
            GROUP BY category, model
        """) as cur:
            active_rows = await cur.fetchall()

    active_map = {(r[0], r[1]): r[2] for r in active_rows}
    result = []
    for cat, model, sold_count, avg_days in sold_rows:
        active_count = active_map.get((cat, model), 0)
        result.append({
            "category": cat, "model": model,
            "sold_count": sold_count, "active_count": active_count,
            "avg_days": round(avg_days, 1) if avg_days else None,
            "speed_per_day": round(sold_count / max(days, 1), 2),
        })
    return sorted(result, key=lambda x: x["sold_count"], reverse=True)


async def get_hot_models(days: int = 7, limit: int = 5) -> List[Dict[str, Any]]:
    speed = await get_sale_speed(days=days)
    hot = [s for s in speed if s["sold_count"] >= 2 and s["avg_days"] is not None]
    hot.sort(key=lambda x: (x["avg_days"] or 999, -x["sold_count"]))
    return hot[:limit]


async def get_seller_stats(seller_id: str) -> Dict[str, Any]:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("""
            SELECT COUNT(*), COUNT(DISTINCT category) FROM ads WHERE seller_id = ?
        """, (seller_id,)) as cur:
            row = await cur.fetchone()
            return {"total": row[0] if row else 0, "categories": row[1] if row else 0}


async def get_price_history(ad_id: str) -> List[Dict[str, Any]]:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("""
            SELECT price, recorded_at FROM price_history
            WHERE ad_id = ? ORDER BY recorded_at ASC
        """, (ad_id,)) as cur:
            return [{"price": r[0], "at": r[1]} for r in await cur.fetchall()]


async def get_real_deals(user_categories: List[str], regions: List[int] = None,
                          cities: List[str] = None, limit: int = 5) -> List[Dict[str, Any]]:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("""
            SELECT category, model, AVG(price) FROM ads
            WHERE (score IS NULL OR score >= 3)
              AND created_at >= datetime('now', '-7 days')
            GROUP BY category, model
        """) as cur:
            averages = {(r[0], r[1]): r[2] for r in await cur.fetchall()}

        ph = ",".join("?" * len(user_categories)) if user_categories else "''"
        query = f"""
            SELECT title, price, category, model, location, url, image,
                   score, battery, condition, last_price, seller_id, region
            FROM ads
            WHERE created_at >= datetime('now', '-7 days')
              AND category IN ({ph})
        """
        params = list(user_categories)
        if regions:
            reg_ph = ",".join("?" * len(regions))
            query += f" AND region IN ({reg_ph})"
            params.extend(regions)
        if cities:
            city_q = " OR ".join(["location LIKE ?"] * len(cities))
            query += f" AND ({city_q})"
            params.extend([f"%{c}%" for c in cities])

        query += " ORDER BY created_at DESC LIMIT 500"

        async with db.execute(query, params) as cur:
            rows = await cur.fetchall()

    deals = []
    for r in rows:
        (title, price, category, model, location, url, image,
         score, battery, condition, last_price, seller_id, region) = r
        avg = averages.get((category, model))
        if not avg or avg <= 0:
            continue
        if price < avg * 0.85:
            discount = round((1 - price / avg) * 100)
            deals.append({
                "title": title, "price": price, "category": category, "model": model,
                "location": location, "url": url, "image": image,
                "score": score, "battery": battery, "condition": condition,
                "last_price": last_price, "seller_id": seller_id,
                "region": region,
                "avg": avg, "discount": discount,
            })
        if len(deals) >= limit:
            break
    return deals


# ================= ПОЛЬЗОВАТЕЛИ =================

async def get_user_settings(user_id: int) -> Dict[str, Any]:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("""
            SELECT notifications, min_price, max_price, deal_threshold,
                   min_score, min_battery, categories, regions, cities
            FROM user_settings WHERE user_id = ?
        """, (user_id,)) as cur:
            row = await cur.fetchone()
            if row:
                return {
                    "notifications": bool(row[0]),
                    "min_price": row[1], "max_price": row[2],
                    "deal_threshold": row[3], "min_score": row[4], "min_battery": row[5],
                    "categories": row[6].split(",") if row[6] else [],
                    "regions": [int(x) for x in row[7].split(",") if x] if row[7] else [],
                    "cities": row[8].split(",") if row[8] else [],
                }
        await db.execute("INSERT INTO user_settings (user_id) VALUES (?)", (user_id,))
        await db.commit()
        return {
            "notifications": True,
            "min_price": 300, "max_price": 5000,
            "deal_threshold": 20, "min_score": 3, "min_battery": 80,
            "categories": ["iphone"], "regions": [], "cities": [],
        }


async def update_user_setting(user_id: int, key: str, value: Any):
    allowed = {"notifications", "min_price", "max_price", "deal_threshold",
               "min_score", "min_battery", "categories", "regions", "cities"}
    if key not in allowed:
        return
    await get_user_settings(user_id)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(f"UPDATE user_settings SET {key} = ? WHERE user_id = ?",
                         (value, user_id))
        await db.commit()


async def get_subscribed_users() -> List[Dict[str, Any]]:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("""
            SELECT user_id, min_price, max_price, deal_threshold,
                   min_score, min_battery, categories, regions, cities
            FROM user_settings WHERE notifications = 1
        """) as cur:
            rows = await cur.fetchall()
    return [{
        "user_id": r[0],
        "min_price": r[1], "max_price": r[2],
        "deal_threshold": r[3], "min_score": r[4], "min_battery": r[5],
        "categories": r[6].split(",") if r[6] else [],
        "regions": [int(x) for x in r[7].split(",") if x] if r[7] else [],
        "cities": r[8].split(",") if r[8] else [],
    } for r in rows]