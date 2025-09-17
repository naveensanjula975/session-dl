#!/usr/bin/env python3
"""
Quick validation script to test the updated code.
"""
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

def test_imports():
    """Test that all required imports work."""
    try:
        from kodekloud_downloader import __version__, __author__, __description__
        print(f"✅ Package metadata loaded: v{__version__} by {__author__}")
        
        from kodekloud_downloader.enums import Quality
        print("✅ Quality enum imported successfully")
        
        from kodekloud_downloader.helpers import parse_input, normalize_name, parse_token
        print("✅ Helper functions imported successfully")
        
        from kodekloud_downloader.main import parse_course_from_url
        print("✅ Main functions imported successfully")
        
        return True
    except ImportError as e:
        print(f"❌ Import error: {e}")
        return False

def test_basic_functionality():
    """Test basic functionality without external dependencies."""
    try:
        from kodekloud_downloader.enums import Quality
        from kodekloud_downloader.helpers import parse_input, normalize_name
        
        # Test Quality enum
        assert Quality.get_default() == "1080p"
        assert Quality.is_valid("720p") is True
        assert Quality.is_valid("4K") is False
        print("✅ Quality enum tests passed")
        
        # Test parse_input
        assert parse_input("1-3") == [1, 2, 3]
        assert parse_input("1,3,5") == [1, 3, 5]
        print("✅ parse_input tests passed")
        
        # Test normalize_name
        assert normalize_name("Hello World!") == "Hello World"
        assert normalize_name("") == "untitled"
        print("✅ normalize_name tests passed")
        
        return True
    except Exception as e:
        print(f"❌ Functionality test error: {e}")
        return False

def test_url_parsing():
    """Test URL parsing functionality."""
    try:
        from kodekloud_downloader.main import parse_course_from_url
        
        # Test error cases (these should raise ValueError)
        try:
            parse_course_from_url("")
            print("❌ Empty URL should raise ValueError")
            return False
        except ValueError:
            print("✅ Empty URL correctly raises ValueError")
        
        try:
            parse_course_from_url("not-a-url")
            print("❌ Invalid URL should raise ValueError")
            return False
        except ValueError:
            print("✅ Invalid URL correctly raises ValueError")
        
        try:
            parse_course_from_url("https://example.com/")
            print("❌ URL without course slug should raise ValueError")
            return False
        except ValueError:
            print("✅ URL without course slug correctly raises ValueError")
        
        return True
    except Exception as e:
        print(f"❌ URL parsing test error: {e}")
        return False

if __name__ == "__main__":
    print("🔍 Validating session-dl code updates...")
    print()
    
    success = True
    
    print("📦 Testing imports...")
    success &= test_imports()
    print()
    
    print("⚙️ Testing basic functionality...")
    success &= test_basic_functionality()
    print()
    
    print("🔗 Testing URL parsing...")
    success &= test_url_parsing()
    print()
    
    if success:
        print("🎉 All validation tests passed! Code is ready.")
        sys.exit(0)
    else:
        print("❌ Some tests failed. Please check the issues above.")
        sys.exit(1)