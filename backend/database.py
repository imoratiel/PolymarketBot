import aiosqlite
from config import settings

DB_PATH = settings.db_path

async def get_db():
    return await aiosqlite.connect(DB_PATH)

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS paper_balance (
                id INTEGER PRIMARY KEY,
                balance REAL DEFAULT 10000.0,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS paper_positions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                market_id TEXT NOT NULL,
                market_question TEXT NOT NULL,
                outcome TEXT NOT NULL,
                token_id TEXT NOT NULL,
                shares REAL NOT NULL,
                avg_price REAL NOT NULL,
                opened_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                status TEXT DEFAULT 'open'
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS paper_trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                market_id TEXT NOT NULL,
                market_question TEXT NOT NULL,
                outcome TEXT NOT NULL,
                token_id TEXT NOT NULL,
                side TEXT NOT NULL,
                shares REAL NOT NULL,
                price REAL NOT NULL,
                total_cost REAL NOT NULL,
                pnl REAL DEFAULT 0.0,
                trade_type TEXT DEFAULT 'manual',
                strategy TEXT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS bot_config (
                id INTEGER PRIMARY KEY,
                strategy TEXT DEFAULT 'momentum',
                enabled INTEGER DEFAULT 0,
                max_position_size REAL DEFAULT 200.0,
                max_positions INTEGER DEFAULT 5,
                min_probability REAL DEFAULT 0.05,
                max_probability REAL DEFAULT 0.95,
                min_volume REAL DEFAULT 1000.0,
                settings TEXT DEFAULT '{}'
            )
        """)

        # Seed initial balance if not exists
        row = await db.execute("SELECT id FROM paper_balance WHERE id=1")
        if not await row.fetchone():
            await db.execute(
                "INSERT INTO paper_balance (id, balance) VALUES (1, ?)",
                (settings.initial_balance,)
            )

        # Seed bot config if not exists
        row = await db.execute("SELECT id FROM bot_config WHERE id=1")
        if not await row.fetchone():
            await db.execute("INSERT INTO bot_config (id) VALUES (1)")

        await db.commit()
