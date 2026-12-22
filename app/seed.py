import argparse
import json
from pathlib import Path

from sqlalchemy import Table, or_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db import session_factory
from app.models import Dish, Restaurant


def load_rows(directory: Path, table: Table) -> list[dict]:
    path = directory / f"{table.name}.json"
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"{path.name} must contain a non-empty array.")

    fields = set(table.columns.keys())
    seen = set()
    for position, row in enumerate(rows, start=1):
        if not isinstance(row, dict) or row.keys() != fields:
            raise ValueError(f"{path.name} row {position} has unexpected fields.")
        for column in table.columns:
            value = row[column.name]
            expected = column.type.python_type
            if type(value) is not expected and not (expected is float and type(value) is int):
                raise ValueError(f"{path.name} row {position} has an invalid {column.name} type.")
            if expected is list and any(type(item) is not str for item in value):
                raise ValueError(f"{path.name} row {position} must contain string allergen labels.")
        if not row["id"] or row["id"] in seen:
            raise ValueError(f"{path.name} row {position} has an empty or duplicate ID.")
        seen.add(row["id"])
    return sorted(rows, key=lambda row: row["id"])


def upsert_rows(db: Session, table: Table, rows: list[dict]) -> None:
    statement = insert(table)
    updates = {column.name: statement.excluded[column.name] for column in table.columns if column.name != "id"}
    statement = statement.on_conflict_do_update(
        index_elements=[table.c.id],
        set_=updates,
        where=or_(*(table.c[name].is_distinct_from(value) for name, value in updates.items())),
    )
    db.execute(statement, rows)


def seed_catalogue(db: Session, directory: Path) -> tuple[int, int]:
    restaurants = load_rows(directory, Restaurant.__table__)
    dishes = load_rows(directory, Dish.__table__)
    restaurant_ids = {row["id"] for row in restaurants}
    if any(row["restaurant_id"] not in restaurant_ids for row in dishes):
        raise ValueError("A dish refers to a restaurant absent from the import.")
    with db.begin():
        upsert_rows(db, Restaurant.__table__, restaurants)
        upsert_rows(db, Dish.__table__, dishes)
    return len(restaurants), len(dishes)


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the official Twiggy Genie JSON catalogue.")
    parser.add_argument("--data-dir", type=Path, default=Path("data/raw"))
    args = parser.parse_args()
    with session_factory()() as db:
        restaurants, dishes = seed_catalogue(db, args.data_dir)
    print(f"Processed {restaurants} restaurants and {dishes} dishes.")


if __name__ == "__main__":
    main()
