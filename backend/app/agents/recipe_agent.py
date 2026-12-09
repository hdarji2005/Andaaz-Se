import json
from strands import Agent
from strands.models import BedrockModel
from app.config import settings
from app.models.recipe import Recipe
from app.agents.prompts import SYSTEM_PROMPT


def normalize_quantity(text: str) -> dict:
    """Keep traditional expression intact rather than guessing a standardized measure."""
    return {"original_phrase": text, "quantity": None, "unit": None, "status": "not_specified"}


def flag_uncertain_values(ingredients: list[dict]) -> list[dict]:
    vague_terms = ("thoda", "andaaz", "mutthi", "taste", " જરૂર", "જરૂર", "થોડું", "મુઠ્ઠી", "થોડા")
    for item in ingredients:
        phrase = (item.get("original_phrase") or "").lower()
        if any(term in phrase for term in vague_terms) or not item.get("quantity"):
            item["quantity"] = None
            item["unit"] = None
            item["status"] = "not_specified"
    return ingredients


def validate_recipe(data: dict) -> Recipe:
    recipe = Recipe.model_validate(data)
    if not recipe.ingredients and not recipe.steps:
        raise ValueError("No recipe information could be extracted")
    return recipe


def _response_text(result) -> str:
    message = getattr(result, "message", None)
    if isinstance(message, dict):
        return "\n".join(block.get("text", "") for block in message.get("content", []) if isinstance(block, dict))
    return str(result)


def extract_recipe(transcript: str, language: str) -> Recipe:
    model = BedrockModel(model_id=settings.bedrock_model_id, temperature=0.1, region_name=settings.aws_region)
    agent = Agent(model=model, system_prompt=SYSTEM_PROMPT)
    result = agent(f"Extract a recipe from this {language} transcript. Return only JSON. Do not invent details. Transcript:\n{transcript}")
    text = _response_text(result)
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("Recipe agent did not return a JSON object")
    data = json.loads(text[start:end + 1])
    data["source_language"] = language
    data["transcript"] = transcript
    data["ingredients"] = flag_uncertain_values(data.get("ingredients", []))
    return validate_recipe(data)
