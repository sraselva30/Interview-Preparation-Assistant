import json
from fastapi import APIRouter, Depends, HTTPException

from backend.database import db_session
from backend.llm_service import evaluate_questions_batch
from backend.routers.auth import get_current_user
from backend.schemas import (
    EvaluateBatchOut,
    EvaluateBatchRequest,
    QuestionSummaryItem,
    SaveAnswerOut,
    SessionSummaryOut,
    SubmitAnswerRequest,
    UserOut,
)

router = APIRouter(prefix="/api/sessions", tags=["evaluation"])


@router.post("/{session_id}/questions/{question_id}/answer", response_model=SaveAnswerOut)
def save_answer(
    session_id: int,
    question_id: int,
    payload: SubmitAnswerRequest,
    current_user: UserOut = Depends(get_current_user),
) -> SaveAnswerOut:
    """Save the student's answer (or mark skipped) in SQLite without evaluating yet."""
    cleaned_answer = payload.user_answer.strip()
    is_skipped = payload.skip or not cleaned_answer
    saved_text = "" if is_skipped else cleaned_answer

    with db_session() as conn:
        session_row = conn.execute(
            "SELECT id FROM sessions WHERE id = ? AND user_id = ?",
            (session_id, current_user.id),
        ).fetchone()
        if session_row is None:
            raise HTTPException(status_code=404, detail="Session not found.")

        question_row = conn.execute(
            "SELECT id FROM questions WHERE id = ? AND session_id = ?",
            (question_id, session_id),
        ).fetchone()
        if question_row is None:
            raise HTTPException(status_code=404, detail="Question not found in this session.")

        conn.execute(
            """
            INSERT INTO answers (
                question_id, session_id, user_answer, is_skipped, score,
                what_was_correct, what_was_missing, model_answer, explanation,
                improvement_tips, is_evaluated
            )
            VALUES (?, ?, ?, ?, 0, '[]', '[]', '', '', '[]', 0)
            ON CONFLICT(question_id) DO UPDATE SET
                user_answer = excluded.user_answer,
                is_skipped = excluded.is_skipped,
                score = 0,
                is_evaluated = 0
            """,
            (question_id, session_id, saved_text, 1 if is_skipped else 0),
        )

    return SaveAnswerOut(
        question_id=question_id,
        saved=True,
        is_skipped=is_skipped,
    )


@router.post("/{session_id}/evaluate-batch", response_model=EvaluateBatchOut)
def evaluate_batch(
    session_id: int,
    payload: EvaluateBatchRequest,
    current_user: UserOut = Depends(get_current_user),
) -> EvaluateBatchOut:
    """Evaluate the next batch (3-4) of unevaluated questions and save results to SQLite."""
    with db_session() as conn:
        session_row = conn.execute(
            "SELECT id, topic, difficulty, num_questions FROM sessions WHERE id = ? AND user_id = ?",
            (session_id, current_user.id),
        ).fetchone()
        if session_row is None:
            raise HTTPException(status_code=404, detail="Session not found.")

        # Ensure any unanswered question is recorded as skipped (score 0)
        unanswered = conn.execute(
            """
            SELECT q.id
            FROM questions q
            LEFT JOIN answers a ON a.question_id = q.id
            WHERE q.session_id = ? AND a.id IS NULL
            """,
            (session_id,),
        ).fetchall()
        for row in unanswered:
            conn.execute(
                """
                INSERT INTO answers (
                    question_id, session_id, user_answer, is_skipped, score,
                    what_was_correct, what_was_missing, model_answer, explanation,
                    improvement_tips, is_evaluated
                )
                VALUES (?, ?, '', 1, 0, '[]', '[]', '', '', '[]', 0)
                """,
                (row["id"], session_id),
            )

        pending_rows = conn.execute(
            """
            SELECT
                q.id AS question_id,
                q.question_type,
                q.question_text,
                a.user_answer,
                a.is_skipped
            FROM questions q
            JOIN answers a ON a.question_id = q.id
            WHERE q.session_id = ? AND a.is_evaluated = 0
            ORDER BY q.question_order ASC
            """,
            (session_id,),
        ).fetchall()

    total_questions = session_row["num_questions"]
    if not pending_rows:
        return EvaluateBatchOut(
            evaluated_count=0,
            remaining_count=0,
            total_questions=total_questions,
        )

    batch = [dict(r) for r in pending_rows[: payload.batch_size]]
    evaluations = evaluate_questions_batch(
        topic=session_row["topic"],
        difficulty=session_row["difficulty"],
        items=batch,
    )

    with db_session() as conn:
        for qid, ev in evaluations.items():
            conn.execute(
                """
                UPDATE answers
                SET score = ?,
                    what_was_correct = ?,
                    what_was_missing = ?,
                    model_answer = ?,
                    explanation = ?,
                    improvement_tips = ?,
                    is_evaluated = 1
                WHERE question_id = ? AND session_id = ?
                """,
                (
                    ev.score,
                    json.dumps(ev.what_was_correct),
                    json.dumps(ev.what_was_missing),
                    ev.model_answer,
                    ev.explanation,
                    json.dumps(ev.improvement_tips),
                    qid,
                    session_id,
                ),
            )

    remaining = max(0, len(pending_rows) - len(batch))
    return EvaluateBatchOut(
        evaluated_count=len(batch),
        remaining_count=remaining,
        total_questions=total_questions,
    )


