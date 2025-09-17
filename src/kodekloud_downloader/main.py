import logging
from collections import defaultdict
from pathlib import Path
from typing import Union
from urllib.parse import urlparse

import markdownify
import requests
import yt_dlp
from bs4 import BeautifulSoup

from kodekloud_downloader.helpers import (
    download_all_pdf,
    download_video,
    is_normal_content,
    normalize_name,
    parse_token,
)
from kodekloud_downloader.models.course import CourseDetail
from kodekloud_downloader.models.courses import Course
from kodekloud_downloader.models.helper import fetch_course_detail
from kodekloud_downloader.models.quiz import Quiz

logger = logging.getLogger(__name__)

# Configuration constants
QUIZ_API_URL = "https://mcq-backend-main.kodekloud.com/api/quizzes/all"
LESSON_API_BASE = "https://learn-api.kodekloud.com/api/lessons"
COURSE_URL_BASE = "https://learn.kodekloud.com/user/courses"
DEFAULT_TIMEOUT = 30


def download_quiz(output_dir: str, sep: bool) -> None:
    """
    Download quizzes from the API and save them as Markdown files.

    :param output_dir: The directory path where the Markdown files will be saved.
    :param sep: A boolean flag indicating whether to separate each quiz into individual files.
    :return: None
    :raises ValueError: If `output_dir` is not a valid directory path.
    :raises requests.RequestException: For errors related to the HTTP request.
    :raises IOError: For file I/O errors.
    """
    if not output_dir or not isinstance(output_dir, str):
        raise ValueError("output_dir must be a valid string path")
    
    quiz_markdown = [] if sep else ["# Session-DL Quiz"]
    
    try:
        response = requests.get(QUIZ_API_URL, timeout=DEFAULT_TIMEOUT)
        response.raise_for_status()
    except requests.RequestException as e:
        logger.error(f"Failed to fetch quizzes: {e}")
        raise

    quizzes = [Quiz(**item) for item in response.json()]
    print(f"Total {len(quizzes)} quiz available!")
    
    for quiz_index, quiz in enumerate(quizzes, start=1):
        quiz_name = quiz.name or quiz.topic
        quiz_markdown.append(f"\n## {quiz_name}")
        print(f"Fetching Quiz {quiz_index} - {quiz_name}")
        
        try:
            questions = quiz.fetch_questions()
        except Exception as e:
            logger.error(f"Failed to fetch questions for quiz {quiz_name}: {e}")
            continue

        for index, question in enumerate(questions, start=1):
            quiz_markdown.append(f"\n**{index}. {question.question.strip()}**")
            quiz_markdown.append("\n")
            for answer in question.answers:
                quiz_markdown.append(f"* [ ] {answer}")
            quiz_markdown.append(f"\n**Correct answer:**")
            for answer in question.correctAnswers:
                quiz_markdown.append(f"* [x] {answer}")

            if script := question.code.get("script"):
                quiz_markdown.append(f"\n**Code**: \n{script}")
            if question.explanation:
                quiz_markdown.append(f"\n**Explanation**: {question.explanation}")
            if question.documentationLink:
                quiz_markdown.append(
                    f"\n**Documentation Link**: {question.documentationLink}"
                )

        if sep and quiz_name:
            output_file = Path(output_dir) / f"{normalize_name(quiz_name)}.md"
            markdown_text = "\n".join(quiz_markdown)

            try:
                output_file.parent.mkdir(parents=True, exist_ok=True)
                with open(output_file, "w", encoding="utf-8") as f:
                    f.write(markdown_text)
                print(f"Quiz file written in {output_file}")
            except IOError as e:
                logger.error(f"Failed to write quiz file {output_file}: {e}")

            quiz_markdown = []
        else:
            quiz_markdown.append("\n---\n")

    if not sep:
        output_file = Path(output_dir) / "Session_DL_Quiz.md"
        markdown_text = "\n".join(quiz_markdown)

        try:
            output_file.parent.mkdir(parents=True, exist_ok=True)
            output_file.write_text(markdown_text, encoding="utf-8")
            print(f"Quiz file written in {output_file}")
        except IOError as e:
            logger.error(f"Failed to write combined quiz file {output_file}: {e}")


