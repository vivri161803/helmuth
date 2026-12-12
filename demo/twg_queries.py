import asyncio
import base64
import os

from helmuth.ingest.twg import register_persisted_queries

REQUIRED = ("SEED_SITE_URL", "SEED_EMAIL", "SEED_ATLASSIAN_TOKEN", "FORGE_APP_ID")


def main() -> None:
    missing = [name for name in REQUIRED if not os.environ.get(name)]
    if missing:
        raise SystemExit("twg_queries.py needs these environment variables: " + ", ".join(missing))
    credentials = f"{os.environ['SEED_EMAIL']}:{os.environ['SEED_ATLASSIAN_TOKEN']}"
    authorization = "Basic " + base64.b64encode(credentials.encode()).decode()
    keys = asyncio.run(
        register_persisted_queries(
            os.environ["SEED_SITE_URL"], authorization, os.environ["FORGE_APP_ID"]
        )
    )
    print("Add these lines to the backend environment (Fly secrets or .env):")
    for setting, key in keys.items():
        print(f"{setting.upper()}={key}")


if __name__ == "__main__":
    main()