@router.get("/{session_id}/summary", response_model=SessionSummaryOut)
def get_session_summary(
    session_id: int,
    current_user: UserOut = Depends(get_current_user),
) -> SessionSummaryOut:
    """Compute total score and weak areas, mark session completed, and return full breakdown."""
    with db_session() as conn:
        session_row = conn.execute(
            "SELECT id, topic, difficulty, num_questions, max_score, status FROM sessions WHERE id = ? AND user_id = ?",
            (session_id, current_user.id),
        ).fetchone()
        if session_row is None:
            raise HTTPException(status_code=404, detail="Session not found.")

        rows = conn.execute(
            """
            SELECT
                q.id AS question_id,
                q.question_order,
                q.question_type,
                q.sub_concept,
                q.question_text,
                a.user_answer,
                a.is_skipped,
                a.score,
                a.what_was_correct,
                a.what_was_missing,
                a.model_answer,
                a.explanation,
                a.improvement_tips,
                a.is_evaluated
            FROM questions q
            LEFT JOIN answers a ON a.question_id = q.id
            WHERE q.session_id = ?
            ORDER BY q.question_order ASC
            """,
            (session_id,),
        ).fetchall()

        if any(row["is_evaluated"] != 1 for row in rows):
            raise HTTPException(
                status_code=400,
                detail="Please finish evaluating all questions before viewing the summary.",
            )

        total_score = float(sum(row["score"] for row in rows))
        max_score = session_row["max_score"]
        percentage = round((total_score / max_score) * 100, 1) if max_score > 0 else 0.0

        weak_areas: list[str] = []
        weak_sub_pairs: list[tuple[int, str]] = []
        question_items: list[QuestionSummaryItem] = []

        for row in rows:
            correct = json.loads(row["what_was_correct"])
            missing = json.loads(row["what_was_missing"])
            tips = json.loads(row["improvement_tips"])
            is_skipped = bool(row["is_skipped"])

            question_items.append(
                QuestionSummaryItem(
                    question_id=row["question_id"],
                    question_order=row["question_order"],
                    question_type=row["question_type"],
                    sub_concept=row["sub_concept"],
                    question_text=row["question_text"],
                    user_answer=row["user_answer"],
                    is_skipped=is_skipped,
                    score=row["score"],
                    what_was_correct=correct,
                    what_was_missing=missing,
                    model_answer=row["model_answer"],
                    explanation=row["explanation"],
                    improvement_tips=tips,
                )
            )
            if row["score"] < 6 and row["sub_concept"]:
                weak_sub_pairs.append((row["score"], row["sub_concept"]))
            if is_skipped or row["score"] < 7:
                for item in missing[:2]:
                    if item not in weak_areas:
                        weak_areas.append(item)

        weak_sub_concepts: list[str] = []
        for _, sc in sorted(weak_sub_pairs, key=lambda x: x[0]):
            if sc not in weak_sub_concepts:
                weak_sub_concepts.append(sc)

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
        weak_sub_concepts=weak_sub_concepts,
        questions=question_items,
        status="completed",
    )