def parse_course_from_url(url: str) -> CourseDetail:
    """
    Parse the course slug from the given URL and fetch the course details.

    :param url: The URL from which to extract the course slug.
    :return: An instance of `CourseDetail` containing the course details.
    :raises ValueError: If the URL does not contain a valid course slug.
    """
    if not url or not isinstance(url, str):
        raise ValueError("URL must be a non-empty string")
    
    url = url.strip()
    if not url:
        raise ValueError("URL must be a non-empty string")
    
    parsed_url = urlparse(url)
    if not parsed_url.netloc:
        raise ValueError("Invalid URL format")
    
    path_parts = parsed_url.path.strip("/").split("/")
    if not path_parts or not path_parts[-1]:
        raise ValueError("URL does not contain a valid course slug")
    
    course_slug = path_parts[-1]
    return fetch_course_detail(course_slug)


def download_course(
    course: Union[Course, CourseDetail],
    cookie: str,
    quality: str,
    output_dir: Union[str, Path],
    max_duplicate_count: int = 3,
    base_folder_name: str = "SessionDL",
) -> None:
    """
    Download a course from the platform.

    :param course: The Course or CourseDetail object
    :param cookie: The user's authentication cookie
    :param quality: The video quality (e.g. "720p")
    :param output_dir: The output directory for the downloaded course
    :param max_duplicate_count: Maximum duplicate video before cookie expire message
    :param base_folder_name: Base folder name for organizing downloads
    :raises ValueError: For invalid parameters
    :raises requests.RequestException: For API errors
    :raises SystemExit: When duplicate count exceeded (cookie likely expired)
    """
    if not cookie:
        raise ValueError("Cookie is required for authentication")
    
    if not course:
        raise ValueError("Course object is required")
    
    if max_duplicate_count < 1:
        raise ValueError("max_duplicate_count must be >= 1")
    
    try:
        session = requests.Session()
        session_token = parse_token(cookie)
        
        if not session_token:
            raise ValueError("Invalid cookie: no session token found")
        
        headers = {"authorization": f"bearer {session_token}"}
        params = {"course_id": course.id}

        course_detail = (
            fetch_course_detail(course.slug) if isinstance(course, Course) else course
        )

        if not course_detail.modules:
            logger.warning(f"No modules found for course: {course_detail.title}")
            return

        downloaded_videos = defaultdict(int)
        total_lessons = sum(len(module.lessons) for module in course_detail.modules)
        processed_lessons = 0
        
        logger.info(f"Starting download of course: {course_detail.title} ({total_lessons} lessons)")
        
        for module_index, module in enumerate(course_detail.modules, start=1):
            logger.info(f"Processing module {module_index}/{len(course_detail.modules)}: {module.title}")
            
            for lesson_index, lesson in enumerate(module.lessons, start=1):
                processed_lessons += 1
                logger.debug(f"Processing lesson {processed_lessons}/{total_lessons}: {lesson.title}")
                
                file_path = create_file_path(
                    output_dir,
                    course.title,
                    module_index,
                    module.title,
                    lesson_index,
                    lesson.title,
                    base_folder_name,
                )

                try:
                    if lesson.type == "video":
                        url = f"{LESSON_API_BASE}/{lesson.id}"
                        response = session.get(url, headers=headers, params=params, timeout=DEFAULT_TIMEOUT)
                        response.raise_for_status()
                        
                        lesson_video_url = response.json().get("video_url")
                        if not lesson_video_url:
                            logger.warning(f"No video URL found for lesson {lesson.title}")
                            continue
                        
                        # Extract video ID more safely
                        video_id = lesson_video_url.split('/')[-1]
                        if not video_id:
                            logger.warning(f"Could not extract video ID from {lesson_video_url}")
                            continue
                        
                        current_video_url = f"https://player.vimeo.com/video/{video_id}"
                        
                        if (
                            current_video_url in downloaded_videos
                            and downloaded_videos[current_video_url] > max_duplicate_count
                        ):
                            raise SystemExit(
                                f"The following video is downloaded more than {max_duplicate_count} times. "
                                "\nYour cookie might have expired or you don't have access/enrolled to the course. "
                                "\nPlease refresh/regenerate the cookie or enroll in the course and try again."
                            )
                        
                        download_video_lesson(current_video_url, file_path, cookie, quality)
                        downloaded_videos[current_video_url] += 1
                        
                    else:
                        lesson_url = f"{COURSE_URL_BASE}/{course.slug}/module/{module.id}/lesson/{lesson.id}"
                        download_resource_lesson(lesson_url, file_path, cookie)
                        
                except requests.RequestException as e:
                    logger.error(f"Failed to fetch lesson {lesson.title}: {e}")
                    continue
                except Exception as e:
                    logger.error(f"Unexpected error processing lesson {lesson.title}: {e}")
                    continue
        
        logger.info(f"Completed download of course: {course_detail.title}")
        
    except ValueError as e:
        logger.error(f"Invalid parameters: {e}")
        raise
    except Exception as e:
        logger.error(f"Failed to download course {getattr(course, 'title', 'Unknown')}: {e}")
        raise


