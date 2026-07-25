import asyncio
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text
from app.core.config import settings

async def main():
    engine = create_async_engine(settings.async_database_url, echo=False)
    
    async with engine.begin() as conn:
        print("🔍 Finding the Benchmark Channel ID...")
        res = await conn.execute(text("SELECT id FROM channels WHERE name = 'benchmark_general' LIMIT 1;"))
        channel_id = res.scalar()
        
        if not channel_id:
            print("❌ Benchmark channel not found! Run db_seed.py first.")
            return

        query = f"EXPLAIN ANALYZE SELECT * FROM messages WHERE channel_id = '{channel_id}' ORDER BY created_at DESC LIMIT 50;"

        print("\n==========================================")
        print("🐌 RUNNING QUERY WITHOUT INDEX...")
        print("==========================================")
        
        # Ensure index is dropped first
        await conn.execute(text("DROP INDEX IF EXISTS idx_messages_channel_created;"))
        
        res = await conn.execute(text(query))
        unoptimized_output = "\n".join([row[0] for row in res.fetchall()])
        print(unoptimized_output)

        print("\n==========================================")
        print("⚡ CREATING COMPOSITE B-TREE INDEX...")
        print("==========================================")
        await conn.execute(text("CREATE INDEX idx_messages_channel_created ON messages (channel_id, created_at DESC);"))
        print("✅ Index created successfully.")

        print("\n==========================================")
        print("🚀 RUNNING QUERY WITH INDEX...")
        print("==========================================")
        res = await conn.execute(text(query))
        optimized_output = "\n".join([row[0] for row in res.fetchall()])
        print(optimized_output)
        
        print("\n==========================================")
        print("🎉 BENCHMARK COMPLETE!")
        print("Look at the 'Execution Time' difference above!")
        print("==========================================")

if __name__ == "__main__":
    asyncio.run(main())
