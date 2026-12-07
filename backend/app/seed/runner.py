from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.config import get_settings
from app.seed.demo_data import (
    BACKGROUND_EMAIL_DOMAIN,
    DEFAULT_SEED,
    DEFAULT_USERS,
    DEMO_PASSWORD,
    PERSONAS,
)
from app.seed.generator import (
    UserPlan,
    build_background_plans,
    build_catalog,
    build_persona_plans,
)

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from sqlalchemy.orm import Session

# Лимит psycopg - 65535 параметров на запрос; строка занимает до 9
INSERT_CHUNK = 2000


def _chunks(rows: Sequence[Any]) -> Iterator[Sequence[Any]]:
    for start in range(0, len(rows), INSERT_CHUNK):
        yield rows[start : start + INSERT_CHUNK]


def _upsert(session: Session, model: type, rows: list[dict[str, Any]]) -> None:
    for chunk in _chunks(rows):
        statement = pg_insert(model).values(chunk)
        session.execute(
            statement.on_conflict_do_update(
                index_elements=[model.id],
                set_={key: statement.excluded[key] for key in chunk[0] if key != "id"},
            )
        )


def _insert_missing(session: Session, model: type, rows: list[dict[str, Any]]) -> int:
    inserted = 0
    for chunk in _chunks(rows):
        # rowcount у многострочной вставки через Session равен -1, поэтому считаем RETURNING
        statement = (
            pg_insert(model)
            .values(chunk)
            .on_conflict_do_nothing()
            .returning(*model.__table__.primary_key.columns)
        )
        inserted += len(session.execute(statement).all())
    return inserted


def _seed_content(session: Session, data: dict[str, Any]) -> None:
    from app.models import Course, Exercise, Lesson, Topic

    # порядок задан внешними ключами
    for model, key in (
        (Topic, "topics"),
        (Course, "courses"),
        (Lesson, "lessons"),
        (Exercise, "exercises"),
    ):
        _upsert(session, model, data[key])


def _is_seed_account(expected_name: str, name: str, password_hash: str) -> bool:
    """Маркер seed-аккаунта: имя и пароль совпадают, иначе под этим email живёт чужой аккаунт."""
    from app.security import verify_password

    if name != expected_name:
        return False
    try:
        return verify_password(DEMO_PASSWORD, password_hash)
    except Exception:
        return False


def _locked_personas(session: Session, emails: list[str]) -> list[Any]:
    from app.models import User

    return list(
        session.execute(
            select(User.id, User.email, User.name, User.password_hash)
            .where(User.email.in_(emails))
            .with_for_update()
        )
    )


def _claim_personas(session: Session, plans: list[UserPlan], password_hash: str) -> dict[str, int]:
    """Создаёт отсутствующие персоны и возвращает id только тех, кто прошёл проверку маркера."""
    from app.models import User

    session.execute(
        pg_insert(User)
        .values(
            [
                {
                    "email": plan.email,
                    "name": plan.name,
                    "password_hash": password_hash,
                    "created_at": plan.created_at,
                }
                for plan in plans
            ]
        )
        .on_conflict_do_nothing(index_elements=[User.email])
    )
    names = {plan.email: plan.name for plan in plans}
    return {
        email: user_id
        for user_id, email, name, stored_hash in _locked_personas(session, list(names))
        if _is_seed_account(names[email], name, stored_hash)
    }


def _store_activity(session: Session, plans: list[UserPlan], ids: dict[str, int]) -> dict[str, int]:
    from app.models import CourseProgress, LessonCompletion, Purchase, QuizAttempt

    inserted = {}
    for key, attribute, model in (
        ("purchases", "purchases", Purchase),
        ("progress", "progress", CourseProgress),
        ("completions", "completions", LessonCompletion),
        ("quiz_attempts", "attempts", QuizAttempt),
    ):
        rows = [
            {"user_id": ids[plan.email], **row}
            for plan in plans
            for row in getattr(plan.activity, attribute)
        ]
        inserted[key] = _insert_missing(session, model, rows)
    return inserted


