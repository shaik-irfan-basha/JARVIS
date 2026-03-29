"""
Pytest Configuration and Fixtures
==================================

Shared fixtures for JARVIS test suite.
"""

import os
import sys
import pytest

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture
def mock_env(monkeypatch):
    """Set up mock environment variables for testing."""
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")
    monkeypatch.setenv("LIVEKIT_URL", "wss://test.livekit.cloud")
    monkeypatch.setenv("LIVEKIT_API_KEY", "test-api-key")
    monkeypatch.setenv("LIVEKIT_API_SECRET", "test-secret")
    monkeypatch.setenv("DEEPGRAM_API_KEY", "test-deepgram")
    monkeypatch.setenv("ELEVEN_API_KEY", "test-eleven")


@pytest.fixture
def temp_config(tmp_path):
    """Create a temporary config.yaml for testing."""
    config_content = """
agent:
  user_name: "TestUser"
  default_city: "TestCity"

vision:
  fps: 30
  enable_face_recognition: false

services:
  weather:
    units: "metric"
"""
    config_file = tmp_path / "config.yaml"
    config_file.write_text(config_content)
    return config_file
