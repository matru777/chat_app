import asyncio
import os
import sys
import uuid
import time
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import insert

# Add parent directory to path so we can import models/settings
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.config import settings
from app.models.user import User
from app.models.workspace import Workspace, WorkspaceMember
from app.models.channel import Channel
from app.models.message import Message
from app.core.security import get_password_hash

DATABASE_URL = str(settings.async_database_url)
engine = create_async_engine(DATABASE_URL, echo=False)
AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

async def seed_database():
    print("🚀 Starting Database Seeding (100,000 Messages)")
    print("Using SQLAlchemy Core Bulk Inserts for safe, high-speed execution.")
    
    async with AsyncSessionLocal() as db:
        print("Creating benchmark workspace and channel...")
        
        # 1. Create Dummy User
        user_id = uuid.uuid4()
        bench_user = User(
            id=user_id,
            email=f"bench_seeder_{int(time.time())}@test.com",
            username=f"bench_seeder_{int(time.time())}",
            hashed_password=get_password_hash("password")
        )
        db.add(bench_user)
        await db.flush()  # Force insert into DB immediately to satisfy foreign keys
        
        # 2. Create Dummy Workspace
        ws_id = uuid.uuid4()
        workspace = Workspace(id=ws_id, name="Benchmark Workspace 100K", owner_id=user_id)
        db.add(workspace)
        await db.flush()
        
        db.add(WorkspaceMember(workspace_id=ws_id, user_id=user_id, role="admin"))
        await db.flush()
        
        # 3. Create Dummy Channel
        ch_id = uuid.uuid4()
        channel = Channel(id=ch_id, workspace_id=ws_id, name="benchmark_general", is_public=True)
        db.add(channel)
        
        await db.commit()
        
        print(f"Created Workspace ID: {ws_id}")
        print(f"Created Channel ID: {ch_id}")
        
        print("\nInserting 100,000 messages in batches of 5,000...")
        start_time = time.time()
        
        total_messages = 100000
        batch_size = 5000
        
        for batch in range(total_messages // batch_size):
            # Build dictionaries that perfectly match your Message model fields
            message_dicts = [
                {
                    "id": uuid.uuid4(),
                    "content": f"Benchmark message {batch * batch_size + i} - testing cursor pagination speed.",
                    "user_id": user_id,
                    "channel_id": ch_id,
                }
                for i in range(batch_size)
            ]
            
            # Execute a bulk insert command
            await db.execute(insert(Message).values(message_dicts))
            # Commit after every batch to free up memory!
            await db.commit()
            
            print(f"  -> Inserted batch {batch+1}/{(total_messages // batch_size)}")
            
        duration = time.time() - start_time
        print("\n" + "="*40)
        print("✅ DATABASE SEED COMPLETE")
        print("="*40)
        print(f"Dataset Size       : 100,000 messages")
        print(f"Time Taken         : {duration:.2f} seconds")
        print("="*40)

if __name__ == "__main__":
    asyncio.run(seed_database())
