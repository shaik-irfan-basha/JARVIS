# J.A.R.V.I.S - Setup Guide

> **Just A Rather Very Intelligent System**  
> Created by Shaik Irfan Basha

---

## 🚀 Quick Start (Recommended)

**Just double-click `JARVIS.bat`** - it handles everything automatically!

The intelligent launcher will:
1. ✅ Check Python installation
2. ✅ Create virtual environment (if needed)
3. ✅ Activate environment
4. ✅ Update pip (if needed)
5. ✅ Install dependencies (if needed)
6. ✅ Validate API keys
7. ✅ Launch JARVIS

---

## 📋 Prerequisites

| Requirement | Minimum | Recommended | Download |
|-------------|---------|-------------|----------|
| **Python** | 3.10 | 3.11+ | [python.org](https://www.python.org/downloads/) |
| **RAM** | 8 GB | 16 GB | — |
| **OS** | Windows 10 | Windows 11 | — |
| **Internet** | Required | — | For API calls |

### Python Installation Tips

1. Download from [python.org](https://www.python.org/downloads/)
2. **✅ Check "Add Python to PATH"** during installation
3. Verify: Open CMD and type `python --version`

---

## 🔑 API Keys Setup

JARVIS requires API keys to function. Here's what you need:

### Required Keys (Must Have)

| Service | Purpose | Get Key | Free Tier |
|---------|---------|---------|-----------|
| **LiveKit** | Real-time voice | [cloud.livekit.io](https://cloud.livekit.io/) | Yes (50GB/month) |
| **Google AI** | Gemini LLM | [aistudio.google.com](https://aistudio.google.com/app/apikey) | Yes |
| **Deepgram** | Speech-to-Text | [console.deepgram.com](https://console.deepgram.com/) | Yes ($200 credit) |
| **ElevenLabs** | Text-to-Speech | [elevenlabs.io](https://elevenlabs.io/) | Yes (10K chars/month) |

### Optional Keys (Enhanced Features)

| Service | Purpose | Get Key |
|---------|---------|---------|
| **OpenWeather** | Weather info | [openweathermap.org/api](https://openweathermap.org/api) |
| **Stability AI** | Image generation | [platform.stability.ai](https://platform.stability.ai/) |
| **Supabase** | Cloud sync | [supabase.com](https://supabase.com/) |

### Setting Up .env

1. Copy `.env.example` to `.env`:
   ```
   copy .env.example .env
   ```

2. Edit `.env` with your keys:
   ```env
   # Required
   LIVEKIT_URL=wss://your-project.livekit.cloud
   LIVEKIT_API_KEY=your_key
   LIVEKIT_API_SECRET=your_secret
   GOOGLE_API_KEY=your_google_key
   DEEPGRAM_API_KEY=your_deepgram_key
   ELEVEN_API_KEY=your_elevenlabs_key
   
   # Optional
   OPENWEATHER_API_KEY=your_weather_key
   ```

---

## ☁️ Supabase Configuration (Optional)

If you are using Supabase for cloud sync and remote commands:

1. Go to your **Supabase Dashboard**.
2. Navigate to **Database** -> **Replication**.
3. **Enable Realtime** (Toggle ON) for the `commands` table.
   - This prevents the `Unable to subscribe to changes` error.
4. Ensure your `.env` has:
   ```env
   SUPABASE_URL=your_project_url
   SUPABASE_KEY=your_anon_key
   ```

---

## 🔧 Manual Setup (If Needed)

If you prefer manual setup instead of using `JARVIS.bat`:

### Step 1: Clone Repository
```powershell
git clone https://github.com/shaik-irfan-basha/JARVIS.git
cd JARVIS
```

### Step 2: Create Virtual Environment
```powershell
python -m venv venv
```

### Step 3: Activate Environment
```powershell
# PowerShell
.\venv\Scripts\Activate.ps1

# CMD
venv\Scripts\activate.bat
```

### Step 4: Upgrade pip
```powershell
python -m pip install --upgrade pip
```

### Step 5: Install Dependencies
```powershell
pip install -r requirements.txt
```

### Step 6: Configure Environment
```powershell
copy .env.example .env
notepad .env
# Add your API keys
```

### Step 7: Run JARVIS
```powershell
python jarvis.py console
```

---

## 🎮 Running JARVIS

### Using JARVIS.bat (Recommended)
Just double-click `JARVIS.bat` - it handles everything!

### Using Python Directly
```powershell
# Voice + HUD (Full Mode)
python jarvis.py console

# GUI/HUD Only
python jarvis.py gui
```

### Command Line Arguments
```powershell
JARVIS.bat start    # Quick start
JARVIS.bat setup    # Force setup
```

---

## 🎙️ Voice Commands

Once JARVIS is running, just speak naturally:

| Say This | JARVIS Does |
|----------|-------------|
| "Open Chrome" | Launches Chrome |
| "What's the weather?" | Gets weather info |
| "Take a screenshot" | Captures screen |
| "Remember my birthday is March 15" | Saves to memory |
| "Bye JARVIS" | **Exits JARVIS** |

---

## 🔧 Troubleshooting

### "Python not found"
- Install Python 3.10+ from [python.org](https://www.python.org/downloads/)
- Make sure to check "Add Python to PATH"
- Restart your terminal

### "Module not found"
```powershell
pip install -r requirements.txt
```

### "API key invalid"
- Check your `.env` file
- Make sure keys don't have extra spaces
- Verify keys work on their respective dashboards

### "Connection error"
- Check your internet connection
- Verify `LIVEKIT_URL` starts with `wss://`

### "Camera not working"
- Close other apps using the camera (Zoom, Teams, etc.)
- Try a different camera if available

### JARVIS crashes immediately
```powershell
# Check for errors
python jarvis.py console 2>&1 | more
```

### "Unable to subscribe to changes"
- This means Supabase Realtime is not enabled for your table.
- Go to Supabase Dashboard -> **Database** -> **Replication**.
- Click **0 tables** (Source) or check the **Source** column.
- Toggle **Insert/Update/Delete** for the `commands` table.

---

## 📁 Project Structure

```
JARVIS/
├── JARVIS.bat         # 🚀 One-click launcher
├── jarvis.py          # Python entry point
├── .env               # Your API keys (create from .env.example)
├── requirements.txt   # Dependencies
│
├── app/               # 🧠 JARVIS Application Code
│   ├── core/          # AI Agent, Memory, Personality
│   ├── tools/         # Search, Weather, Vision
│   ├── services/      # Image/Video, Cloud, MCP
│   ├── utils/         # Windows, Input, Files
│   └── ui/            # Iron Man HUD
│
├── data/              # Runtime data
├── output/            # Generated content
└── tests/             # Test suite
```

---

## 🆘 Getting Help

1. Check this guide first
2. Look at error messages in the terminal
3. Check your API keys are valid
4. Make sure all dependencies are installed

---

## 📜 License

MIT License - Created by **Shaik Irfan Basha**

---

<p align="center">
  <strong>"At your service, Sir. Always."</strong>
</p>