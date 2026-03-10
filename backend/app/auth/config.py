from pydantic_settings import BaseSettings, SettingsConfigDict


class AuthSettings(BaseSettings):
    jwt_secret_key: str = "dev-secret-change-in-production"
    jwt_ttl_minutes: int = 480
    auth_username: str = "admin"
    auth_password_hash: str = ""

    model_config = SettingsConfigDict(env_file=".env")


auth_settings = AuthSettings()
