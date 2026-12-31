import json
from fastapi import APIRouter, HTTPException

from backend.database import db_session
from backend.llm_service import evaluate_answer
from backend.schemas import (
    EvaluationOut,
    QuestionSummaryItem,
    SessionSummaryOut,
    SubmitAnswerRequest,
)

router = APIRouter(prefix="/api/sessions", tags=["evaluation"])


@router.post("/{session_id}/questions/{question_id}/answer", response_model=EvaluationOut)
def submit_answer(
    session_id: int,
    question_id: int,
    payload: SubmitAnswerRequest,
) -> EvaluationOut:
    """Evaluate a student's answer (or skip) by AI review only, save to SQLite, and return feedback."""
    cleaned_answer = payload.user_answer.strip()
    if not payload.skip and not cleaned_answer:
        raise HTTPException(
            status_code=400,
            detail="Please enter an answer before submitting, or click Skip.",
        )

    with db_session() as conn:
        session_row = conn.execute(
            "SELECT id, topic, difficulty FROM sessions WHERE id = ?",
            (session_id,),
        ).fetchone()
        if session_row is None:
            raise HTTPException(status_code=404, detail="Session not found.")

        question_row = conn.execute(
            "SELECT id, question_type, question_text FROM questions WHERE id = ? AND session_id = ?",
            (question_id, session_id),
        ).fetchone()
        if question_row is None:
            raise HTTPException(status_code=404, detail="Question not found in this session.")

        existing = conn.execute(
            "SELECT id FROM answers WHERE question_id = ?",
            (question_id,),
        ).fetchone()
        if existing is not None:
            raise HTTPException(
                status_code=409,
                detail="This question has already been answered or skipped.",
            )

    evaluation = evaluate_answer(
        topic=session_row["topic"],
        difficulty=session_row["difficulty"],
        question_type=question_row["question_type"],
        question_text=question_row["question_text"],
        user_answer="" if payload.skip else cleaned_answer,
        is_skipped=payload.skip,
    )

    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO answers (
                question_id, session_id, user_answer, is_skipped, score,
                what_was_correct, what_was_missing, model_answer, explanation, improvement_tips
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                question_id,
                session_id,
                "" if payload.skip else cleaned_answer,
                1 if payload.skip else 0,
                evaluation.score,
                json.dumps(evaluation.what_was_correct),
                json.dumps(evaluation.what_was_missing),
                evaluation.model_answer,
                evaluation.explanation,
                json.dumps(evaluation.improvement_tips),
            ),
        )

    return EvaluationOut(
        user_answer="" if payload.skip else cleaned_answer,
        is_skipped=payload.skip,
        score=evaluation.score,
        what_was_correct=evaluation.what_was_correct,
        what_was_missing=evaluation.what_was_missing,
        model_answer=evaluation.model_answer,
        explanation=evaluation.explanation,
        improvement_tips=evaluation.improvement_tips,
    )


@router.get("/{session_id}/summary", response_model=SessionSummaryOut)
def get_session_summary(session_id: int) -> SessionSummaryOut:
    """Compute total score and weak areas, mark session completed, and return summary."""
    with db_session() as conn:
        session_row = conn.execute(
            "SELECT id, topic, difficulty, num_questions, max_score, status FROM sessions WHERE id = ?",
            (session_id,),
        ).fetchone()
        if session_row is None:
            raise HTTPException(status_code=404, detail="Session not found.")

        rows = conn.execute(
            """
            SELECT
                q.id AS question_id,
                q.question_order,
                q.question_type,
                q.question_text,
                a.is_skipped,
                a.score,
                a.what_was_missing
            FROM questions q
            LEFT JOIN answers a ON a.question_id = q.id
            WHERE q.session_id = ?
            ORDER BY q.question_order ASC
            """,
            (session_id,),
        ).fetchall()

        if any(row["score"] is None for row in rows):
            raise HTTPException(
                status_code=400,
                detail="Please answer or skip all questions before viewing the summary.",
            )

        total_score = float(sum(row["score"] for row in rows))
        max_score = session_row["max_score"]
        percentage = round((total_score / max_score) * 100, 1) if max_score > 0 else 0.0

        weak_areas: list[str] = []
        question_items: list[QuestionSummaryItem] = []

        for row in rows:
            missing = json.loads(row["what_was_missing"])
            is_skipped = bool(row["is_skipped"])
            question_items.append(
                QuestionSummaryItem(
                    question_id=row["question_id"],
                    question_order=row["question_order"],
                    question_type=row["question_type"],
                    question_text=row["question_text"],
                    is_skipped=is_skipped,
                    score=row["score"],
                    what_was_missing=missing,
                )
            )
            if is_skipped or row["score"] < 7:
                for item in missing[:2]:
                    if item not in weak_areas:
                        weak_areas.append(item)

        if not weak_areas and percentage < 100:
            weak_areas.append("Minor details and edge cases — review the feedback tips.")

        conn.execute(
            """
            UPDATE sessions
            SET total_score = ?, weak_areas = ?, status = 'completed', completed_at = datetime('now')
            WHERE id = ?
            """,
            (total_score, json.dumps(weak_areas), session_id),
        )

    return SessionSummaryOut(
        session_id=session_id,
        topic=session_row["topic"],
        difficulty=session_row["difficulty"],
        num_questions=session_row["num_questions"],
        total_score=total_score,
        max_score=max_score,
        percentage=percentage,
        weak_areas=weak_areas,
        questions=question_items,
        status="completed",
    )