def create_file_path(
    output_dir: Union[str, Path],
    course_name: str,
    module_index: int,
    module_name: str,
    lesson_index: int,
    lesson_name: str,
    base_folder_name: str = "SessionDL",
) -> Path:
    """
    Create a file path for a lesson.

    :param output_dir: The output directory for the downloaded course
    :param course_name: The course name
    :param module_index: The module index
    :param module_name: The module name
    :param lesson_index: The lesson index
    :param lesson_name: The lesson name
    :param base_folder_name: Base folder name for organizing downloads
    :return: The created file path
    """
    return Path(
        Path(output_dir)
        / base_folder_name
        / normalize_name(course_name)
        / f"{module_index:02d} - {normalize_name(module_name)}"
        / f"{lesson_index:02d} - {normalize_name(lesson_name)}"
    )


def download_video_lesson(
    lesson_video_url: str, file_path: Path, cookie: str, quality: str
) -> None:
    """
    Download a video lesson.

    :param lesson_video_url: The lesson video URL
    :param file_path: The output file path for the video
    :param cookie: The user's authentication cookie
    :param quality: The video quality (e.g. "720p")
    """
    logger.info(f"Writing video file... {file_path}...")
    file_path.parent.mkdir(parents=True, exist_ok=True)
    logger.info(f"Parsing url: {lesson_video_url}")
    
    try:
        download_video(
            url=lesson_video_url,
            output_path=file_path,
            cookie=cookie,
            quality=quality,
        )
    except yt_dlp.utils.UnsupportedError as ex:
        logger.error(
            f"Could not download video from {lesson_video_url}. "
            "Please open link manually and verify that video exists!"
        )
    except yt_dlp.utils.DownloadError as ex:
        logger.error(
            f"Access denied while downloading video from {lesson_video_url}: {ex}"
        )
    except Exception as ex:
        logger.error(f"Unexpected error downloading video from {lesson_video_url}: {ex}")


def download_resource_lesson(lesson_url: str, file_path: Path, cookie: str) -> None:
    """
    Download a resource lesson.

    :param lesson_url: The lesson url
    :param file_path: The output file path for the resource
    :param cookie: The user's authentication cookie
    """
    headers = {'Cookie': cookie} if cookie else {}
    
    try:
        response = requests.get(lesson_url, headers=headers, timeout=30)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.content, "html.parser")
        content = soup.find("div", class_="learndash_content_wrap")

        if content and is_normal_content(content):
            logger.info(f"Writing resource file... {file_path}...")
            file_path.parent.mkdir(parents=True, exist_ok=True)
            
            markdown_content = markdownify.markdownify(content.prettify())
            file_path.with_suffix(".md").write_text(markdown_content, encoding="utf-8")
            
            download_all_pdf(content=content, download_path=file_path.parent, cookie=cookie)
        else:
            logger.warning(f"No valid content found for resource lesson: {lesson_url}")
            
    except requests.RequestException as e:
        logger.error(f"Failed to download resource lesson from {lesson_url}: {e}")
    except Exception as e:
        logger.error(f"Unexpected error processing resource lesson {lesson_url}: {e}")
