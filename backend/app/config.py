from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    aws_region: str = "us-east-1"
    recipes_table: str = ""
    uploads_bucket: str = ""
    bedrock_model_id: str = "anthropic.claude-3-5-sonnet-20240620-v1:0"
    frontend_origin: str = "http://localhost:5173"
    max_audio_bytes: int = 26_214_400
    upload_expiry_seconds: int = 900


settings = Settings()
