"""Free-slot finding and ranking. Plain rules, no AI."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Venue:
    name: str
    capacity: int
    price_per_hour: int
    open_hour: int = 6
    close_hour: int = 23


def free_hours(venue: Venue, booked: set[int]) -> list[int]:
    """Start hours of free one-hour slots. `booked` holds booked start hours."""
    return [h for h in range(venue.open_hour, venue.close_hour) if h not in booked]


def idle_percent(venue: Venue, booked: set[int]) -> float:
    total = venue.close_hour - venue.open_hour
    return round(100 * len(free_hours(venue, booked)) / total, 1)


def score(venue: Venue, hour: int, wanted_hour: int, budget: int | None) -> float:
    # Time: 100 for the exact hour, 25 points less for each hour away.
    time_score = max(0, 100 - 25 * abs(hour - wanted_hour))
    # Price: 100 within budget, falling to 0 at 25% over it.
    if budget is None or venue.price_per_hour <= budget:
        price_score = 100
    else:
        over = (venue.price_per_hour - budget) / budget
        price_score = max(0, 100 - 400 * over)
    return round(0.7 * time_score + 0.3 * price_score, 1)


def best_slots(venue, booked, wanted_hour, people, budget=None, limit=3):
    """Return up to `limit` (hour, score) pairs, best first."""
    if people > venue.capacity:
        return []
    ranked = [
        (h, score(venue, h, wanted_hour, budget))
        for h in free_hours(venue, booked)
        if abs(h - wanted_hour) <= 3  # further away is not a useful offer
    ]
    ranked.sort(key=lambda item: (-item[1], item[0]))
    return ranked[:limit]