def _seed_personas(
    session: Session, plans: list[UserPlan], password_hash: str
) -> tuple[dict[str, int], int]:
    from app.models import QuizAttempt

    ids = _claim_personas(session, plans, password_hash)
    # у попыток нет естественного ключа: курс с уже сохранёнными попытками не дублируем
    attempted = {
        (user_id, course_id)
        for user_id, course_id in session.execute(
            select(QuizAttempt.user_id, QuizAttempt.course_id)
            .where(QuizAttempt.user_id.in_(list(ids.values())))
            .distinct()
        )
    }
    claimed = [
        replace(
            plan,
            activity=replace(
                plan.activity,
                attempts=[
                    attempt
                    for attempt in plan.activity.attempts
                    if (ids[plan.email], attempt["course_id"]) not in attempted
                ],
            ),
        )
        for plan in plans
        if plan.email in ids
    ]
    return _store_activity(session, claimed, ids), len(claimed)


def _seed_background(
    session: Session, plans: list[UserPlan], password_hash: str
) -> tuple[dict[str, int], int]:
    from app.models import User

    ids: dict[str, int] = {}
    for chunk in _chunks(plans):
        result = session.execute(
            pg_insert(User)
            .values(
                [
                    {
                        "email": plan.email,
                        "name": plan.name,
                        "password_hash": password_hash,
                        "created_at": plan.created_at,
                    }
                    for plan in chunk
                ]
            )
            .on_conflict_do_nothing(index_elements=[User.email])
            .returning(User.id, User.email)
        )
        ids.update({email: user_id for user_id, email in result})
    created = [plan for plan in plans if plan.email in ids]
    return _store_activity(session, created, ids), len(created)


def _reset_mock_users(session: Session) -> int:
    """Удаляет персон (только прошедших маркер) и всех пользователей зарезервированного домена.

    Зависимые строки удаляет БД: все внешние ключи на users объявлены с ON DELETE CASCADE.
    """
    from app.models import User

    names = {persona["email"]: persona["name"] for persona in PERSONAS}
    persona_ids = [
        user_id
        for user_id, email, name, stored_hash in _locked_personas(session, list(names))
        if _is_seed_account(names[email], name, stored_hash)
    ]
    deleted = 0
    for condition in (
        User.id.in_(persona_ids),
        User.email.endswith(f"@{BACKGROUND_EMAIL_DOMAIN}"),
    ):
        result = session.execute(
            delete(User)
            .where(condition)
            .returning(User.id)
            .execution_options(synchronize_session=False)
        )
        deleted += len(result.all())
    return deleted


def _seed_demo(
    session: Session, data: dict[str, Any], *, users: int, reset: bool, rng_seed: int
) -> dict[str, Any]:
    from app.security import hash_password

    now = datetime.now(UTC)
    catalog = build_catalog(data)
    personas = build_persona_plans(catalog, now)
    background = build_background_plans(catalog, users, rng_seed, now)

    summary: dict[str, Any] = {}
    if reset:
        summary["reset"] = {"deleted_users": _reset_mock_users(session)}
    # argon2 медленный, поэтому хеш один на всех: пароль у всех мок-пользователей общий
    password_hash = hash_password(DEMO_PASSWORD)
    persona_rows, seeded = _seed_personas(session, personas, password_hash)
    background_rows, created = _seed_background(session, background, password_hash)
    summary["personas"] = {"seeded": seeded, "skipped": len(personas) - seeded}
    summary["background_users"] = {
        "requested": users,
        "created": created,
        "skipped": users - created,
    }
    summary["inserted"] = {key: persona_rows[key] + background_rows[key] for key in persona_rows}
    return summary


def seed(
    data: dict[str, Any],
    *,
    include_demo: bool,
    users: int = DEFAULT_USERS,
    reset: bool = False,
    rng_seed: int = DEFAULT_SEED,
) -> dict[str, Any]:
    if get_settings().app_env != "dev":
        raise RuntimeError("Seeding is allowed only when APP_ENV=dev")
    if reset and not include_demo:
        raise ValueError("reset requires include_demo")
    if users < 0:
        raise ValueError("users must not be negative")
    from app.db import SessionLocal

    summary: dict[str, Any] = {
        "content_rows": {key: len(rows) for key, rows in data.items()},
        "demo_enabled": include_demo,
    }
    with SessionLocal() as session:
        try:
            _seed_content(session, data)
            if include_demo:
                summary.update(
                    _seed_demo(session, data, users=users, reset=reset, rng_seed=rng_seed)
                )
            session.commit()
        except Exception:
            session.rollback()
            raise
    return summary
