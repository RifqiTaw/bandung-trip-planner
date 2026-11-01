from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://wisata:wisata@localhost:5440/wisata"
    legacy_database_url: str = "mysql+pymysql://root@localhost:3306/rekomendasi_wisata"


settings = Settings()
