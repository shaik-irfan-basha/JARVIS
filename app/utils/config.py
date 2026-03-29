import os
import yaml
from typing import Any, Dict, Optional
from pathlib import Path

# Import the function to load .env files
from dotenv import load_dotenv

from app.utils.logger import logger


class ConfigManager:
    """
    Centralized configuration management system for JARVIS.
    Loads settings from .env and config.yaml and provides a clean interface for access.
    """

    _instance = None

    def __new__(cls):
        """Singleton pattern to ensure only one config instance exists."""
        if cls._instance is None:
            cls._instance = super(ConfigManager, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        """Initialize the configuration manager."""
        if self._initialized:
            return

        # Load environment variables from .env file FIRST
        # This makes os.getenv() work correctly elsewhere
        load_dotenv()
        logger.info("✅ Environment variables loaded from .env")

        self.config_file = Path(__file__).parent.parent / 'config.yaml'
        self._config: Dict[str, Any] = {}
        self._load_config() # Now load config.yaml
        self._sanitize_config()
        self._initialized = True

        logger.info("📋 Configuration Manager initialized")

    def _load_config(self):
        """Load configuration from YAML file."""
        if not self.config_file.exists():
            logger.critical(f"Configuration file not found: {self.config_file}")
            raise FileNotFoundError(f"config.yaml not found at {self.config_file}")

        try:
            with open(self.config_file, 'r', encoding='utf-8') as f:
                self._config = yaml.safe_load(f) or {}
            logger.info(f"✅ Configuration loaded from {self.config_file}")
        except yaml.YAMLError as e:
            logger.critical(f"Failed to parse config.yaml: {e}")
            raise
        except Exception as e:
            logger.critical(f"Failed to load configuration: {e}")
            raise

    def _sanitize_config(self):
        """Sanitize potentially dangerous config values."""
        dangerous_chars = ['|', '&', ';', '$', '`', '\n', '\r']

        def sanitize_value(value):
            """Sanitize a single value."""
            if isinstance(value, str):
                original = value
                for char in dangerous_chars:
                    if char in value:
                        value = value.replace(char, '')
                if value != original:
                    logger.warning(f"Sanitized config value (removed dangerous characters)")
            return value

        def sanitize_dict(d):
            """Recursively sanitize dictionary."""
            if not isinstance(d, dict):
                return

            for key, value in d.items():
                if isinstance(value, dict):
                    sanitize_dict(value)
                elif isinstance(value, list):
                    d[key] = [sanitize_value(v) if isinstance(v, str) else v for v in value]
                else:
                    d[key] = sanitize_value(value)

        sanitize_dict(self._config)
        logger.debug("Configuration sanitized")

    def get(self, key: str, default: Any = None) -> Any:
        """
        Retrieve a configuration value using dot notation from config.yaml.
        For API keys, use os.getenv() directly after load_dotenv().

        Examples:
            config.get('agent.user_name')
            config.get('services.weather.units')
            api_key = os.getenv('STABILITY_API_KEY') # Use this for secrets

        Args:
            key: The configuration key in dot notation (from config.yaml)
            default: Default value if key is not found

        Returns:
            The configuration value or default
        """
        keys = key.split('.')
        value = self._config

        try:
            for k in keys:
                value = value[k]
            return value
        except (KeyError, TypeError):
            # Log only if a default wasn't explicitly provided,
            # indicating the caller might expect the key to exist.
            if default is None:
                 logger.debug(f"Config key '{key}' not found in config.yaml.")
            else:
                 logger.debug(f"Config key '{key}' not found, using provided default: {default}")
            return default

    def set(self, key: str, value: Any):
        """
        Set a configuration value in memory using dot notation.
        Does NOT save automatically. Call save() to persist.

        Args:
            key: The configuration key in dot notation
            value: The value to set
        """
        keys = key.split('.')
        config_dict = self._config

        # Navigate to the parent dictionary
        for k in keys[:-1]:
            # Create nested dictionaries if they don't exist
            config_dict = config_dict.setdefault(k, {})
            if not isinstance(config_dict, dict):
                 logger.error(f"Cannot set key '{key}': Intermediate key '{k}' is not a dictionary.")
                 return

        # Set the value
        config_dict[keys[-1]] = value
        logger.debug(f"Config key '{key}' set in memory to: {value}")

    def reload(self):
        """Reload configuration from .env and config.yaml files."""
        logger.info("Reloading configuration...")
        load_dotenv(override=True) # Reload .env, potentially overriding existing env vars
        logger.info("✅ Environment variables reloaded from .env")
        self._load_config() # Reload config.yaml
        self._sanitize_config()
        logger.info("✅ Configuration reloaded")

    def save(self):
        """Save current configuration (from config.yaml) back to the file."""
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                # Use sort_keys=False to maintain order if desired, though YAML standard doesn't guarantee order
                yaml.safe_dump(self._config, f, default_flow_style=False, allow_unicode=True, sort_keys=False)
            logger.info("✅ Configuration saved to file")
        except Exception as e:
            logger.error(f"Failed to save configuration: {e}")

    def get_all(self) -> Dict[str, Any]:
        """Get the entire configuration dictionary (from config.yaml)."""
        return self._config.copy()

    def exists(self, key: str) -> bool:
        """Check if a configuration key exists in config.yaml."""
        keys = key.split('.')
        value = self._config

        try:
            for k in keys:
                # Check if the current level is a dictionary before proceeding
                if not isinstance(value, dict):
                    return False
                value = value[k]
            return True
        except (KeyError, TypeError):
            return False

    def validate_required_keys(self, required_keys: list) -> bool:
        """
        Validate that required configuration keys exist in config.yaml.

        Args:
            required_keys: List of required keys in dot notation

        Returns:
            True if all keys exist, False otherwise
        """
        missing_keys = [key for key in required_keys if not self.exists(key)]

        if missing_keys:
            logger.error(f"Missing required configuration keys in config.yaml: {missing_keys}")
            return False

        return True

    # Note: get_api_key method removed as os.getenv() should be used directly now.

    def __repr__(self):
        """String representation."""
        num_keys = len(self._config)
        return f"<ConfigManager: {num_keys} top-level keys loaded from {self.config_file.name}>"


# Global singleton instance - ensures everyone imports the same config object
config = ConfigManager()