import logging
import re
import string
from pathlib import Path
from typing import List, Optional

import prettytable
import requests
import yt_dlp

from kodekloud_downloader.models.courses import Course

logger = logging.getLogger(__name__)


def parse_input(input_str: str) -> List[int]:
    """
    Parse the input string and return a list of integers based on the given logic.

    :param input_str: A string representing the input ranges.
    :rtype: A list of integers.
    :raises ValueError: If an invalid range is encountered.

    Examples:
        >>> parse_input('1')
        [1]
        >>> parse_input('1-5')
        [1, 2, 3, 4, 5]
        >>> parse_input('1-3,6-8,10-11')
        [1, 2, 3, 6, 7, 8, 10, 11]
    """
    if not input_str or not input_str.strip():
        raise ValueError("Input string cannot be empty")
    
    input_str = input_str.strip()
    ranges = [r.strip() for r in input_str.split(",")]
    result = []

    for r in ranges:
        if not r:  # Skip empty ranges from consecutive commas
            continue
            
        try:
            if "-" in r:
                parts = r.split("-")
                if len(parts) != 2:
                    raise ValueError(f"Invalid range format: {r}")
                
                start_str, end_str = parts
                if not start_str.strip() or not end_str.strip():
                    raise ValueError(f"Invalid range format: {r}")
                
                start, end = int(start_str.strip()), int(end_str.strip())
                if start <= 0 or end <= 0:
                    raise ValueError(f"Range values must be positive: {r}")
                if start > end:
                    raise ValueError(f"Invalid range (start > end): {r}")
                result.extend(range(start, end + 1))
            else:
                num = int(r.strip())
                if num <= 0:
                    raise ValueError(f"Course numbers must be positive: {num}")
                result.append(num)
        except ValueError as e:
            if "invalid literal" in str(e):
                raise ValueError(f"Non-numeric value in input: {r}")
            raise

    if not result:
        raise ValueError("No valid course numbers found in input")

    return result


def select_courses(courses: List[Course]) -> List[Course]:
    """
    Display a table of courses and ask the user to select one or multiple courses by entering its number.

    :param courses: A list of Course objects to choose from
    :return: The selected list of Course object
    """
    if not courses:
        logger.warning("No courses available to select from")
        return []
    
    table = prettytable.PrettyTable()
    table.field_names = ["No.", "Name", "Type", "Categories"]

    for i, course in enumerate(courses):
        table.add_row(
            [
                i + 1,
                course.title,
                course.plan,
                ", ".join([category.name for category in course.categories]),
            ]
        )

    table.align["No."] = "l"
    table.align["Name"] = "l"
    table.align["Type"] = "l"
    table.align["Categories"] = "l"

    print(table)

    user_selected_courses = []
    while True:
        try:
            user_input = input(
                "Enter the courses you want to select (Multiple courses can be passes using this format 1,6-9,10-11): "
            ).strip()
            
            if not user_input:
                print("Please enter at least one course number.")
                continue
                
            selected_courses = parse_input(user_input)
            
            # Validate course numbers are within range
            invalid_courses = [num for num in selected_courses if num < 1 or num > len(courses)]
            if invalid_courses:
                print(f"Invalid course numbers: {invalid_courses}. Please enter numbers between 1 and {len(courses)}.")
                continue
            
            # Remove duplicates while preserving order
            seen = set()
            unique_courses = []
            for course_num in selected_courses:
                if course_num not in seen:
                    seen.add(course_num)
                    unique_courses.append(courses[course_num - 1])
            
            user_selected_courses = unique_courses
            break
            
        except ValueError as e:
            print(f"Invalid input format: {e}. Please try again.")
        except KeyboardInterrupt:
            print("\nOperation cancelled by user.")
            return []
        except Exception as e:
            logger.error(f"Unexpected error during course selection: {e}")
            print("An error occurred. Please try again.")

    return user_selected_courses


def normalize_name(name: str) -> str:
    """
    Remove punctuation and problematic characters from a string for safe file naming.

    :param name: The input string
    :return: The string without punctuation and unsafe characters
    """
    if not name:
        return "untitled"
    
    # Remove punctuation and replace with spaces
    normalized = name.translate(str.maketrans(string.punctuation, " " * len(string.punctuation)))
    
    # Replace multiple spaces with single space and strip
    normalized = " ".join(normalized.split())
    
    # Limit length for filesystem compatibility
    if len(normalized) > 100:
        normalized = normalized[:100].rstrip()
    
    return normalized or "untitled"


