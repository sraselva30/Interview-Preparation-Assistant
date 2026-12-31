import json
from fastapi import APIRouter, HTTPException, status

from backend.database import db_session
from backend.llm_service import generate_questions
from backend.schemas import (
    CreateSessionRequest,
    DashboardStatsOut,
    EvaluationOut,
    QuestionOut,
    SessionListItem,
    SessionOut,
    TopicStat,
)

router = APIRouter(prefix="/api/sessions", tags=["sessions"])
dashboard_router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("", response_model=list[SessionListItem])
def list_sessions() -> list[SessionListItem]:
    """Return all past interview sessions ordered from newest to oldest."""
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT id, topic, difficulty, num_questions, total_score, max_score, status, created_at, completed_at
            FROM sessions
            ORDER BY id DESC
            """
        ).fetchall()

    return [
        SessionListItem(
            id=row["id"],
            topic=row["topic"],
            difficulty=row["difficulty"],
            num_questions=row["num_questions"],
            total_score=row["total_score"],
            max_score=row["max_score"],
            status=row["status"],
            created_at=row["created_at"],
            completed_at=row["completed_at"],
        )
        for row in rows
    ]


@router.post("", response_model=SessionOut, status_code=status.HTTP_201_CREATED)
def create_session(payload: CreateSessionRequest) -> SessionOut:
    """Generate interview questions via AI, save session + questions to SQLite, and return them."""
    generated = generate_questions(
        topic=payload.topic,
        difficulty=payload.difficulty,
        num_questions=payload.num_questions,
    )

    max_score = payload.num_questions * 10

    with db_session() as conn:
        cursor = conn.execute(
            """
            INSERT INTO sessions (topic, difficulty, num_questions, max_score, status)
            VALUES (?, ?, ?, ?, 'in_progress')
            """,
            (payload.topic, payload.difficulty, payload.num_questions, max_score),
        )
        session_id = cursor.lastrowid

        questions_out: list[QuestionOut] = []
        for index, q in enumerate(generated, start=1):
            q_cursor = conn.execute(
                """
                INSERT INTO questions (session_id, question_order, question_type, question_text)
                VALUES (?, ?, ?, ?)
                """,
                (session_id, index, q.question_type, q.question_text),
            )
            questions_out.append(
                QuestionOut(
                    id=q_cursor.lastrowid,
                    question_order=index,
                    question_type=q.question_type,
                    question_text=q.question_text,
                    is_answered=False,
                    is_skipped=False,
                    evaluation=None,
                )
            )

        session_row = conn.execute(
            "SELECT id, topic, difficulty, num_questions, max_score, status, created_at FROM sessions WHERE id = ?",
            (session_id,),
        ).fetchone()

    return SessionOut(
        id=session_row["id"],
        topic=session_row["topic"],
        difficulty=session_row["difficulty"],
        num_questions=session_row["num_questions"],
        max_score=session_row["max_score"],
        status=session_row["status"],
        created_at=session_row["created_at"],
        questions=questions_out,
    )


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(session_id: int) -> None:
    """Delete a saved interview session and its questions/answers."""
    with db_session() as conn:
        cursor = conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Session not found.")


@dashboard_router.get("/stats", response_model=DashboardStatsOut)
def get_dashboard_stats() -> DashboardStatsOut:
    """Compute overall practice statistics, per-topic averages, and recent weak areas."""
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT topic, total_score, max_score, weak_areas, status
            FROM sessions
            ORDER BY id DESC
            """
        ).fetchall()

    total_sessions = len(rows)
    completed_rows = [r for r in rows if r["status"] == "completed" and r["total_score"] is not None]
    completed_sessions = len(completed_rows)

    percentages = [
        (r["total_score"] / r["max_score"]) * 100
        for r in completed_rows
        if r["max_score"] > 0
    ]
    average_percentage = round(sum(percentages) / len(percentages), 1) if percentages else 0.0

    topic_buckets: dict[str, list[float]] = {}
    for r in completed_rows:
        if r["max_score"] > 0:
            pct = (r["total_score"] / r["max_score"]) * 100
            topic_buckets.setdefault(r["topic"], []).append(pct)

    topic_stats = [
        TopicStat(
            topic=topic,
            sessions_count=len(scores),
            average_percentage=round(sum(scores) / len(scores), 1),
        )
        for topic, scores in sorted(topic_buckets.items())
    ]

    recent_weak_areas: list[str] = []
    for r in completed_rows[:5]:
        if r["weak_areas"]:
            for area in json.loads(r["weak_areas"]):
                if area not in recent_weak_areas:
                    recent_weak_areas.append(area)

    return DashboardStatsOut(
        total_sessions=total_sessions,
        completed_sessions=completed_sessions,
        average_percentage=average_percentage,
        topic_stats=topic_stats,
        recent_weak_areas=recent_weak_areas[:6],
    )


