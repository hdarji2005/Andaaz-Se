import logging
from datetime import datetime, timezone
from app.models.recipe import ProcessingStatus
from app.services import dynamodb_service as db, s3_service as s3
from app.agents.recipe_agent import extract_recipe

logger = logging.getLogger("andaaz.worker")


def handler(event, context):
    detail = event.get("detail", {})
    job_name = detail.get("TranscriptionJobName")
    state = detail.get("TranscriptionJobStatus")
    if not job_name or state not in ("COMPLETED", "FAILED"):
        return {"ignored": True}
    recipe_id = job_name.removeprefix("andaaz-")
    item = db.by_recipe_id(recipe_id)
    if not item:
        logger.warning("Recipe not found for completed transcription event")
        return {"ignored": True}
    if item.get("status") == ProcessingStatus.READY.value:
        return {"duplicate": True}
    now = datetime.now(timezone.utc).isoformat()
    if state == "FAILED":
        db.update(item["owner_id"], recipe_id, {"status": ProcessingStatus.FAILED.value, "error": "Transcription could not process this audio. Try a clearer recording or supported format.", "updated_at": now})
        return {"status": "FAILED"}
    try:
        output = s3.read_json(f"transcripts/{job_name}.json")
        transcripts = output.get("results", {}).get("transcripts", [])
        transcript = transcripts[0].get("transcript", "").strip() if transcripts else ""
        if not transcript:
            raise ValueError("Transcription output was empty")
        db.update(item["owner_id"], recipe_id, {"status": ProcessingStatus.UNDERSTANDING.value, "transcript": transcript, "updated_at": datetime.now(timezone.utc).isoformat()})
        recipe = extract_recipe(transcript, item.get("source_language", "hi-IN"))
        values = recipe.model_dump()
        values.update({"status": ProcessingStatus.READY.value, "transcript": transcript, "updated_at": datetime.now(timezone.utc).isoformat()})
        db.update(item["owner_id"], recipe_id, values)
        return {"status": "READY"}
    except Exception:
        logger.exception("Recipe processing failed for recipe %s", recipe_id)
        db.update(item["owner_id"], recipe_id, {"status": ProcessingStatus.FAILED.value, "error": "We could not structure this recipe. Try another recording or retry later.", "updated_at": datetime.now(timezone.utc).isoformat()})
        return {"status": "FAILED"}
