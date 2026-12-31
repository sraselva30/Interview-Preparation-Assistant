import json
from fastapi import APIRouter, Depends, HTTPException, status

from backend.database import db_session
from backend.llm_service import extract_job_skills, generate_questions
from backend.routers.auth import get_current_user
from backend.schemas import (
    CreateJDSessionRequest,
    CreateSessionRequest,
    DashboardStatsOut,
    EvaluationOut,
    ExtractedSkillsOut,
    ExtractSkillsRequest,
    PracticeWeakRequest,
    QuestionOut,
    SessionListItem,
    SessionOut,
    TopicStat,
    UserOut,
    WeakSubConceptStat,
)

router = APIRouter(prefix="/api/sessions", tags=["sessions"])
dashboard_router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])

MIN_JD_CHARS = 50
MAX_JD_CHARS = 6000


@router.get("", response_model=list[SessionListItem])
def list_sessions(current_user: UserOut = Depends(get_current_user)) -> list[SessionListItem]:
    """Return all past interview sessions for the logged-in user, newest first."""
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT id, topic, job_title, difficulty, num_questions, total_score, max_score, status, created_at, completed_at
            FROM sessions
            WHERE user_id = ?
            ORDER BY id DESC
            """,
            (current_user.id,),
        ).fetchall()

    return [
        SessionListItem(
            id=row["id"],
            topic=row["topic"],
            job_title=row["job_title"] or "",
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
def create_session(
    payload: CreateSessionRequest,
    current_user: UserOut = Depends(get_current_user),
) -> SessionOut:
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
            INSERT INTO sessions (user_id, topic, difficulty, num_questions, max_score, status)
            VALUES (?, ?, ?, ?, ?, 'in_progress')
            """,
            (current_user.id, payload.topic, payload.difficulty, payload.num_questions, max_score),
        )
        session_id = cursor.lastrowid

        questions_out: list[QuestionOut] = []
        for index, q in enumerate(generated, start=1):
            q_cursor = conn.execute(
                """
                INSERT INTO questions (session_id, question_order, question_type, sub_concept, question_text)
                VALUES (?, ?, ?, ?, ?)
                """,
                (session_id, index, q.question_type, q.sub_concept.strip(), q.question_text),
            )
            questions_out.append(
                QuestionOut(
                    id=q_cursor.lastrowid,
                    question_order=index,
                    question_type=q.question_type,
                    sub_concept=q.sub_concept.strip(),
                    question_text=q.question_text,
                    is_answered=False,
                    is_skipped=False,
                    evaluation=None,
                )
            )

        session_row = conn.execute(
            "SELECT id, topic, job_title, difficulty, num_questions, max_score, status, created_at FROM sessions WHERE id = ?",
            (session_id,),
        ).fetchone()

    return SessionOut(
        id=session_row["id"],
        topic=session_row["topic"],
        job_title=session_row["job_title"] or "",
        difficulty=session_row["difficulty"],
        num_questions=session_row["num_questions"],
        max_score=session_row["max_score"],
        status=session_row["status"],
        created_at=session_row["created_at"],
        questions=questions_out,
    )


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(
    session_id: int,
    current_user: UserOut = Depends(get_current_user),
) -> None:
    """Delete a saved interview session owned by the logged-in user."""
    with db_session() as conn:
        cursor = conn.execute(
            "DELETE FROM sessions WHERE id = ? AND user_id = ?",
            (session_id, current_user.id),
        )
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Session not found.")


