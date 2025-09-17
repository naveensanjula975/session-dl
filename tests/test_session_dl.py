"""
Test suite for session-dl package.
"""
import pytest
from unittest.mock import patch, mock_open
from pathlib import Path

from kodekloud_downloader import __version__, __author__, __description__
from kodekloud_downloader.enums import Quality
from kodekloud_downloader.helpers import parse_input, normalize_name, parse_token
from kodekloud_downloader.main import parse_course_from_url


def test_version():
    """Test that version is correctly set."""
    assert __version__ == "0.1.0"


def test_package_metadata():
    """Test that package metadata is properly defined."""
    assert __author__ == "Session-DL Contributors"
    assert __description__ == "CLI tool to download course content for personal/offline study"


class TestQualityEnum:
    """Test Quality enum functionality."""
    
    def test_quality_values(self):
        """Test all quality values are correct."""
        assert Quality.NHD.value == "360p"
        assert Quality.SD.value == "480p"
        assert Quality.QHD.value == "540p"
        assert Quality.HD.value == "720p"
        assert Quality.FHD.value == "1080p"
    
    def test_get_all_values(self):
        """Test get_all_values returns all quality options."""
        expected = ["360p", "480p", "540p", "720p", "1080p"]
        assert Quality.get_all_values() == expected
    
    def test_is_valid(self):
        """Test quality validation."""
        assert Quality.is_valid("720p") is True
        assert Quality.is_valid("1080p") is True
        assert Quality.is_valid("4K") is False
        assert Quality.is_valid("") is False
    
    def test_get_default(self):
        """Test default quality is 1080p."""
        assert Quality.get_default() == "1080p"
    
    def test_validate_quality_success(self):
        """Test successful quality validation."""
        assert Quality.validate_quality("720p") == "720p"
        assert Quality.validate_quality("1080p") == "1080p"
    
    def test_validate_quality_failure(self):
        """Test quality validation with invalid values."""
        with pytest.raises(ValueError, match="Quality cannot be empty"):
            Quality.validate_quality("")
        
        with pytest.raises(ValueError, match="Invalid quality"):
            Quality.validate_quality("4K")


class TestHelpers:
    """Test helper functions."""
    
    def test_parse_input_single(self):
        """Test parsing single course number."""
        assert parse_input("5") == [5]
    
    def test_parse_input_range(self):
        """Test parsing course range."""
        assert parse_input("1-3") == [1, 2, 3]
        assert parse_input("5-7") == [5, 6, 7]
    
    def test_parse_input_mixed(self):
        """Test parsing mixed ranges and singles."""
        assert parse_input("1,3-5,8") == [1, 3, 4, 5, 8]
        assert parse_input("1-3,6-8,10-11") == [1, 2, 3, 6, 7, 8, 10, 11]
    
    def test_parse_input_with_spaces(self):
        """Test parsing input with spaces."""
        assert parse_input(" 1 - 3 , 5 ") == [1, 2, 3, 5]
    
    def test_parse_input_errors(self):
        """Test parse_input error handling."""
        with pytest.raises(ValueError, match="Input string cannot be empty"):
            parse_input("")
        
        with pytest.raises(ValueError, match="Non-numeric value"):
            parse_input("abc")
        
        with pytest.raises(ValueError, match="Invalid range"):
            parse_input("5-3")
        
        with pytest.raises(ValueError, match="Range values must be positive"):
            parse_input("0-5")
    
    def test_normalize_name(self):
        """Test filename normalization."""
        assert normalize_name("Hello World!") == "Hello World"
        assert normalize_name("Test@#$%Course") == "Test Course"
        assert normalize_name("") == "untitled"
        
        # Test long names are truncated
        long_name = "A" * 150
        normalized = normalize_name(long_name)
        assert len(normalized) <= 100
    
    def test_parse_token_with_valid_file(self):
        """Test cookie token parsing with valid file."""
        cookie_content = """# Netscape HTTP Cookie File
.kodekloud.com	TRUE	/	FALSE	1234567890	session-cookie	abc123token
.kodekloud.com	TRUE	/	FALSE	1234567890	other-cookie	other-value
"""
        with patch("builtins.open", mock_open(read_data=cookie_content)):
            token = parse_token("cookie.txt")
            assert token == "abc123token"
    
    def test_parse_token_missing_file(self):
        """Test cookie parsing with missing file."""
        with pytest.raises(FileNotFoundError):
            parse_token("nonexistent.txt")
    
    def test_parse_token_empty_path(self):
        """Test cookie parsing with empty path."""
        with pytest.raises(ValueError, match="Cookie file path cannot be empty"):
            parse_token("")


class TestMainFunctions:
    """Test main module functions."""
    
    def test_parse_course_from_url_valid(self):
        """Test course URL parsing with valid URL."""
        with patch('kodekloud_downloader.models.helper.fetch_course_detail') as mock_fetch:
            mock_fetch.return_value = "mocked_course"
            
            url = "https://learn.kodekloud.com/courses/docker-training"
            result = parse_course_from_url(url)
            
            mock_fetch.assert_called_once_with("docker-training")
            assert result == "mocked_course"
    
    def test_parse_course_from_url_invalid(self):
        """Test course URL parsing with invalid URLs."""
        with pytest.raises(ValueError, match="URL must be a non-empty string"):
            parse_course_from_url("")
        
        with pytest.raises(ValueError, match="Invalid URL format"):
            parse_course_from_url("not-a-url")
        
        with pytest.raises(ValueError, match="URL does not contain a valid course slug"):
            parse_course_from_url("https://example.com/")


if __name__ == "__main__":
    pytest.main([__file__])