
import sys
import os
sys.path.insert(0, ".")

from app.core.knowledge import _load_memory
from app.services.supabase_client import supabase_service
from app.utils.config import config
from app.utils.logger import logger

def migrate_local_to_cloud():
    print("🚀 Starting Migration: Local Memory -> Supabase Cloud")
    
    if not supabase_service.is_connected():
        print("❌ Supabase not connected. Check .env")
        return

    data = _load_memory()
    if not data:
        print("⚠️ No local memories found to migrate.")
        return

    user_id = config.agent.user_name + "_01"
    count = 0
    
    for key, value in data.items():
        print(f"   Syncing: {key}...")
        try:
            supabase_service.save_memory(user_id, key, value)
            count += 1
        except Exception as e:
            print(f"   ❌ Failed: {e}")
            
    print(f"\n✅ Migration Complete! {count} facts synced to cloud.")

if __name__ == "__main__":
    migrate_local_to_cloud()
