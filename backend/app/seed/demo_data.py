"""Декларативные данные для мок-пользователей: персоны, имена, константы.

Моменты времени задаются в днях назад от момента запуска, поэтому демо всегда выглядит свежим.
"""

DEMO_PASSWORD = "DemoPass123"
DEFAULT_USERS = 50
DEFAULT_SEED = 42
HISTORY_DAYS = 90

# Зарезервированный домен: --reset удаляет всех пользователей с ним, реальных адресов тут нет
BACKGROUND_EMAIL_DOMAIN = "demo.example.com"


def journey(
    course_id: str,
    start: float | None = None,
    end: float | None = None,
    *,
    lessons: int | str = 0,
    bought: bool = False,
    saved: bool = False,
    quiz: tuple[int, ...] = (),
    quiz_end: float | None = None,
) -> dict:
    """Прохождение одного курса.

    start/end - дни назад первого и последнего завершённого урока (start=None - курс только
    в избранном), lessons - число завершённых уроков или "all", quiz - баллы попыток по порядку,
    quiz_end - дни назад последней попытки (по умолчанию попытки идут раз в два часа).
    """
    return {
        "course_id": course_id,
        "start": start,
        "end": start if end is None else end,
        "lessons": lessons,
        "bought": bought,
        "saved": saved,
        "quiz": quiz,
        "quiz_end": quiz_end,
    }


PERSONAS = (
    {
        "email": "demo@example.com",
        "name": "Seed Demo Learner",
        "registered": 45,
        "courses": (
            journey("security", 40, 33, lessons="all", quiz=(2, 3), quiz_end=32),
            journey("excel", 25, 6, lessons=3),
            journey("smartphone", 20, 18, lessons="all", quiz=(3,)),
            journey("email", 4, lessons=1),
            journey("english", saved=True),
            journey("shopping", saved=True),
        ),
    },
    {
        "email": "demo.paid@example.com",
        "name": "Seed Demo Buyer",
        "registered": 30,
        "courses": (
            journey("ai", 21, 9, lessons="all", bought=True, saved=True, quiz=(2, 3), quiz_end=8),
            journey("excel", 12, 3, lessons=2),
            journey("invest", 2, lessons=1, saved=True),
            journey("excel-pro", saved=True),
        ),
    },
    {
        "email": "new@example.com",
        "name": "Анна Крылова",
        "registered": 0.02,
        "courses": (),
    },
    {
        "email": "active@example.com",
        "name": "Мария Воронцова",
        "registered": 34,
        "courses": (
            journey("security", 28, 9, lessons=3),
            journey("excel", 20, 4, lessons=2),
            journey("english", 15, 1.5, lessons=2, saved=True),
            journey("english-talk", 7, 0.5, lessons=2, bought=True),
            journey("ai", saved=True),
            journey("invest", saved=True),
        ),
    },
    {
        "email": "graduate@example.com",
        "name": "Сергей Беляев",
        "registered": 88,
        "courses": (
            journey("security", 85, 80, lessons="all", quiz=(4,)),
            journey("excel", 80, 73, lessons="all", quiz=(2, 4), quiz_end=72),
            journey("smartphone", 72, 69, lessons="all", quiz=(3,)),
            journey("budget", 68, 64, lessons="all", quiz=(3,)),
            journey("email", 63, 60, lessons="all", quiz=(3,)),
            journey("shopping", 59, 56, lessons="all", quiz=(3,)),
            journey("gosuslugi", 55, 51, lessons="all", quiz=(2, 3), quiz_end=50),
            journey("english", 50, 44, lessons="all", quiz=(3,)),
            journey("phone-photo", 43, 39, lessons="all", quiz=(3,)),
            journey("messengers", 38, 35, lessons="all", quiz=(3,)),
            journey("word", 34, 29, lessons="all", quiz=(3,)),
            journey("ai-images", 28, 25, lessons="all", quiz=(3,)),
            journey("ai", 24, 19, lessons="all", bought=True, quiz=(3,)),
            journey("invest", 18, 12, lessons="all", bought=True, quiz=(4,)),
            journey("excel-pro", 11, 8, lessons="all", bought=True, quiz=(2, 3), quiz_end=7),
            journey("ai-prompts", 6, 2, lessons="all", bought=True, quiz=(4,)),
            journey("taxes", saved=True),
            journey("spanish-basics", saved=True),
        ),
    },
    {
        "email": "retry@example.com",
        "name": "Дмитрий Тихонов",
        "registered": 60,
        "courses": (
            journey("security", 55, 48, lessons="all", quiz=(1, 2, 2, 1, 2, 3), quiz_end=46),
            journey(
                "excel",
                44,
                36,
                lessons="all",
                quiz=(1, 2, 1, 0, 2, 2, 1, 2, 1, 1, 2, 2, 0, 2, 1, 2, 2, 1, 2, 2, 1, 2, 2, 2),
                quiz_end=5,
            ),
            journey("budget", 20, 15, lessons="all", quiz=(1, 2, 2, 3), quiz_end=12),
            journey("smartphone", 10, 8, lessons=2, saved=True),
            journey("ai", 6, 5, lessons=1, bought=True),
        ),
    },
)

MALE_NAMES = (
    "Александр", "Алексей", "Андрей", "Антон", "Артём", "Борис", "Вадим", "Василий",
    "Виктор", "Владимир", "Георгий", "Григорий", "Денис", "Дмитрий", "Евгений", "Егор",
    "Иван", "Игорь", "Илья", "Кирилл", "Константин", "Максим", "Михаил", "Никита",
    "Николай", "Олег", "Павел", "Роман", "Сергей", "Юрий",
)  # fmt: skip

FEMALE_NAMES = (
    "Александра", "Алина", "Анастасия", "Анна", "Валерия", "Вера", "Виктория", "Галина",
    "Дарья", "Евгения", "Екатерина", "Елена", "Елизавета", "Инна", "Ирина", "Ксения",
    "Лариса", "Людмила", "Маргарита", "Марина", "Мария", "Надежда", "Наталья", "Нина",
    "Оксана", "Ольга", "Полина", "Светлана", "Татьяна", "Юлия",
)  # fmt: skip

# (мужская форма, женская форма)
SURNAMES = (
    ("Иванов", "Иванова"), ("Смирнов", "Смирнова"), ("Кузнецов", "Кузнецова"),
    ("Попов", "Попова"), ("Васильев", "Васильева"), ("Петров", "Петрова"),
    ("Соколов", "Соколова"), ("Михайлов", "Михайлова"), ("Новиков", "Новикова"),
    ("Фёдоров", "Фёдорова"), ("Морозов", "Морозова"), ("Волков", "Волкова"),
    ("Алексеев", "Алексеева"), ("Лебедев", "Лебедева"), ("Семёнов", "Семёнова"),
    ("Егоров", "Егорова"), ("Павлов", "Павлова"), ("Козлов", "Козлова"),
    ("Степанов", "Степанова"), ("Николаев", "Николаева"), ("Орлов", "Орлова"),
    ("Андреев", "Андреева"), ("Макаров", "Макарова"), ("Никитин", "Никитина"),
    ("Захаров", "Захарова"), ("Зайцев", "Зайцева"), ("Соловьёв", "Соловьёва"),
    ("Борисов", "Борисова"), ("Яковлев", "Яковлева"), ("Григорьев", "Григорьева"),
)  # fmt: skip
