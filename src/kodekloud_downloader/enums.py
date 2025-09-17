from enum import Enum
from typing import List


class Quality(str, Enum):
    """Video quality options for downloads."""
    NHD = "360p"  # Nearly HD
    SD = "480p"   # Standard Definition
    QHD = "540p"  # Quarter HD
    HD = "720p"   # High Definition
    FHD = "1080p" # Full HD
    
    @classmethod
    def get_all_values(cls) -> List[str]:
        """Get all available quality values."""
        return [quality.value for quality in cls]
    
    @classmethod
    def is_valid(cls, quality: str) -> bool:
        """Check if a quality string is valid."""
        return quality in cls.get_all_values()
    
    @classmethod
    def get_default(cls) -> str:
        """Get the default quality."""
        return cls.FHD.value
    
    @classmethod
    def validate_quality(cls, quality: str) -> str:
        """
        Validate and return a quality value.
        
        :param quality: Quality string to validate
        :return: Valid quality string
        :raises ValueError: If quality is invalid
        """
        if not quality:
            raise ValueError("Quality cannot be empty")
        
        if not cls.is_valid(quality):
            valid_qualities = ", ".join(cls.get_all_values())
            raise ValueError(f"Invalid quality '{quality}'. Valid options: {valid_qualities}")
        
        return quality
    
    def __str__(self) -> str:
        """String representation of the quality."""
        return self.value
