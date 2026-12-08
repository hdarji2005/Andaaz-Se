import pytest
from app.agents.recipe_agent import flag_uncertain_values, validate_recipe


def test_vague_traditional_quantity_remains_unspecified():
    result = flag_uncertain_values([{"name": "salt", "quantity": "a pinch", "unit": "pinch", "status": "explicit", "original_phrase": "thoda sa namak"}])
    assert result[0]["quantity"] is None
    assert result[0]["unit"] is None
    assert result[0]["status"] == "not_specified"


def test_explicit_measurement_is_preserved():
    ingredient = {"name": "flour", "quantity": "2", "unit": "cups", "status": "explicit", "original_phrase": "two cups flour"}
    assert flag_uncertain_values([ingredient])[0]["quantity"] == "2"


def test_invalid_unspecified_measurement_rejected():
    data = {"title": "Thepla", "source_language": "gu-IN", "ingredients": [{"name": "salt", "quantity": "1", "unit": "tsp", "status": "not_specified", "original_phrase": "thodu namak"}], "steps": []}
    with pytest.raises(ValueError):
        validate_recipe(data)


def test_transcript_and_natural_phrase_are_preserved():
    data = {"title": "Snack", "source_language": "hi-IN", "ingredients": [{"name": "besan", "quantity": None, "unit": None, "status": "not_specified", "original_phrase": "do mutthi besan"}], "steps": [{"step": 1, "instruction": "Cook until achha colour aa jaye", "time_minutes": None}]}
    recipe = validate_recipe(data)
    assert recipe.ingredients[0].original_phrase == "do mutthi besan"
    assert recipe.steps[0].time_minutes is None
