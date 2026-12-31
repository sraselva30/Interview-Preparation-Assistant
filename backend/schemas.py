from typing import Literal, Optional
from pydantic import BaseModel, Field

AllowedTopic = Literal["Java", "Python", "SQL", "HTML", "AI and Machine Learning"]
AllowedDifficulty = Literal["Easy", "Medium", "Hard"]
QuestionType = Literal["theory", "coding"]


class SignupRequest(BaseModel):
    """Input payload for creating a new user account."""

    name: str = Field(min_length=2, max_length=80)
    email: str = Field(min_length=5, max_length=120)
    password: str = Field(min_length=6, max_length=128)


class LoginRequest(BaseModel):
    """Input payload for logging in."""

    email: str = Field(min_length=5, max_length=120)
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    """Safe user profile returned to the frontend (never includes password_hash)."""

    id: int
    name: str
    email: str


class CreateSessionRequest(BaseModel):
    """Input payload when a student starts a new interview session."""

    topic: AllowedTopic
    difficulty: AllowedDifficulty
    num_questions: int = Field(ge=1, le=10, description="Number of questions (1 to 10)")


class GeneratedQuestion(BaseModel):
    """Single question returned by the LLM and validated before saving."""

    question_type: QuestionType
    sub_concept: str = Field(min_length=2, description="Short 2-4 word sub-concept tag")
    question_text: str = Field(min_length=10)


class GeneratedQuestionList(BaseModel):
    """Structured JSON wrapper expected from the LLM when generating questions."""

    questions: list[GeneratedQuestion] = Field(min_length=1)


class EvaluationOut(BaseModel):
    """Feedback returned only after a question is submitted or skipped."""

    user_answer: str
    is_skipped: bool
    score: int
    what_was_correct: list[str]
    what_was_missing: list[str]
    model_answer: str
    explanation: str
    improvement_tips: list[str]


class QuestionOut(BaseModel):
    """Question data sent to the frontend (evaluation is None until submitted/skipped)."""

    id: int
    question_order: int
    question_type: QuestionType
    sub_concept: str = ""
    question_text: str
    is_answered: bool = False
    is_skipped: bool = False
    evaluation: Optional[EvaluationOut] = None


class ExtractSkillsRequest(BaseModel):
    """Input payload for extracting skills from a pasted job description."""

    job_description: str = ""


class ExtractedSkillsOut(BaseModel):
    """Structured JSON returned by the LLM when extracting job skills."""

    job_title: str = Field(min_length=2, max_length=120)
    skills: list[str] = Field(min_length=1, max_length=15)


class CreateJDSessionRequest(BaseModel):
    """Input payload to start a 10-question test from extracted JD skills."""

    job_title: str = Field(min_length=2, max_length=120)
    skills: list[str] = Field(min_length=1, max_length=15)
    difficulty: AllowedDifficulty
    num_questions: int = Field(default=10, ge=1, le=10)


class SessionOut(BaseModel):
    """Session details and its questions."""

    id: int
    topic: str
    job_title: str = ""
    difficulty: str
    num_questions: int
    max_score: int
    status: str
    created_at: str
    questions: list[QuestionOut]


class SubmitAnswerRequest(BaseModel):
    """Payload when a student submits an answer or skips a question."""

    user_answer: str = ""
    skip: bool = False


class SaveAnswerOut(BaseModel):
    """Minimal confirmation returned when saving an answer (no score or model answer)."""

    question_id: int
    saved: bool
    is_skipped: bool


class EvaluateBatchRequest(BaseModel):
    """Request to evaluate the next small batch of unevaluated questions."""

    batch_size: int = Field(default=3, ge=1, le=4)


class EvaluateBatchOut(BaseModel):
    """Progress returned after evaluating a batch."""

    evaluated_count: int
    remaining_count: int
    total_questions: int


class BatchQuestionEvaluation(BaseModel):
    """Single question evaluation inside a batch JSON response from the LLM."""

    question_id: int
    score: int = Field(ge=0, le=10)
    what_was_correct: list[str]
    what_was_missing: list[str]
    model_answer: str = Field(min_length=5)
    explanation: str = Field(min_length=5)
    improvement_tips: list[str]


class BatchEvaluationResponse(BaseModel):
    """Structured JSON wrapper for batch evaluation from the LLM."""

    evaluations: list[BatchQuestionEvaluation] = Field(min_length=1)


class GeneratedEvaluation(BaseModel):
    """Structured JSON evaluation expected from the LLM."""

    score: int = Field(ge=0, le=10)
    what_was_correct: list[str]
    what_was_missing: list[str]
    model_answer: str = Field(min_length=5)
    explanation: str = Field(min_length=5)
    improvement_tips: list[str]


class QuestionSummaryItem(BaseModel):
    """Per-question breakdown shown on the session summary."""

    question_id: int
    question_order: int
    question_type: QuestionType
    sub_concept: str = ""
    question_text: str
    user_answer: str
    is_skipped: bool
    score: int
    what_was_correct: list[str]
    what_was_missing: list[str]
    model_answer: str
    explanation: str
    improvement_tips: list[str]


class SessionSummaryOut(BaseModel):
    """Final summary for a completed interview session."""

    session_id: int
    topic: str
    difficulty: str
    num_questions: int
    total_score: float
    max_score: int
    percentage: float
    weak_areas: list[str]
    weak_sub_concepts: list[str] = []
    questions: list[QuestionSummaryItem]
    status: str


class SessionListItem(BaseModel):
    """Compact session row for the history list."""

    id: int
    topic: str
    job_title: str = ""
    difficulty: str
    num_questions: int
    total_score: Optional[float] = None
    max_score: int
    status: str
    created_at: str
    completed_at: Optional[str] = None


class TopicStat(BaseModel):
    """Aggregated performance for a single topic."""

    topic: str
    sessions_count: int
    average_percentage: float


class WeakSubConceptStat(BaseModel):
    """A sub-concept where the student scored below 6/10."""

    sub_concept: str
    topic: str
    lowest_score: int
    occurrences: int


class PracticeWeakRequest(BaseModel):
    """Optional session_id to focus on weak sub-concepts from one test or all history."""

    session_id: Optional[int] = None


class DashboardStatsOut(BaseModel):
    """Overall practice statistics for the dashboard."""

    total_sessions: int
    completed_sessions: int
    average_percentage: float
    topic_stats: list[TopicStat]
    recent_weak_areas: list[str]
    weak_sub_concepts: list[WeakSubConceptStat] = []
