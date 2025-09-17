import logging
from pathlib import Path
from typing import Union

import click
import validators

from kodekloud_downloader.enums import Quality
from kodekloud_downloader.helpers import select_courses
from kodekloud_downloader.main import (
    download_course,
    download_quiz,
    parse_course_from_url,
)
from kodekloud_downloader.models.helper import collect_all_courses


@click.group()
@click.option("-v", "--verbose", count=True, help="Increase log level verbosity")
def session_dl(verbose):
    """Session-DL: CLI tool to download course content for personal/offline study."""
    logging.basicConfig(
        format="%(asctime)s - %(levelname)s - %(message)s", level=logging.INFO
    )
    if verbose == 1:
        logging.getLogger().setLevel(logging.INFO)
    elif verbose >= 2:
        logging.getLogger().setLevel(logging.DEBUG)


@session_dl.command()
@click.argument("course_url", required=False)
@click.option(
    "--quality",
    "-q",
    default="1080p",
    type=click.Choice([quality.value for quality in Quality]),
    help="Quality of the video to be downloaded.",
)
@click.option(
    "--output-dir",
    "-o",
    default=Path.home() / "Downloads",
    help="Output directory where downloaded files will be store.",
)
@click.option(
    "--cookie",
    "-c",
    required=True,
    help="Cookie file. Course should be accessible via this.",
)
@click.option(
    "--max-duplicate-count",
    "-mdc",
    default=3,
    type=int,
    help="If same video is downloaded this many times, then download stops",
)
def download(
    course_url,
    quality: str,
    output_dir: Union[Path, str],
    cookie,
    max_duplicate_count: int,
):
    """Download courses. If no URL provided, shows interactive course selection."""
    # Validate cookie file exists
    if not Path(cookie).exists():
        logging.error(f"Cookie file not found: {cookie}")
        raise SystemExit(1)
    
    try:
        if course_url is None:
            courses = collect_all_courses()
            if not courses:
                logging.error("No courses found. Please check your connection and cookie.")
                raise SystemExit(1)
            
            selected_courses = select_courses(courses)
            if not selected_courses:
                logging.info("No courses selected. Exiting.")
                return
            
            for selected_course in selected_courses:
                download_course(
                    course=selected_course,
                    cookie=cookie,
                    quality=quality,
                    output_dir=output_dir,
                    max_duplicate_count=max_duplicate_count,
                )
        elif validators.url(course_url):
            course_detail = parse_course_from_url(course_url)
            download_course(
                course=course_detail,
                cookie=cookie,
                quality=quality,
                output_dir=output_dir,
                max_duplicate_count=max_duplicate_count,
            )
        else:
            logging.error("Please enter a valid URL")
            raise SystemExit(1)
    except KeyboardInterrupt:
        logging.info("Download cancelled by user")
        raise SystemExit(0)
    except Exception as e:
        logging.error(f"Download failed: {e}")
        raise SystemExit(1)


@session_dl.command()
@click.option(
    "--output-dir",
    "-o",
    default=Path.home() / "Downloads",
    help="Output directory where quiz markdown file will be saved.",
)
@click.option(
    "--sep",
    is_flag=True,
    show_default=True,
    default=False,
    help="Write in seperate markdown files.",
)
def quiz(output_dir: Union[Path, str], sep: bool):
    """Download quizzes as markdown files."""
    try:
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        download_quiz(output_dir, sep)
    except Exception as e:
        logging.error(f"Quiz download failed: {e}")
        raise SystemExit(1)


if __name__ == "__main__":
    session_dl()
