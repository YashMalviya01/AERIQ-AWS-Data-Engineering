"""Make Athena AWS profile defaults Lambda-compatible."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

ATHENA = ROOT / "src" / "processing" / "athena"

FILES = [
    ATHENA / "silver_etl.py",
    ATHENA / "gold_etl.py",
    ATHENA / "validate_silver.py",
    ATHENA / "validate_gold.py",
    ROOT / "scripts" / "athena" / "test_silver_sql.py",
]

IMPORT = (
    "from src.processing.runtime.config "
    "import DEFAULT_AWS_PROFILE\n"
)


def main():

    for path in FILES:

        original = path.read_text()

        updated = original.replace(
            'default="aeriq"',
            "default=DEFAULT_AWS_PROFILE",
        )

        if updated == original:
            print(f"SKIPPED: {path.name}")
            continue

        if IMPORT not in updated:

            lines = updated.splitlines(
                keepends=True
            )

            for index, line in enumerate(lines):

                if line.startswith(
                    ("import ", "from ")
                ):
                    lines.insert(index, IMPORT)
                    break

            updated = "".join(lines)

        path.write_text(updated)

        print(f"UPDATED: {path.name}")

    print("\nAWS profile migration completed.")


if __name__ == "__main__":
    main()