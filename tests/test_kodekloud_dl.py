"""
Legacy test file - redirects to main test suite.
TODO: Remove this file after migration to test_session_dl.py
"""
from kodekloud_downloader import __version__


def test_version():
    """Test that version is correctly set."""
    assert __version__ == "0.1.0"


def test_import():
    """Test that main modules can be imported without errors."""
    try:
        import kodekloud_downloader.cli
        import kodekloud_downloader.main
        import kodekloud_downloader.helpers
        import kodekloud_downloader.enums
        import kodekloud_downloader.models
        assert True
    except ImportError as e:
        assert False, f"Import failed: {e}"
