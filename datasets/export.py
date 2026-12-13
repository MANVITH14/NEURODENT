"""Export one owner's reviewed manual studies for independent annotation QA."""

import argparse, csv, json, getpass
from pathlib import Path
from argon2 import PasswordHasher
from backend.database import Session, User, Study, Artifact


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    with Session() as db:
        user = (
            db.query(User)
            .filter_by(email=input("Account email: ").strip().lower())
            .one()
        )
        PasswordHasher().verify(user.password, getpass.getpass("Account password: "))
        dest = args.destination
        dest.mkdir(parents=True, exist_ok=False, mode=0o700)
        with (dest / "inventory.csv").open("x", newline="", encoding="utf8") as f:
            writer = csv.writer(f)
            writer.writerow(
                ["image", "annotation", "format", "patient", "split", "mask"]
            )
            for study in db.query(Study).filter_by(owner=user.id):
                if not study.annotation:
                    continue
                image = dest / (study.id + ".png")
                anno = dest / (study.id + ".json")
                image.write_bytes(db.get(Artifact, (study.id, "original")).data)
                anno.write_text(json.dumps(study.annotation))
                writer.writerow([image, anno, "manual", study.code, "", ""])


if __name__ == "__main__":
    main()
