"""
Integration tests for JARVIS tools.
"""

import pytest


class TestToolsIntegration:
    """Integration tests for tool loading and registration."""

    def test_tools_module_import(self):
        """Test that tools module can be imported."""
        from app import tools
        assert tools is not None

    def test_app_package_import(self):
        """Test that app package can be imported."""
        from app import __author__
        assert __author__ == "Irfan Basha"
