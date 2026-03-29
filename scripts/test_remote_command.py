
import sys
import time
sys.path.insert(0, ".")

from app.services.supabase_client import supabase_service
from app.utils.logger import logger

def send_test_command():
    print("🚀 Sending Simulated Remote Command...")
    
    if not supabase_service.is_connected():
        print("❌ Supabase not connected.")
        return

    # Simulate a command coming from the "Mobile App"
    command_text = "Who is the Prime Minister of India?"
    
    try:
        data = {
            "command": command_text,
            "origin": "test_script",
            "status": "pending"
        }
        
        # Insert into 'commands' table
        # This should trigger the listener in the main JARVIS app (if running)
        response = supabase_service.client.table("commands").insert(data).execute()
        
        print(f"✅ Command Sent: '{command_text}'")
        print("waiting for execution...")
        
        # Poll for status update
        cmd_id = response.data[0]['id']
        for _ in range(10):
            time.sleep(2)
            check = supabase_service.client.table("commands").select("*").eq("id", cmd_id).execute()
            status = check.data[0]['status']
            print(f"   Status: {status}")
            
            if status == "completed":
                print(f"🎉 Success! JARVIS executed the command.")
                encoded_response = check.data[0].get('response')
                print(f"   Response: {encoded_response}")
                break
                
    except Exception as e:
        print(f"❌ Failed: {e}")

if __name__ == "__main__":
    send_test_command()
