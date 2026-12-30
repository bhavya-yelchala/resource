from app.slots import Venue, best_slots, free_hours, idle_percent

TURF = Venue(name="Demo Turf", capacity=14, price_per_hour=1000)


def test_booked_hours_are_not_free():
    assert 18 not in free_hours(TURF, {18})


def test_idle_percent():
    assert idle_percent(TURF, set()) == 100.0
    assert idle_percent(TURF, set(range(6, 23))) == 0.0


def test_exact_hour_ranks_first():
    assert best_slots(TURF, set(), 18, 10)[0] == (18, 100.0)


def test_offers_nearest_when_taken():
    assert [h for h, _ in best_slots(TURF, {18}, 18, 10)] == [17, 19, 16]


def test_group_too_large():
    assert best_slots(TURF, set(), 18, 30) == []


def test_over_budget_scores_lower():
    assert best_slots(TURF, set(), 18, 10, budget=800)[0] == (18, 70.0)
