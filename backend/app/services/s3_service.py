import boto3
from app.config import settings


def client():
    return boto3.client("s3", region_name=settings.aws_region)


def create_upload(owner_id: str, recipe_id: str, filename: str, content_type: str):
    safe_name = filename.rsplit("/", 1)[-1].replace("\\", "_")[:100]
    key = f"uploads/{owner_id}/{recipe_id}/{safe_name}"
    response = client().generate_presigned_post(settings.uploads_bucket, key, Fields={"Content-Type": content_type}, Conditions=[{"Content-Type": content_type}, ["content-length-range", 1, settings.max_audio_bytes]], ExpiresIn=settings.upload_expiry_seconds)
    return {"url": response["url"], "fields": response["fields"], "key": key}


def head(key: str):
    return client().head_object(Bucket=settings.uploads_bucket, Key=key)


def read_json(key: str):
    import json
    body = client().get_object(Bucket=settings.uploads_bucket, Key=key)["Body"].read()
    return json.loads(body)


def remove(key: str):
    client().delete_object(Bucket=settings.uploads_bucket, Key=key)
