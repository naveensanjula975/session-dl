import logging
import time
from typing import List

import requests

from kodekloud_downloader.models.course import CourseDetail
from kodekloud_downloader.models.courses import ApiResponse, Course

logger = logging.getLogger(__name__)

# Configuration
API_BASE_URL = "https://learn-api.kodekloud.com/api"
DEFAULT_TIMEOUT = 30
MAX_RETRIES = 3
RETRY_DELAY = 1  # seconds


def _make_api_request(url: str, params: dict = None, timeout: int = DEFAULT_TIMEOUT) -> dict:
    """
    Make an API request with retry logic and error handling.
    
    :param url: The API endpoint URL
    :param params: Query parameters
    :param timeout: Request timeout in seconds
    :return: JSON response data
    :raises requests.RequestException: For API errors
    """
    for attempt in range(MAX_RETRIES):
        try:
            logger.debug(f"Making API request to {url} (attempt {attempt + 1})")
            response = requests.get(url, params=params, timeout=timeout)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.Timeout:
            logger.warning(f"Timeout on attempt {attempt + 1} for {url}")
            if attempt < MAX_RETRIES - 1:
                time.sleep(RETRY_DELAY * (attempt + 1))  # Exponential backoff
                continue
            raise
        except requests.exceptions.RequestException as e:
            logger.error(f"API request failed on attempt {attempt + 1} for {url}: {e}")
            if attempt < MAX_RETRIES - 1:
                time.sleep(RETRY_DELAY * (attempt + 1))
                continue
            raise
    
    raise requests.RequestException(f"Failed to fetch data from {url} after {MAX_RETRIES} attempts")


def fetch_courses(page: int, limit: int) -> ApiResponse:
    """
    Fetch courses from the API with pagination.
    
    :param page: Page number (1-based)
    :param limit: Number of courses per page
    :return: API response with courses and metadata
    :raises ValueError: For invalid parameters
    :raises requests.RequestException: For API errors
    """
    if page < 1:
        raise ValueError("Page number must be >= 1")
    if limit < 1 or limit > 100:
        raise ValueError("Limit must be between 1 and 100")
    
    url = f"{API_BASE_URL}/courses"
    params = {"page": page, "limit": limit}
    
    try:
        data = _make_api_request(url, params)
        return ApiResponse(**data)
    except Exception as e:
        logger.error(f"Failed to fetch courses (page={page}, limit={limit}): {e}")
        raise


def collect_all_courses() -> List[Course]:
    """
    Collect all available courses by paginating through the API.
    
    :return: List of all courses
    :raises requests.RequestException: For API errors
    """
    all_courses = []
    page = 1
    limit = 30
    total_pages_estimate = None
    
    logger.info("Starting to collect all courses...")
    
    while True:
        try:
            api_response = fetch_courses(page, limit)
            all_courses.extend(api_response.courses)
            
            # Log progress
            if total_pages_estimate is None and api_response.metadata.total_count > 0:
                total_pages_estimate = (api_response.metadata.total_count + limit - 1) // limit
            
            logger.info(f"Fetched page {page} of {total_pages_estimate or '?'} ({len(api_response.courses)} courses)")
            
            if api_response.metadata.next_page is None:
                break
            page = api_response.metadata.next_page
            
        except Exception as e:
            logger.error(f"Failed to collect courses on page {page}: {e}")
            raise
    
    logger.info(f"Successfully collected {len(all_courses)} total courses")
    return all_courses


def fetch_course_detail(slug: str) -> CourseDetail:
    """
    Fetch detailed information for a specific course.
    
    :param slug: Course slug identifier
    :return: Detailed course information
    :raises ValueError: For invalid slug
    :raises requests.RequestException: For API errors
    """
    if not slug or not slug.strip():
        raise ValueError("Course slug cannot be empty")
    
    slug = slug.strip()
    url = f"{API_BASE_URL}/courses/{slug}"
    
    try:
        logger.debug(f"Fetching course details for slug: {slug}")
        data = _make_api_request(url)
        return CourseDetail(**data)
    except requests.exceptions.HTTPError as e:
        if e.response.status_code == 404:
            raise ValueError(f"Course not found: {slug}")
        logger.error(f"HTTP error fetching course {slug}: {e}")
        raise
    except Exception as e:
        logger.error(f"Failed to fetch course details for {slug}: {e}")
        raise


# Example usage
if __name__ == "__main__":
    import sys
    
    logging.basicConfig(level=logging.INFO)
    
    try:
        courses = collect_all_courses()
        if courses:
            course_detail = fetch_course_detail(courses[0].slug)
            print(f"Title: {course_detail.title}")
            print(f"Description: {course_detail.description}")
            print(f"Modules: {len(course_detail.modules)}")
        else:
            print("No courses found")
    except Exception as e:
        logger.error(f"Example failed: {e}")
        sys.exit(1)
