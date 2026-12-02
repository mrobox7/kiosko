"""Finding the dish the customer's words name, without a model."""

import pytest

from app.backend.models import Dish
from app.menu.fuzzy import pick, rank
from app.menu.names import dish_name


def dish(i: int, name: str, kind: str = "item") -> Dish:
    return Dish(id=i, name=name, kind=kind, veg="veg", category="x", base_price=1)


MENU = [
    dish(1, "McAloo Tikki Burger ®"),
    dish(2, "Happy Meal McAloo Tikki Burger*", "combo"),
    dish(3, "McFlurry Oreo"),
    dish(4, "McFlurry Choc crunch"),
    dish(5, "Coke"),
    dish(6, "Coke ® Zero"),
    dish(7, "McSpicy Chicken"),
    dish(8, "McSpicy Chicken Meal*", "combo"),
    dish(9, "Pizza McPuff 2PC Meal", "combo"),
]


def chosen(text: str) -> tuple[str, list[str]]:
    verdict = pick(text, MENU)
    names = [dish_name(d.name) for d in verdict.candidates]
    return verdict.kind, [dish_name(verdict.dish.name)] if verdict.dish else names


@pytest.mark.parametrize("said", ["mc aloo tikki", "mcaloo tikki", "aloo tikki", "tikki burger"])
def test_spoken_variants_find_the_dish_even_where_the_spaces_fall_differently(said: str) -> None:
    assert chosen(said) == ("match", ["McAloo Tikki Burger"])


def test_a_combo_is_only_considered_when_the_customer_says_meal_or_combo() -> None:
    assert chosen("mc spicy chicken") == ("match", ["McSpicy Chicken"])  # not the Meal
    assert chosen("mcspicy chicken meal") == ("match", ["McSpicy Chicken Meal"])
    assert chosen("happy meal mcaloo tikki") == ("match", ["Happy Meal McAloo Tikki Burger"])


def test_the_whole_name_beats_a_longer_name_that_contains_it() -> None:
    assert chosen("coke") == ("match", ["Coke"])
    assert chosen("coke zero") == ("match", ["Coke Zero"])


def test_close_dishes_are_put_to_the_customer_and_not_picked() -> None:
    kind, names = chosen("mc flurry")
    assert kind == "ask" and names == ["McFlurry Oreo", "McFlurry Choc crunch"]
    assert chosen("mcflurry oreo") == ("match", ["McFlurry Oreo"])


@pytest.mark.parametrize("said", ["a drink", "pizza", "something spicy", "big mac"])
def test_what_is_not_a_dish_name_is_left_for_the_searcher(said: str) -> None:
    assert pick(said, MENU).kind == "none"


# --- a word that names a section says where to look


def burger(i: int, name: str, category: str = "burgers") -> Dish:
    return Dish(id=i, name=name, kind="item", veg="non_veg", category=category, base_price=1)


SECTIONS = [
    burger(1, "McChicken®"),
    burger(2, "Chicken Delite"),
    burger(3, "McSpicy® Chicken"),
    burger(4, "Chicken McGrill®"),
    burger(5, "McCrispy® Chicken*"),
    burger(6, "Chicken Delite Korean Burger"),
    burger(7, "McSpicy Chicken Korean Burger"),
    burger(8, "Chicken Puff", "fries-sides"),
    burger(9, "Crispy Chicken Wrap", "wraps"),
]


def test_a_section_word_narrows_the_search_instead_of_being_part_of_the_name() -> None:
    verdict = pick("chicken burger", SECTIONS, limit=9)
    names = [dish_name(d.name) for d in verdict.candidates]
    assert verdict.kind == "ask" and names[0] == "McChicken"  # no "burger" in its name
    assert "Chicken Puff" not in names and "Crispy Chicken Wrap" not in names


def test_the_dish_named_with_its_section_is_taken_without_a_question() -> None:
    verdict = pick("mcchicken burger", SECTIONS)
    assert verdict.kind == "match" and dish_name(verdict.dish.name) == "McChicken"  # type: ignore[union-attr]


def test_a_section_alone_or_two_sections_narrow_nothing() -> None:
    assert [m.dish.id for m in rank("burger", SECTIONS)][:2] == [6, 7]  # as before: by name
    ids = [m.dish.id for m in rank("chicken wrap burger", SECTIONS)]
    assert {8, 9} <= set(ids)  # the puff and the wrap are not cut out


def test_when_the_section_has_no_fair_match_the_whole_menu_is_searched() -> None:
    ids = [m.dish.id for m in rank("puff burger", SECTIONS)]
    assert ids[0] == 8  # no burger fits "puff", so the whole menu is searched for it


def test_only_the_first_few_are_put_and_the_rest_are_counted() -> None:
    verdict = pick("chicken burger", SECTIONS)
    assert len(verdict.candidates) == 3 and verdict.more == 4
    wider = pick("chicken burger", SECTIONS, limit=6)
    assert len(wider.candidates) == 6 and wider.more == 1
