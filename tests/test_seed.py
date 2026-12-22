import json
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Dish, Restaurant
from app.seed import seed_catalogue

DATA = Path(__file__).resolve().parents[1] / "data" / "raw"


def test_official_catalogue_import_is_exact_and_repeatable(test_engine, tmp_path):
    if not all((DATA / name).is_file() for name in ("restaurants.json", "dishes.json")):
        pytest.skip("Extract the official restaurant and dish JSON files to data/raw.")
    tables = (Restaurant.__table__, Dish.__table__)
    originals = {
        table.name: json.loads((DATA / f"{table.name}.json").read_text(encoding="utf-8"))
        for table in tables
    }
    with Session(test_engine) as db:
        assert seed_catalogue(db, DATA) == (120, 3000)
        assert seed_catalogue(db, DATA) == (120, 3000)

    with Session(test_engine) as db:
        for table, count in zip(tables, (120, 3000), strict=True):
            rows = db.execute(select(table)).mappings().all()
            assert len(rows) == count
            by_id = {row["id"]: row for row in rows}
            if not all(by_id.get(row["id"]) == row for row in originals[table.name]):
                pytest.fail(f"Imported {table.name} values differ from the official data.")

    restaurants = originals["restaurants"]
    dishes = originals["dishes"]
    (tmp_path / "restaurants.json").write_text(json.dumps([restaurants[0] | {"name": "Changed"}]))
    matching = next(row for row in dishes if row["restaurant_id"] == restaurants[0]["id"])
    (tmp_path / "dishes.json").write_text(json.dumps([matching | {"price": -1}]))
    with Session(test_engine) as db:
        with pytest.raises(IntegrityError):
            seed_catalogue(db, tmp_path)
        assert db.get(Restaurant, restaurants[0]["id"]).name == restaurants[0]["name"]
