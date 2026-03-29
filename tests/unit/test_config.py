"""
Tests for ConfigManager
"""

import pytest


class TestConfigManager:
    """Test suite for ConfigManager singleton."""

    def test_config_import(self):
        """Test that config can be imported."""
        from app.utils.config import ConfigManager
        assert ConfigManager is not None

    def test_singleton_pattern(self):
        """Test that ConfigManager follows singleton pattern."""
        from app.utils.config import ConfigManager
        config1 = ConfigManager()
        config2 = ConfigManager()
        assert config1 is config2

    def test_get_with_default(self):
        """Test get method returns default for missing keys."""
        from app.utils.config import ConfigManager
        config = ConfigManager()
        result = config.get("nonexistent.key", "default_value")
        assert result == "default_value"

    def test_exists_method(self):
        """Test exists method for checking key presence."""
        from app.utils.config import ConfigManager
        config = ConfigManager()
        # Agent section should exist in config.yaml
        assert isinstance(config.exists("agent"), bool)
