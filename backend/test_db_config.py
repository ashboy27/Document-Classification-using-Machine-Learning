import os
from pathlib import Path
import dj_database_url
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

database_url = os.environ.get("DATABASE_URL")
print(f"DATABASE_URL from env: {database_url}")
print()

if database_url:
    config = dj_database_url.config(default=database_url)
    print("Parsed config:")
    print(f"  ENGINE: {config.get('ENGINE')}")
    print(f"  NAME: {config.get('NAME')}")
    print(f"  USER: {config.get('USER')}")
    print(f"  PASSWORD: {'***' if config.get('PASSWORD') else 'None'}")
    print(f"  HOST: {config.get('HOST')}")
    print(f"  PORT: {config.get('PORT')}")
else:
    print("ERROR: DATABASE_URL not found in environment!")
    print("Make sure your .env file contains DATABASE_URL")
