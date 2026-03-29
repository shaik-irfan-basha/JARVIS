"""
JARVIS Global State Manager (Central Nervous System)
Allows different modules (GUI, Agent, Vision) to communicate/share their instances.
"""
import logging

class GlobalState:
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(GlobalState, cls).__new__(cls)
            cls._instance._init()
        return cls._instance
    
    def _init(self):
        self.gui = None # Reference to the main HUD Window
        self.agent = None # Reference to the Voice Assistant
        self.vision = None # Reference to Vision System
        self.logger = logging.getLogger("JARVIS.Global")
    
    def register_gui(self, gui_instance):
        self.gui = gui_instance
        self.logger.info("✅ GUI Registered to Global CNS")
        
    def register_agent(self, agent_instance):
        self.agent = agent_instance
        self.logger.info("✅ Agent Registered to Global CNS")
        
    def register_vision(self, vision_instance):
        self.vision = vision_instance
        self.logger.info("✅ Vision System Registered to Global CNS")

# Singleton Accessor
def get_globals():
    return GlobalState()