@dashboard_router.get("/stats", response_model=DashboardStatsOut)
def get_dashboard_stats(
    current_user: UserOut = Depends(get_current_user),
) -> DashboardStatsOut:
    """Compute overall practice statistics for the logged-in user."""
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT topic, total_score, max_score, weak_areas, status
            FROM sessions
            WHERE user_id = ?
            ORDER BY id DESC
            """,
            (current_user.id,),
        ).fetchall()

        weak_q_rows = conn.execute(
            """
            SELECT q.sub_concept, s.topic, a.score
            FROM answers a
            JOIN questions q ON q.id = a.question_id
            JOIN sessions s ON s.id = a.session_id
            WHERE s.user_id = ? AND a.is_evaluated = 1 AND a.score < 6 AND q.sub_concept != ''
            """,
            (current_user.id,),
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

    weak_map: dict[tuple[str, str], list[int]] = {}
    for w in weak_q_rows:
        key = (w["sub_concept"], w["topic"])
        weak_map.setdefault(key, []).append(w["score"])

    weak_sub_concepts = [
        WeakSubConceptStat(
            sub_concept=sub,
            topic=tpc,
            lowest_score=min(scores),
            occurrences=len(scores),
        )
        for (sub, tpc), scores in sorted(
            weak_map.items(),
            key=lambda item: (min(item[1]), -len(item[1])),
        )
    ][:8]

    return DashboardStatsOut(
        total_sessions=total_sessions,
        completed_sessions=completed_sessions,
        average_percentage=average_percentage,
        topic_stats=topic_stats,
        recent_weak_areas=recent_weak_areas[:6],
        weak_sub_concepts=weak_sub_concepts,
    )


@router.post("/jd/extract-skills", response_model=ExtractedSkillsOut)
def extract_jd_skills(
    payload: ExtractSkillsRequest,
    current_user: UserOut = Depends(get_current_user),
) -> ExtractedSkillsOut:
    """Validate job description length and extract job title + key skills safely."""
    cleaned = payload.job_description.strip()
    if not cleaned:
        raise HTTPException(
            status_code=400,
            detail="Please paste a job description before extracting skills.",
        )
    if len(cleaned) < MIN_JD_CHARS:
        raise HTTPException(
            status_code=400,
            detail=f"Job description is too short ({len(cleaned)} chars). Please paste at least {MIN_JD_CHARS} characters.",
        )
    if len(cleaned) > MAX_JD_CHARS:
        raise HTTPException(
            status_code=400,
            detail=f"Job description is too long ({len(cleaned)} chars). Maximum allowed is {MAX_JD_CHARS} characters.",
        )

    return extract_job_skills(cleaned)


@router.post("/jd", response_model=SessionOut, status_code=status.HTTP_201_CREATED)
def create_jd_session(
    payload: CreateJDSessionRequest,
    current_user: UserOut = Depends(get_current_user),
) -> SessionOut:
    """Generate 10 questions from extracted JD skills, save with job_title, and return the session."""
    cleaned_skills = [s.strip() for s in payload.skills if s.strip()]
    if not cleaned_skills:
        raise HTTPException(
            status_code=400,
            detail="Please keep at least one skill to generate questions.",
        )
    job_title = payload.job_title.strip() or "Target Role"
    num_questions = payload.num_questions

    generated = generate_questions(
        topic="Job Description",
        difficulty=payload.difficulty,
        num_questions=num_questions,
        jd_context=(job_title, cleaned_skills),
    )

    max_score = num_questions * 10
    with db_session() as conn:
        cursor = conn.execute(
            """
            INSERT INTO sessions (user_id, topic, job_title, difficulty, num_questions, max_score, status)
            VALUES (?, 'Job Description', ?, ?, ?, ?, 'in_progress')
            """,
            (current_user.id, job_title, payload.difficulty, num_questions, max_score),
        )
        session_id = cursor.lastrowid

        questions_out: list[QuestionOut] = []
        for index, q in enumerate(generated, start=1):
            q_cursor = conn.execute(
                """
                INSERT INTO questions (session_id, question_order, question_type, sub_concept, question_text)
                VALUES (?, ?, ?, ?, ?)
                """,
                (session_id, index, q.question_type, q.sub_concept.strip(), q.question_text),
            )
            questions_out.append(
                QuestionOut(
                    id=q_cursor.lastrowid,
                    question_order=index,
                    question_type=q.question_type,
                    sub_concept=q.sub_concept.strip(),
                    question_text=q.question_text,
                    is_answered=False,
                    is_skipped=False,
                    evaluation=None,
                )
            )

        session_row = conn.execute(
            "SELECT id, topic, job_title, difficulty, num_questions, max_score, status, created_at FROM sessions WHERE id = ?",
            (session_id,),
        ).fetchone()

    return SessionOut(
        id=session_row["id"],
        topic=session_row["topic"],
        job_title=session_row["job_title"] or "",
        difficulty=session_row["difficulty"],
        num_questions=session_row["num_questions"],
        max_score=session_row["max_score"],
        status=session_row["status"],
        created_at=session_row["created_at"],
        questions=questions_out,
    )


@router.post("/practice-weak", response_model=SessionOut, status_code=status.HTTP_201_CREATED)
def create_weak_topics_session(
    payload: PracticeWeakRequest,
    current_user: UserOut = Depends(get_current_user),
) -> SessionOut:
    """Create a 5-question test focused on sub-concepts where the user scored below 6/10."""
    with db_session() as conn:
        if payload.session_id is not None:
            weak_rows = conn.execute(
                """
                SELECT q.sub_concept, s.topic, a.score
                FROM answers a
                JOIN questions q ON q.id = a.question_id
                JOIN sessions s ON s.id = a.session_id
                WHERE a.session_id = ? AND s.user_id = ? AND a.is_evaluated = 1 AND a.score < 6 AND q.sub_concept != ''
                ORDER BY a.score ASC, a.id DESC
                """,
                (payload.session_id, current_user.id),
            ).fetchall()
        else:
            weak_rows = conn.execute(
                """
                SELECT q.sub_concept, s.topic, a.score
                FROM answers a
                JOIN questions q ON q.id = a.question_id
                JOIN sessions s ON s.id = a.session_id
                WHERE s.user_id = ? AND a.is_evaluated = 1 AND a.score < 6 AND q.sub_concept != ''
                ORDER BY a.score ASC, a.id DESC
                """,
                (current_user.id,),
            ).fetchall()

    if not weak_rows:
        raise HTTPException(
            status_code=400,
            detail="No weak sub-concepts below 6/10 found yet. Complete a test first to unlock weak-topic practice!",
        )

    focus_list: list[str] = []
    topics_seen: list[str] = []
    for row in weak_rows:
        tag = f"{row['topic']}: {row['sub_concept']}"
        if tag not in focus_list:
            focus_list.append(tag)
        if row["topic"] not in topics_seen:
            topics_seen.append(row["topic"])
        if len(focus_list) >= 5:
            break

    session_topic = topics_seen[0] if len(topics_seen) == 1 else "Weak Topics"
    num_questions = 5
    generated = generate_questions(
        topic=session_topic,
        difficulty="Medium",
        num_questions=num_questions,
        focus_sub_concepts=focus_list,
    )

    max_score = num_questions * 10
    with db_session() as conn:
        cursor = conn.execute(
            """
            INSERT INTO sessions (user_id, topic, difficulty, num_questions, max_score, status)
            VALUES (?, ?, 'Medium', ?, ?, 'in_progress')
            """,
            (current_user.id, session_topic, num_questions, max_score),
        )
        session_id = cursor.lastrowid

        questions_out: list[QuestionOut] = []
        for index, q in enumerate(generated, start=1):
            q_cursor = conn.execute(
                """
                INSERT INTO questions (session_id, question_order, question_type, sub_concept, question_text)
                VALUES (?, ?, ?, ?, ?)
                """,
                (session_id, index, q.question_type, q.sub_concept.strip(), q.question_text),
            )
            questions_out.append(
                QuestionOut(
                    id=q_cursor.lastrowid,
                    question_order=index,
                    question_type=q.question_type,
                    sub_concept=q.sub_concept.strip(),
                    question_text=q.question_text,
                    is_answered=False,
                    is_skipped=False,
                    evaluation=None,
                )
            )

        session_row = conn.execute(
            "SELECT id, topic, job_title, difficulty, num_questions, max_score, status, created_at FROM sessions WHERE id = ?",
            (session_id,),
        ).fetchone()

    return SessionOut(
        id=session_row["id"],
        topic=session_row["topic"],
        job_title=session_row["job_title"] or "",
        difficulty=session_row["difficulty"],
        num_questions=session_row["num_questions"],
        max_score=session_row["max_score"],
        status=session_row["status"],
        created_at=session_row["created_at"],
        questions=questions_out,
    )


@router.get("/{session_id}", response_model=SessionOut)
def get_session(
    session_id: int,
    current_user: UserOut = Depends(get_current_user),
) -> SessionOut:
    """Fetch a session belonging to the logged-in user. Model answers stay hidden until finished."""
    with db_session() as conn:
        session_row = conn.execute(
            "SELECT id, topic, job_title, difficulty, num_questions, max_score, status, created_at FROM sessions WHERE id = ? AND user_id = ?",
            (session_id, current_user.id),
        ).fetchone()

        if session_row is None:
            raise HTTPException(status_code=404, detail="Session not found.")

        rows = conn.execute(
            """
            SELECT
                q.id,
                q.question_order,
                q.question_type,
                q.sub_concept,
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
                sub_concept=row["sub_concept"],
                question_text=row["question_text"],
                is_answered=has_saved_answer and not bool(row["is_skipped"]),
                is_skipped=has_saved_answer and bool(row["is_skipped"]),
                evaluation=evaluation,
            )
        )

    return SessionOut(
        id=session_row["id"],
        topic=session_row["topic"],
        job_title=session_row["job_title"] or "",
        difficulty=session_row["difficulty"],
        num_questions=session_row["num_questions"],
        max_score=session_row["max_score"],
        status=session_row["status"],
        created_at=session_row["created_at"],
        questions=questions_out,
    )


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(
    session_id: int,
    current_user: UserOut = Depends(get_current_user),
) -> None:
    """Delete a saved interview session owned by the logged-in user."""
    with db_session() as conn:
        cursor = conn.execute(
            "DELETE FROM sessions WHERE id = ? AND user_id = ?",
            (session_id, current_user.id),
        )
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Session not found.")


