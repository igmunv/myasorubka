from datetime import UTC, datetime, time, timedelta


def next_sunday_date(now: datetime | None = None, end_time: time = time(21, 0)) -> datetime:
    current = now or datetime.now(UTC)
    # В Python weekday(): понедельник = 0, ..., суббота = 5, воскресенье = 6
    days_ahead = (6 - current.weekday()) % 7
    if days_ahead == 0:
        days_ahead = 7  # если сегодня уже вск — берём следующий вск

    target_date = current.date() + timedelta(days=days_ahead)
    return datetime.combine(target_date, end_time, tzinfo=UTC)