"""Чистая генерация мок-пользователей и их истории обучения.

Здесь нет обращений к БД: строки строятся из каталога, RNG и момента запуска `now`, а запись в БД
выполняет runner. Правила доступа те же, что в app.access: у платного курса без покупки
доступен только пробный урок (order 1), итоговый тест требует доступа ко всему курсу.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from app.seed.demo_data import (
    BACKGROUND_EMAIL_DOMAIN,
    FEMALE_NAMES,
    HISTORY_DAYS,
    MALE_NAMES,
    PERSONAS,
    SURNAMES,
)

# Совпадает с PASS_THRESHOLD_PERCENT в app.api.progress; тот модуль тянет за собой БД
PASS_THRESHOLD_PERCENT = 70

# Фоновый пользователь с окном короче этого остаётся без истории
MIN_ACTIVITY_WINDOW = timedelta(hours=2)
# Запас до now под открытие следующего урока после последнего завершения
VISIT_RESERVE = timedelta(minutes=10)
ENGAGED_COURSES_WEIGHTS = (12, 18, 24, 20, 13, 8, 5)  # для 0..6 курсов
SAVED_ONLY_CHANCE = 0.12
SAVED_CHANCE = 0.25
COMPLETE_COURSE_CHANCE = 0.35
BUY_CHANCE = 0.6
MAX_PURCHASES = 2
QUIZ_CHANCE = 0.8
STOP_AFTER_PASS_CHANCE = 0.85


@dataclass(frozen=True)
class CourseInfo:
    id: str
    price: int
    popular: bool
    lesson_ids: tuple[str, ...]
    quiz_total: int


@dataclass
class Activity:
    """Строки истории без user_id: его runner подставляет после вставки пользователя."""

    purchases: list[dict[str, Any]] = field(default_factory=list)
    progress: list[dict[str, Any]] = field(default_factory=list)
    completions: list[dict[str, Any]] = field(default_factory=list)
    attempts: list[dict[str, Any]] = field(default_factory=list)

    def extend(self, other: Activity) -> None:
        self.purchases += other.purchases
        self.progress += other.progress
        self.completions += other.completions
        self.attempts += other.attempts


@dataclass(frozen=True)
class UserPlan:
    email: str
    name: str
    created_at: datetime
    activity: Activity


def build_catalog(data: dict[str, Any]) -> dict[str, CourseInfo]:
    lessons: dict[str, list[tuple[int, str]]] = {}
    for lesson in data["lessons"]:
        lessons.setdefault(lesson["course_id"], []).append((lesson["order"], lesson["id"]))
    quiz_totals: dict[str, int] = {}
    for exercise in data["exercises"]:
        if exercise["kind"] == "quiz":
            quiz_totals[exercise["course_id"]] = quiz_totals.get(exercise["course_id"], 0) + 1
    return {
        course["id"]: CourseInfo(
            id=course["id"],
            price=course["price"],
            popular=course["popular"],
            lesson_ids=tuple(lesson_id for _, lesson_id in sorted(lessons[course["id"]])),
            quiz_total=quiz_totals.get(course["id"], 0),
        )
        for course in data["courses"]
        if course["id"] in lessons
    }


def is_passed(score: int, total: int) -> bool:
    return score * 100 >= total * PASS_THRESHOLD_PERCENT


def _journey_rows(
    course: CourseInfo,
    *,
    completed_at: list[datetime],
    started_at: datetime | None,
    purchased_at: datetime | None,
    saved: bool,
    attempts: list[tuple[int, datetime]],
    visit_delay: timedelta,
) -> Activity:
    """Строки по одному курсу.

    Последний открытый урок - следующий за пройденными, если он доступен, иначе последний
    пройденный. started_at нужен только для курса без завершённых уроков.
    """
    done = len(completed_at)
    last_id: str | None = None
    last_at: datetime | None = None
    if done:
        has_access = course.price == 0 or purchased_at is not None
        opens_next = done < len(course.lesson_ids) and has_access
        last_id = course.lesson_ids[done if opens_next else done - 1]
        last_at = completed_at[-1] + visit_delay if opens_next else completed_at[-1]
    elif started_at is not None:
        last_id, last_at = course.lesson_ids[0], started_at

    activity = Activity(
        progress=[
            {
                "course_id": course.id,
                "saved": saved,
                "last_lesson_id": last_id,
                "last_lesson_at": last_at,
            }
        ],
        completions=[
            {"lesson_id": lesson_id, "completed_at": at}
            for lesson_id, at in zip(course.lesson_ids, completed_at, strict=False)
        ],
        attempts=[
            {
                "course_id": course.id,
                "score": score,
                "total": course.quiz_total,
                "passed": is_passed(score, course.quiz_total),
                "created_at": at,
            }
            for score, at in attempts
        ],
    )
    if purchased_at is not None:
        activity.purchases.append({"course_id": course.id, "created_at": purchased_at})
    return activity


def _require(condition: bool, email: str, message: str) -> None:
    if not condition:
        raise ValueError(f"persona {email}: {message}")


def _persona_journey(
    email: str,
    entry: dict[str, Any],
    catalog: dict[str, CourseInfo],
    created_at: datetime,
    now: datetime,
) -> Activity:
    course_id = entry["course_id"]
    _require(course_id in catalog, email, f"unknown course {course_id}")
    course = catalog[course_id]
    total = len(course.lesson_ids)
    done = total if entry["lessons"] == "all" else entry["lessons"]
    _require(0 <= done <= total, email, f"{course_id}: lessons out of range")
    _require(not entry["bought"] or course.price > 0, email, f"{course_id}: free course bought")

    if entry["start"] is None:
        _require(not (done or entry["bought"] or entry["quiz"]), email, f"{course_id}: no start")
        return _journey_rows(
            course,
            completed_at=[],
            started_at=None,
            purchased_at=None,
            saved=entry["saved"],
            attempts=[],
            visit_delay=timedelta(),
        )

    start = now - timedelta(days=entry["start"])
    end = now - timedelta(days=entry["end"])
    _require(start <= end, email, f"{course_id}: end is before start")
    _require(created_at < start - timedelta(hours=1), email, f"{course_id}: starts too early")
    _require(done <= 1 or course.price == 0 or entry["bought"], email, f"{course_id}: locked")
    completed_at = [
        start + (end - start) * i // (done - 1) if done > 1 else start for i in range(done)
    ]

    attempts: list[tuple[int, datetime]] = []
    scores = entry["quiz"]
    if scores:
        _require(done == total and course.quiz_total > 0, email, f"{course_id}: quiz needs all")
        _require(max(scores) <= course.quiz_total, email, f"{course_id}: score above total")
        first = end + timedelta(minutes=20)
        last = (
            now - timedelta(days=entry["quiz_end"])
            if entry["quiz_end"] is not None
            else first + timedelta(hours=2) * (len(scores) - 1)
        )
        _require(first <= last <= now, email, f"{course_id}: quiz timing")
        step = (last - first) / max(len(scores) - 1, 1)
        attempts = [(score, first + step * i) for i, score in enumerate(scores)]

    return _journey_rows(
        course,
        completed_at=completed_at,
        started_at=start,
        purchased_at=start - timedelta(minutes=30) if entry["bought"] else None,
        saved=entry["saved"],
        attempts=attempts,
        visit_delay=timedelta(minutes=5),
    )


def build_persona_plan(
    persona: dict[str, Any], catalog: dict[str, CourseInfo], now: datetime
) -> UserPlan:
    created_at = now - timedelta(days=persona["registered"])
    activity = Activity()
    seen: set[str] = set()
    for entry in persona["courses"]:
        _require(entry["course_id"] not in seen, persona["email"], "course listed twice")
        seen.add(entry["course_id"])
        activity.extend(_persona_journey(persona["email"], entry, catalog, created_at, now))
    return UserPlan(persona["email"], persona["name"], created_at, activity)


def build_persona_plans(catalog: dict[str, CourseInfo], now: datetime) -> list[UserPlan]:
    return [build_persona_plan(persona, catalog, now) for persona in PERSONAS]


def _random_name(rng: random.Random) -> str:
    female = rng.random() < 0.5
    first = rng.choice(FEMALE_NAMES if female else MALE_NAMES)
    surname = rng.choice(SURNAMES)[1 if female else 0]
    return f"{first} {surname}"


def _weighted_sample(
    rng: random.Random, items: list[CourseInfo], weights: list[float], count: int
) -> list[CourseInfo]:
    items, weights = list(items), list(weights)
    picked = []
    for _ in range(min(count, len(items))):
        index = rng.choices(range(len(items)), weights)[0]
        picked.append(items.pop(index))
        weights.pop(index)
    return picked


def _attempt_scores(rng: random.Random, total: int, count: int) -> list[int]:
    """Баллы попыток по порядку: в среднем растут, после успеха чаще всего перестают пробовать."""
    score = rng.randint(round(total * 0.3), total)
    scores = [score]
    for _ in range(count - 1):
        score = min(total, score + rng.choice((0, 1, 1, 2)))
        scores.append(score)
    if rng.random() < STOP_AFTER_PASS_CHANCE:
        for index, value in enumerate(scores):
            if is_passed(value, total):
                return scores[: index + 1]
    return scores


def _background_journey(
    rng: random.Random,
    course: CourseInfo,
    window: tuple[datetime, datetime],
    can_buy: bool,
) -> tuple[Activity, bool]:
    """Один курс фонового пользователя. Возвращает строки и признак покупки."""
    low, high = window
    if rng.random() < SAVED_ONLY_CHANCE:
        activity = _journey_rows(
            course,
            completed_at=[],
            started_at=None,
            purchased_at=None,
            saved=True,
            attempts=[],
            visit_delay=timedelta(),
        )
        return activity, False

    total = len(course.lesson_ids)
    bought = course.price > 0 and can_buy and rng.random() < BUY_CHANCE
    has_access = course.price == 0 or bought
    if not has_access:
        done = rng.choice((0, 1, 1))
    elif rng.random() < COMPLETE_COURSE_CHANCE:
        done = total
    else:
        done = rng.randrange(total)
    quiz_scores: list[int] = []
    if done == total and has_access and course.quiz_total and rng.random() < QUIZ_CHANCE:
        count = rng.choices((1, 2, 3, 4), (4, 3, 2, 1))[0]
        quiz_scores = _attempt_scores(rng, course.quiz_total, count)

    start = low + (high - low) * rng.uniform(0, 0.9)
    pace = rng.choice((4 * 3600, 24 * 3600, 3 * 24 * 3600))
    offsets = [0.0]
    for _ in range(max(done, 1) - 1):
        offsets.append(offsets[-1] + 600 + rng.expovariate(1 / pace))
    quiz_offset = offsets[-1] if done else 0.0
    for _ in quiz_scores:
        quiz_offset += 300 + rng.expovariate(1 / (12 * 3600))
        offsets.append(quiz_offset)
    available = (high - start - VISIT_RESERVE).total_seconds()
    scale = min(1.0, available / offsets[-1]) if offsets[-1] else 1.0
    times = [start + timedelta(seconds=offset * scale) for offset in offsets]
    completed_at = times[:done]
    attempt_times = times[max(done, 1) :]

    purchased_at = None
    if bought:
        if done >= 2 and rng.random() < 0.4:
            purchased_at = completed_at[0] + (completed_at[1] - completed_at[0]) * rng.uniform(
                0.1, 0.9
            )
        else:
            purchased_at = max(low, start - timedelta(seconds=rng.uniform(120, 2 * 24 * 3600)))

    activity = _journey_rows(
        course,
        completed_at=completed_at,
        started_at=start,
        purchased_at=purchased_at,
        saved=rng.random() < SAVED_CHANCE,
        attempts=list(zip(quiz_scores, attempt_times, strict=True)),
        visit_delay=timedelta(seconds=rng.uniform(60, 600)),
    )
    return activity, bought


def build_background_plan(
    index: int, catalog: dict[str, CourseInfo], seed: int, now: datetime
) -> UserPlan:
    """План фонового пользователя; зависит только от seed и index, а не от остальных."""
    rng = random.Random(f"{seed}:{index}")
    name = _random_name(rng)
    created_at = now - timedelta(days=rng.uniform(0, HISTORY_DAYS))
    window = (created_at + timedelta(minutes=5), now - timedelta(minutes=1))
    activity = Activity()

    engaged = rng.choices(range(len(ENGAGED_COURSES_WEIGHTS)), ENGAGED_COURSES_WEIGHTS)[0]
    if window[1] - window[0] >= MIN_ACTIVITY_WINDOW and engaged:
        courses = list(catalog.values())
        weights = [(3 if c.price == 0 else 2) * (2 if c.popular else 1) for c in courses]
        purchases = 0
        for course in _weighted_sample(rng, courses, weights, engaged):
            journey_rows, bought = _background_journey(
                rng, course, window, purchases < MAX_PURCHASES
            )
            purchases += bought
            activity.extend(journey_rows)

    email = f"user{index + 1:03d}@{BACKGROUND_EMAIL_DOMAIN}"
    return UserPlan(email, name, created_at, activity)


def build_background_plans(
    catalog: dict[str, CourseInfo], count: int, seed: int, now: datetime
) -> list[UserPlan]:
    return [build_background_plan(index, catalog, seed, now) for index in range(count)]
