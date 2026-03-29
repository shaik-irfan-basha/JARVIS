
import os
from supabase import create_client, Client
from app.utils.logger import logger

class SupabaseManager:
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(SupabaseManager, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
            
        self.url = os.environ.get("SUPABASE_URL")
        self.key = os.environ.get("SUPABASE_KEY")
        self.client: Client = None
        
        if self.url and self.key:
            try:
                self.client = create_client(self.url, self.key)
                logger.info("✅ Connected to Supabase Cloud")
            except Exception as e:
                logger.error(f"❌ Failed to connect to Supabase: {e}")
        else:
            logger.warning("⚠️ Supabase URL/KEY not found in .env. Cloud features disabled.")
            
        self._initialized = True

    def is_connected(self):
        return self.client is not None

    # Sync memory to cloud
    def save_memory(self, user_id: str, key: str, value: str):
        if not self.is_connected():
            return None
        
        try:
            data = {
                "user_id": user_id,
                "key": key,
                "value": value,
                "created_at": "now()"
            }
            response = self.client.table("memories").insert(data).execute()
            logger.info(f"☁️ Memory synced to cloud: {key}")
            return response
        except Exception as e:
            logger.error(f"Failed to sync memory: {e}")
            return None

    # Retrieve memories from cloud
    def get_memories(self, user_id: str):
        if not self.is_connected():
            return []
        try:
            response = self.client.table("memories").select("*").eq("user_id", user_id).execute()
            return response.data
        except Exception as e:
            logger.error(f"Failed to fetch memories: {e}")
            return []

    # Listen for remote commands (Realtime)
    async def listen_for_commands(self, on_command_received):
        if not self.is_connected():
            return
        
        logger.info("📡 Connecting to Realtime Command Channel...")
        
        def handle_insert(payload):
            # Payload is a TypedDict: {'data': {'record': {...}, ...}, ...}
            data = payload.get('data', {})
            command = data.get('record', {})
            
            cmd_text = command.get('command')
            cmd_id = command.get('id')
            logger.info(f"⚡ Remote Command Received: {cmd_text}")
            
            # Execute the callback
            if on_command_received and cmd_text:
                on_command_received(cmd_text, cmd_id)

        try:
            # Check network connectivity first
            import socket
            try:
                socket.create_connection(("8.8.8.8", 53), timeout=3)
            except OSError:
                logger.warning("⚠️ No internet connection. Remote commands disabled.")
                return
            
            from supabase import create_async_client
            # Create a dedicated async client for realtime
            async_client = await create_async_client(self.url, self.key)
            
            channel = async_client.channel('public:commands')
            
            # Use on_postgres_changes for async client
            channel.on_postgres_changes(
                event='INSERT', 
                schema='public', 
                table='commands', 
                callback=handle_insert
            )
            await channel.subscribe()
            logger.info("✅ Listening for remote commands (Async)...")
            
            # Keep alive - store client to prevent GC
            self._async_client = async_client
            
        except Exception as e:
            # Log once and continue without realtime
            logger.warning(f"⚠️ Realtime unavailable: {e}. Remote commands disabled.")

    async def disconnect(self):
        """Disconnects the realtime client to prevent hanging on shutdown."""
        if hasattr(self, '_async_client') and self._async_client:
            logger.info("🔌 Disconnecting Supabase Realtime Client...")
            try:
                # Remove all channels and close the realtime connection
                await self._async_client.realtime.remove_all_channels()
                logger.info("✅ Supabase Realtime Client disconnected.")
            except Exception as e:
                logger.warning(f"Error disconnecting Supabase client: {e}")

    # Update command status
    def update_command_status(self, cmd_id, status, response=None):
        if not self.is_connected():
            return
        try:
            self.client.table("commands").update({
                "status": status, 
                "response": response,
                "executed_at": "now()"
            }).eq("id", cmd_id).execute()
        except Exception as e:
            logger.error(f"Failed to update command status: {e}")

# Global instance
supabase_service = SupabaseManager()
