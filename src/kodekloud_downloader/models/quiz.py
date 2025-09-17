import concurrent.futures
import logging
import time
from dataclasses import dataclass
from typing import Dict, List, Optional

import requests

logger = logging.getLogger(__name__)

# Configuration
QUIZ_API_BASE_URL = "https://mcq-backend-main.kodekloud.com/api"
DEFAULT_TIMEOUT = 30
MAX_RETRIES = 3
RETRY_DELAY = 1  # seconds
MAX_WORKERS = 5  # For concurrent requests


@dataclass
class QuizQuestion:
    _id: Dict[str, str]
    type: int
    correctAnswers: List[str]
    code: Dict[str, str]
    question: str
    answers: List[str]
    labels: Optional[List[str]] = None
    documentationLink: Optional[str] = None
    explanation: Optional[str] = None
    topic: Optional[str] = None


@dataclass
class Quiz:
    _id: Dict[str, str]
    questions: Dict[str, str]
    name: Optional[str] = None
    topic: Optional[str] = None
    projectId: Optional[str] = None
    order: Optional[str] = None

    def fetch_questions(self) -> List[QuizQuestion]:
        """
        Fetch all questions for this quiz with error handling and retry logic.
        
        :return: List of quiz questions
        :raises requests.RequestException: For API errors
        """
        if not self.questions:
            logger.warning(f"No questions found for quiz: {self.name or 'Unknown'}")
            return []
        
        quiz_questions = []
        failed_questions = []

        def fetch_question(question_id: str) -> Optional[QuizQuestion]:
            """Fetch a single question with retry logic."""
            for attempt in range(MAX_RETRIES):
                try:
                    params = {"id": question_id}
                    url = f"{QUIZ_API_BASE_URL}/questions/question"
                    
                    response = requests.get(url, params=params, timeout=DEFAULT_TIMEOUT)
                    response.raise_for_status()
                    
                    if question_json := response.json():
                        return QuizQuestion(**question_json)
                    else:
                        logger.warning(f"Empty response for question {question_id}")
                        return None
                        
                except requests.exceptions.Timeout:
                    logger.warning(f"Timeout fetching question {question_id} (attempt {attempt + 1})")
                    if attempt < MAX_RETRIES - 1:
                        time.sleep(RETRY_DELAY * (attempt + 1))
                        continue
                    break
                except requests.exceptions.RequestException as e:
                    logger.warning(f"Error fetching question {question_id} (attempt {attempt + 1}): {e}")
                    if attempt < MAX_RETRIES - 1:
                        time.sleep(RETRY_DELAY * (attempt + 1))
                        continue
                    break
                except Exception as e:
                    logger.error(f"Unexpected error fetching question {question_id}: {e}")
                    break
            
            failed_questions.append(question_id)
            return None

        logger.info(f"Fetching {len(self.questions)} questions for quiz: {self.name or 'Unknown'}")
        
        # Use ThreadPoolExecutor with limited workers to avoid overwhelming the API
        with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            # Submit all tasks
            future_to_question_id = {
                executor.submit(fetch_question, question_id): question_id 
                for question_id in self.questions.values()
            }
            
            # Collect results
            for future in concurrent.futures.as_completed(future_to_question_id):
                question_id = future_to_question_id[future]
                try:
                    result = future.result()
                    if result:
                        quiz_questions.append(result)
                except Exception as e:
                    logger.error(f"Future failed for question {question_id}: {e}")
                    failed_questions.append(question_id)

        if failed_questions:
            logger.warning(f"Failed to fetch {len(failed_questions)} questions: {failed_questions}")
        
        logger.info(f"Successfully fetched {len(quiz_questions)} out of {len(self.questions)} questions")
        return quiz_questions
