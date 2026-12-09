from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Settings:
    openai_key: str
    attic_url: str
    attic_key: str
    langfuse_public_key: str
    langfuse_secret_key: str
    langfuse_base_url: str
    database_url: str


def load_settings() -> Settings:
    return Settings(
        openai_key=os.environ["OPENAI_KEY"],
        attic_url=os.environ["ATTIC_URL"],
        attic_key=os.environ["ATTIC_KEY"],
        langfuse_public_key=os.environ["LANGFUSE_PUBLIC_KEY"],
        langfuse_secret_key=os.environ["LANGFUSE_SECRET_KEY"],
        langfuse_base_url=os.environ["LANGFUSE_BASE_URL"],
        database_url=os.environ["DATABASE_URL"],
    )