def download_video(url: str, output_path: Path, cookie: str, quality: str) -> None:
    """
    Download a video using yt_dlp with the given options.

    :param url: The video URL
    :param output_path: The output directory for the downloaded video
    :param cookie: The user's authentication cookie
    :param quality: The video quality (e.g. "720p")
    """
    if not url or not url.strip():
        raise ValueError("URL cannot be empty")
    
    if not output_path:
        raise ValueError("Output path cannot be empty")
    
    if not cookie:
        raise ValueError("Cookie file path cannot be empty")
    
    # Validate quality format
    if not quality or not quality.endswith('p'):
        raise ValueError("Quality must be in format like '720p', '1080p'")
    
    headers = {
        "Referer": "https://learn.kodekloud.com/",  # Keep for compatibility
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    
    # Ensure parent directory exists
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    ydl_opts = {
        "format": f"bestvideo[height<={quality[:-1]}]+bestaudio/best[height<={quality[:-1]}]/best",
        "concurrent_fragment_downloads": 15,
        "outtmpl": f"{output_path}.%(ext)s",
        "verbose": logger.getEffectiveLevel() == logging.DEBUG,
        "cookiefile": cookie,
        "merge_output_format": "mkv",
        "writesubtitles": False,
        "http_headers": headers,
        "retries": 3,  # Add retry logic
        "fragment_retries": 3,
        "socket_timeout": 30,
    }
    logger.debug(f"Calling download with following options: {ydl_opts}")
    
    max_attempts = 2
    for attempt in range(max_attempts):
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])  # Pass as list for consistency
            logger.info(f"Successfully downloaded video to {output_path}")
            return
        except yt_dlp.utils.UnsupportedError as e:
            logger.error(f"Unsupported video format or URL: {url} - {e}")
            raise
        except yt_dlp.utils.DownloadError as e:
            if attempt < max_attempts - 1:
                logger.warning(f"Download attempt {attempt + 1} failed for {url}: {e}. Retrying...")
                continue
            logger.error(f"Download failed after {max_attempts} attempts for {url}: {e}")
            raise
        except Exception as e:
            if attempt < max_attempts - 1:
                logger.warning(f"Unexpected error on attempt {attempt + 1} for {url}: {e}. Retrying...")
                continue
            logger.error(f"Unexpected error downloading video {url} after {max_attempts} attempts: {e}")
            raise


def is_normal_content(content: str) -> bool:
    """
    Check if the content is not a lab or feedback.

    :param content: The input content
    :return: True if the content is normal, False otherwise
    """
    is_lab = content.find("div", class_="start-lab-button")
    is_feedback = content.find_all("iframe")
    return not (is_lab or is_feedback)


def download_all_pdf(content, download_path: Path, cookie: str) -> None:
    """
    Download all PDF files from the given content.

    :param content: The content containing the PDF links
    :param download_path: The output directory for the downloaded PDFs
    :param cookie: The user's authentication cookie
    """
    for link in content.find_all("a"):
        href = link.get("href")
        if href and href.endswith("pdf"):
            try:
                file_name = download_path / Path(href).name
                logger.info(f"Downloading {file_name}...")
                response = requests.get(href, headers={"Cookie": cookie}, timeout=30)
                response.raise_for_status()
                download_path.mkdir(parents=True, exist_ok=True)
                file_name.write_bytes(response.content)
            except requests.RequestException as e:
                logger.error(f"Failed to download PDF from {href}: {e}")
            except (OSError, IOError) as e:
                logger.error(f"Failed to write PDF file {file_name}: {e}")
            except Exception as e:
                logger.error(f"Unexpected error downloading PDF {href}: {e}")


def parse_token(cookiefile: str) -> Optional[str]:
    """
    Parse the session cookie from a file containing cookies.

    :param cookiefile: The path to the file containing cookies.
    :return: The value of the 'session-cookie' if found, otherwise None.
    :raises FileNotFoundError: If the cookie file does not exist.
    :raises IOError: If there is an error reading the file.
    """
    if not cookiefile:
        raise ValueError("Cookie file path cannot be empty")
    
    cookies = {}
    try:
        with open(cookiefile, "r", encoding="utf-8") as fp:
            for line_num, line in enumerate(fp, 1):
                line = line.strip()
                if not line or re.match(r"^\#", line):
                    continue
                
                line_fields = line.split("\t")
                if len(line_fields) < 7:
                    logger.warning(f"Malformed cookie line {line_num} in {cookiefile}: expected 7 fields, got {len(line_fields)}")
                    continue
                
                try:
                    cookie_name = line_fields[5]
                    cookie_value = line_fields[6]
                    if cookie_name and cookie_value:
                        cookies[cookie_name] = cookie_value
                except IndexError:
                    logger.warning(f"Could not parse cookie line {line_num} in {cookiefile}")
                    continue
                    
    except FileNotFoundError:
        raise FileNotFoundError(f"The cookie file {cookiefile} does not exist.")
    except IOError as e:
        raise IOError(f"Error reading the cookie file {cookiefile}: {e}")
    except UnicodeDecodeError as e:
        raise IOError(f"Cookie file {cookiefile} contains invalid characters: {e}")

    session_cookie = cookies.get("session-cookie")
    if not session_cookie:
        logger.warning(f"No 'session-cookie' found in {cookiefile}. Available cookies: {list(cookies.keys())}")
    
    return session_cookie
