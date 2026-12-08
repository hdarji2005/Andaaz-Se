import logging
import uuid
from datetime import datetime, timezone
from fastapi import FastAPI, Header, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from mangum import Mangum
from botocore.exceptions import ClientError
from app.config import settings
from app.models.recipe import UploadRequest, ProcessRequest, RecipeUpdate, ProcessingStatus
from app.services import dynamodb_service as db, s3_service as s3, transcribe_service as transcribe

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("andaaz.api")
app = FastAPI(title="Andaaz Se API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=[settings.frontend_origin], allow_credentials=False, allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"], allow_headers=["Content-Type", "X-Owner-Id"])


def get_owner(value: str | None) -> str:
    try:
        return str(uuid.UUID(value or ""))
    except (ValueError, AttributeError):
        raise HTTPException(400, detail={"code": "INVALID_OWNER", "message": "A valid X-Owner-Id UUID is required"})


def owned(owner_id: str, recipe_id: str):
    item = db.get(owner_id, recipe_id)
    if not item:
        raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "Recipe not found"})
    return item


@app.exception_handler(ClientError)
async def aws_error_handler(_, exc: ClientError):
    logger.error("AWS service failure: %s", exc.response.get("Error", {}).get("Code", "unknown"))
    return Response(content='{"error":{"code":"SERVICE_ERROR","message":"A required service is temporarily unavailable"}}', status_code=503, media_type="application/json")


@app.exception_handler(HTTPException)
async def http_error_handler(_, exc: HTTPException):
    detail = exc.detail if isinstance(exc.detail, dict) else {"code": "REQUEST_ERROR", "message": str(exc.detail)}
    from fastapi.responses import JSONResponse
    return JSONResponse(status_code=exc.status_code, content={"error": detail})


@app.get("/health")
def health():
    return {"data": {"status": "ok"}}


@app.post("/upload-url", status_code=201)
def upload_url(payload: UploadRequest, x_owner_id: str | None = Header(default=None)):
    owner_id = get_owner(x_owner_id)
    content_type = payload.content_type.lower().split(";", 1)[0].strip()
    if content_type not in transcribe.SUPPORTED:
        raise HTTPException(415, detail={"code": "UNSUPPORTED_AUDIO", "message": "Choose a supported audio format"})
    if not settings.uploads_bucket or not settings.recipes_table:
        raise HTTPException(503, detail={"code": "NOT_CONFIGURED", "message": "Audio storage or recipe database is not configured"})
    recipe_id = str(uuid.uuid4())
    upload = s3.create_upload(owner_id, recipe_id, payload.filename, content_type)
    now = datetime.now(timezone.utc).isoformat()
    db.put({"owner_id": owner_id, "recipe_id": recipe_id, "title": "Processing recipe", "source_language": payload.language, "status": ProcessingStatus.UPLOADING.value, "audio_key": upload["key"], "created_at": now, "updated_at": now})
    return {"data": {"recipe_id": recipe_id, "upload": {"url": upload["url"], "fields": upload["fields"]}, "expires_in": settings.upload_expiry_seconds}}


@app.post("/recipes/process", status_code=202)
def process(payload: ProcessRequest, x_owner_id: str | None = Header(default=None)):
    owner_id = get_owner(x_owner_id)
    item = owned(owner_id, payload.recipe_id)
    existing = item.get("status")
    if existing in (ProcessingStatus.TRANSCRIBING.value, ProcessingStatus.TRANSCRIBED.value, ProcessingStatus.UNDERSTANDING.value, ProcessingStatus.READY.value):
        return {"data": {"recipe_id": payload.recipe_id, "status": existing}}
    key = item.get("audio_key", "")
    if not key.startswith(f"uploads/{owner_id}/{payload.recipe_id}/"):
        raise HTTPException(400, detail={"code": "INVALID_UPLOAD", "message": "Upload does not belong to this recipe"})
    metadata = s3.head(key)
    size = metadata.get("ContentLength", 0)
    if size <= 0 or size > settings.max_audio_bytes:
        raise HTTPException(413, detail={"code": "INVALID_SIZE", "message": "Audio must be between 1 byte and 25 MiB"})
    media_type = metadata.get("ContentType", "").lower().split(";", 1)[0]
    if media_type not in transcribe.SUPPORTED:
        raise HTTPException(415, detail={"code": "UNSUPPORTED_AUDIO", "message": "This audio format is not supported by the transcription workflow"})
    job_name = f"andaaz-{payload.recipe_id}"
    try:
        transcribe.start(job_name, f"s3://{settings.uploads_bucket}/{key}", payload.language, media_type)
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") != "ConflictException":
            raise
        logger.info("Existing Transcribe job found for recipe %s", payload.recipe_id)
    db.update(owner_id, payload.recipe_id, {"status": ProcessingStatus.TRANSCRIBING.value, "source_language": payload.language, "transcribe_job": job_name, "updated_at": datetime.now(timezone.utc).isoformat()})
    return {"data": {"recipe_id": payload.recipe_id, "status": ProcessingStatus.TRANSCRIBING.value}}


@app.get("/recipes")
def list_recipes(x_owner_id: str | None = Header(default=None)):
    return {"data": db.list_for_owner(get_owner(x_owner_id))}


@app.get("/recipes/{recipe_id}/status")
def recipe_status(recipe_id: str, x_owner_id: str | None = Header(default=None)):
    item = owned(get_owner(x_owner_id), recipe_id)
    return {"data": {"recipe_id": recipe_id, "status": item.get("status"), "error": item.get("error")}}


@app.get("/recipes/{recipe_id}")
def get_recipe(recipe_id: str, x_owner_id: str | None = Header(default=None)):
    return {"data": owned(get_owner(x_owner_id), recipe_id)}


@app.put("/recipes/{recipe_id}")
def update_recipe(recipe_id: str, payload: RecipeUpdate, x_owner_id: str | None = Header(default=None)):
    owner_id = get_owner(x_owner_id)
    item = owned(owner_id, recipe_id)
    if item.get("status") != ProcessingStatus.READY.value:
        raise HTTPException(409, detail={"code": "NOT_READY", "message": "Only ready recipes can be edited"})
    values = payload.model_dump()
    values["updated_at"] = datetime.now(timezone.utc).isoformat()
    return {"data": db.update(owner_id, recipe_id, values)}


@app.delete("/recipes/{recipe_id}", status_code=204)
def delete_recipe(recipe_id: str, x_owner_id: str | None = Header(default=None)):
    owner_id = get_owner(x_owner_id)
    item = owned(owner_id, recipe_id)
    db.delete(owner_id, recipe_id)
    if item.get("audio_key"):
        try:
            s3.remove(item["audio_key"])
        except ClientError:
            logger.warning("Could not remove audio object for deleted recipe")
    return Response(status_code=204)


handler = Mangum(app, lifespan="off")
