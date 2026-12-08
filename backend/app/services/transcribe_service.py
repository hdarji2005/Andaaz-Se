import boto3
from app.config import settings

SUPPORTED = {"audio/webm": "webm", "audio/wav": "wav", "audio/x-wav": "wav", "audio/mpeg": "mp3", "audio/mp4": "mp4", "audio/ogg": "ogg", "audio/flac": "flac"}


def client():
    return boto3.client("transcribe", region_name=settings.aws_region)


def start(job_name: str, s3_uri: str, language: str, media_type: str):
    fmt = SUPPORTED.get(media_type.lower())
    if not fmt:
        raise ValueError("Unsupported audio content type")
    return client().start_transcription_job(TranscriptionJobName=job_name, LanguageCode=language, Media={"MediaFileUri": s3_uri}, MediaFormat=fmt, OutputBucketName=settings.uploads_bucket, OutputKey=f"transcripts/{job_name}.json")