@dashboard_router.get("/stats", response_model=DashboardStatsOut)
def get_dashboard_stats(
    current_user: UserOut = Depends(get_current_user),
) -> DashboardStatsOut:
    """Compute overall practice statistics for the logged-in user."""
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT topic, total_score, max_score, weak_areas, status
            FROM sessions
            WHERE user_id = ?
            ORDER BY id DESC
            """,
            (current_user.id,),
        ).fetchall()

        weak_q_rows = conn.execute(
            """
            SELECT q.sub_concept, s.topic, a.score
            FROM answers a
            JOIN questions q ON q.id = a.question_id
            JOIN sessions s ON s.id = a.session_id
            WHERE s.user_id = ? AND a.is_evaluated = 1 AND a.score < 6 AND q.sub_concept != ''
            """,
            (current_user.id,),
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

    weak_map: dict[tuple[str, str], list[int]] = {}
    for w in weak_q_rows:
        key = (w["sub_concept"], w["topic"])
        weak_map.setdefault(key, []).append(w["score"])

    weak_sub_concepts = [
        WeakSubConceptStat(
            sub_concept=sub,
            topic=tpc,
            lowest_score=min(scores),
            occurrences=len(scores),
        )
        for (sub, tpc), scores in sorted(
            weak_map.items(),
            key=lambda item: (min(item[1]), -len(item[1])),
        )
    ][:8]

    return DashboardStatsOut(
        total_sessions=total_sessions,
        completed_sessions=completed_sessions,
        average_percentage=average_percentage,
        topic_stats=topic_stats,
        recent_weak_areas=recent_weak_areas[:6],
        weak_sub_concepts=weak_sub_concepts,
    )
