<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10%2B-blue?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/Platform-Windows-0078D4?style=for-the-badge&logo=windows&logoColor=white" alt="Platform" />
  <img src="https://img.shields.io/badge/AI-Gemini_2.0-4285F4?style=for-the-badge&logo=google&logoColor=white" alt="Gemini" />
  <img src="https://img.shields.io/badge/Voice-LiveKit-FF6B35?style=for-the-badge" alt="LiveKit" />
  <img src="https://img.shields.io/badge/License-MIT-green?style=for-the-badge" alt="License" />
</p>

# J.A.R.V.I.S.

**Just A Rather Very Intelligent System**

A real-time multimodal AI assistant with voice-first interaction, computer vision, and full system control.

Built with Google Gemini 2.0 Flash + LiveKit for zero-latency voice.

> *Created by **Shaik Irfan Basha***

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| 🎙️ **Voice Control** | Natural conversation with real-time audio |
| 🧠 **Gemini 2.0** | Advanced reasoning and multimodal understanding |
| 👁️ **Vision** | Camera-based object detection and face recognition |
| 🖥️ **System Control** | Open apps, control media, manage files |
| 🌤️ **Services** | Weather, web search, image/video generation |
| 💾 **Memory** | Persistent facts and context across sessions |
| ☁️ **Cloud Sync** | Supabase integration for cross-device sync |
| 📝 **Notes & Docs** | Document reading, PDF merging, quick notes |

---

## 🚀 Quick Start

### 1. Clone & Setup

```bash
git clone https://github.com/shaik-irfan-basha/JARVIS.git
cd JARVIS
```

### 2. Configure Environment

Copy the example and add your API keys:

```bash
cp .env.example .env
```

**Required Keys:**
- `LIVEKIT_URL` / `LIVEKIT_API_KEY` / `LIVEKIT_API_SECRET`
- `GOOGLE_API_KEY` (Gemini)
- `DEEPGRAM_API_KEY` (Speech-to-Text)
- `ELEVEN_API_KEY` (Text-to-Speech)

**Optional Keys:**
- `OPENWEATHER_API_KEY` — Weather
- `STABILITY_API_KEY` — Image generation
- `VIDU_API_KEY` — Video generation
- `SUPABASE_URL` / `SUPABASE_KEY` — Cloud sync

### 3. Install & Run

```bash
# Install dependencies
pip install -r requirements.txt

# Start JARVIS (voice console)
python jarvis.py

# Or with GUI
python jarvis.py gui
```

> **Windows Users:** You can also double-click `JARVIS.bat` — it handles virtual environment, dependencies, and launch automatically.

---

## 📁 Project Structure

```
JARVIS/
├── jarvis.py              # Main entry point
├── JARVIS.bat             # One-click Windows launcher
├── .env.example           # API key template
├── requirements.txt       # Python dependencies
├── pyproject.toml         # Project metadata
│
├── app/                   # Application source code
│   ├── core/              # AI agent, reasoning, memory, personality
│   │   ├── agent.py       # LiveKit voice agent
│   │   ├── reasoning.py   # Tool registry & wrappers
│   │   ├── knowledge.py   # Persistent fact memory
│   │   ├── memory.py      # Conversation memory
│   │   └── personality.py # MCU JARVIS identity
│   ├── tools/             # AI-callable tools
│   │   ├── search.py      # Google search
│   │   ├── weather.py     # Weather info
│   │   ├── vision.py      # Camera & detection
│   │   └── system_tools.py# Volume, brightness, etc.
│   ├── services/          # External integrations
│   │   ├── image.py       # Stability AI image gen
│   │   ├── video.py       # VIDU video gen
│   │   ├── cloud.py       # Supabase sync
│   │   └── automation.py  # App/file/URL opening
│   ├── utils/             # System utilities
│   │   ├── config.py      # YAML + ENV config loader
│   │   ├── windows.py     # Window management
│   │   ├── input.py       # Keyboard/mouse control
│   │   └── logger.py      # Logging setup
│   └── ui/                # User interface
│       └── hud.py         # Iron Man HUD
│
├── data/                  # Runtime data (memory, etc.)
├── output/                # Generated content
├── scripts/               # Utility scripts
└── tests/                 # Test suite
```

---

## 🏗️ Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                      JARVIS SYSTEM                           │
├──────────────────────────────────────────────────────────────┤
│                                                              │
│   ┌─────────────┐    ┌─────────────┐    ┌─────────────┐     │
│   │   User      │◄──►│   LiveKit   │◄──►│   Agent     │     │
│   │  (Voice)    │    │   Server    │    │  (Gemini)   │     │
│   └─────────────┘    └─────────────┘    └─────────────┘     │
│                                               │              │
│                      ┌────────────────────────┤              │
│                      │                        │              │
│              ┌───────▼──────┐        ┌────────▼────────┐     │
│              │    Tools     │        │   Services      │     │
│              │  (Search,    │        │  (Image, Video, │     │
│              │   Weather,   │        │   Cloud Sync)   │     │
│              │   Vision)    │        │                 │     │
│              └──────────────┘        └─────────────────┘     │
│                                                              │
└──────────────────────────────────────────────────────────────┘
```

---

## 🔑 API Keys Reference

| Service | Purpose | Get Key | Free Tier |
|---------|---------|---------|-----------|
| LiveKit | Voice streaming | [cloud.livekit.io](https://cloud.livekit.io/) | Yes (50GB/mo) |
| Google AI | Gemini LLM | [aistudio.google.com](https://aistudio.google.com/app/apikey) | Yes |
| Deepgram | Speech-to-Text | [console.deepgram.com](https://console.deepgram.com/) | Yes ($200 credit) |
| ElevenLabs | Text-to-Speech | [elevenlabs.io](https://elevenlabs.io/) | Yes (10K chars/mo) |
| OpenWeather | Weather | [openweathermap.org](https://openweathermap.org/api) | Yes |
| Stability AI | Image gen | [platform.stability.ai](https://platform.stability.ai/) | Credits |
| Supabase | Cloud sync | [supabase.com](https://supabase.com/) | Yes |

---

## 🤝 Contributing

Contributions are welcome! Here's how:

1. **Fork** the repository
2. **Create** a feature branch: `git checkout -b feature/amazing-feature`
3. **Commit** your changes: `git commit -m 'Add amazing feature'`
4. **Push** to your branch: `git push origin feature/amazing-feature`
5. **Open** a Pull Request

---

## 📜 License

MIT License — See [LICENSE](LICENSE)

---

<p align="center">
  <strong><em>"At your service, Sir. Always."</em></strong>
</p>
