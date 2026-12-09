import pytest

from app import app
from backend import database


@pytest.mark.asyncio
async def test_character_edits_persist_across_app_startups(monkeypatch, tmp_path):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("POSTGRES_URL", raising=False)
    monkeypatch.delenv("VERCEL", raising=False)
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "data" / "rpg.db")

    async with app.test_app() as running_app:
        client = running_app.test_client()
        response = await client.post("/character/new", form={"name": "Bardo"})
        assert response.status_code == 302
        char_id = response.headers["Location"].rsplit("/", 1)[-1]
        api_url = f"/api/character/{char_id}"
        response = await client.get(api_url)
        character = await response.get_json()
        character["sinfonia"]["stacks"] = 1500
        character["inventory"].append({"id": "pocao", "name": "Poção"})
        response = await client.put(api_url, json=character)
        assert response.status_code == 200

    async with app.test_app() as running_app:
        response = await running_app.test_client().get(api_url)
        saved = await response.get_json()
        assert saved["sinfonia"]["stacks"] == 1500
        assert saved["inventory"] == character["inventory"]