@router.get("/{session_id}", response_model=SessionOut)
def get_session(session_id: int) -> SessionOut:
    """Fetch a session and its questions. Model answers stay hidden until submitted or skipped."""
    with db_session() as conn:
        session_row = conn.execute(
            "SELECT id, topic, difficulty, num_questions, max_score, status, created_at FROM sessions WHERE id = ?",
            (session_id,),
        ).fetchone()

        if session_row is None:
            raise HTTPException(status_code=404, detail="Session not found.")

        rows = conn.execute(
            """
            SELECT
                q.id,
                q.question_order,
                q.question_type,
                q.question_text,
                a.user_answer,
                a.is_skipped,
                a.is_evaluated,
                a.score,
                a.what_was_correct,
                a.what_was_missing,
                a.model_answer,
                a.explanation,
                a.improvement_tips
            FROM questions q
            LEFT JOIN answers a ON a.question_id = q.id
            WHERE q.session_id = ?
            ORDER BY q.question_order ASC
            """,
            (session_id,),
        ).fetchall()

    is_completed = session_row["status"] == "completed"
    questions_out: list[QuestionOut] = []
    for row in rows:
        has_saved_answer = row["is_skipped"] is not None
        # Never send model answers or evaluation details before the session is finished
        evaluation = None
        if is_completed and bool(row["is_evaluated"]):
            evaluation = EvaluationOut(
                user_answer=row["user_answer"],
                is_skipped=bool(row["is_skipped"]),
                score=row["score"],
                what_was_correct=json.loads(row["what_was_correct"]),
                what_was_missing=json.loads(row["what_was_missing"]),
                model_answer=row["model_answer"],
                explanation=row["explanation"],
                improvement_tips=json.loads(row["improvement_tips"]),
            )

        questions_out.append(
            QuestionOut(
                id=row["id"],
                question_order=row["question_order"],
                question_type=row["question_type"],
                question_text=row["question_text"],
                is_answered=has_saved_answer and not bool(row["is_skipped"]),
                is_skipped=has_saved_answer and bool(row["is_skipped"]),
                evaluation=evaluation,
            )
        )

    return SessionOut(
        id=session_row["id"],
        topic=session_row["topic"],
        difficulty=session_row["difficulty"],
        num_questions=session_row["num_questions"],
        max_score=session_row["max_score"],
        status=session_row["status"],
        created_at=session_row["created_at"],
        questions=questions_out,
    )


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(session_id: int) -> None:
    """Delete a saved interview session and its questions/answers."""
    with db_session() as conn:
        cursor = conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Session not found.")


@dashboard_router.get("/stats", response_model=DashboardStatsOut)
def get_dashboard_stats() -> DashboardStatsOut:
    """Compute overall practice statistics, per-topic averages, and recent weak areas."""
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT topic, total_score, max_score, weak_areas, status
            FROM sessions
            ORDER BY id DESC
            """
        ).fetchall()

    total_sessions = len(rows)
    completed_rows = [r for r in rows if r["status"] == "completed" and r["total_score"] is not None]
    completed_sessions = len(completed_rows)

    percentages = [
        (r["total_score"] / r["max_score"]) * 100
        for r in completed_rows
        if r["max_score"] > 0
    ]
    average_percentage = round(sum(percentages) / len(percentages), 1) if percentages else 0.0

    topic_buckets: dict[str, list[float]] = {}
    for r in completed_rows:
        if r["max_score"] > 0:
            pct = (r["total_score"] / r["max_score"]) * 100
            topic_buckets.setdefault(r["topic"], []).append(pct)

    topic_stats = [
        TopicStat(
            topic=topic,
            sessions_count=len(scores),
            average_percentage=round(sum(scores) / len(scores), 1),
        )
        for topic, scores in sorted(topic_buckets.items())
    ]

    recent_weak_areas: list[str] = []
    for r in completed_rows[:5]:
        if r["weak_areas"]:
            for area in json.loads(r["weak_areas"]):
                if area not in recent_weak_areas:
                    recent_weak_areas.append(area)

    return DashboardStatsOut(
        total_sessions=total_sessions,
        completed_sessions=completed_sessions,
        average_percentage=average_percentage,
        topic_stats=topic_stats,
        recent_weak_areas=recent_weak_areas[:6],
    )
