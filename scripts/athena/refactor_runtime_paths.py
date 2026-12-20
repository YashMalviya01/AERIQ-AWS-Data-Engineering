"""Migrate Athena processing to shared runtime paths."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

ATHENA = ROOT / "src" / "processing" / "athena"

FILES = [
    ATHENA / "silver_etl.py",
    ATHENA / "gold_etl.py",
    ATHENA / "validate_silver.py",
    ATHENA / "validate_gold.py",
    ATHENA / "bronze_catalog.py",
    ROOT / "scripts" / "athena" / "test_silver_sql.py",
]

IMPORT = (
    "from src.processing.runtime.config "
    "import OUTPUT_DIR, SQL_ROOT\n"
)

REPLACEMENTS = {
    'OUTPUT_DIR = ROOT / "data" / "processing"': "",
    'SQL_DIR = ROOT / "sql" / "athena" / "silver"':
        'SQL_DIR = SQL_ROOT / "silver"',
    'SQL_DIR = ROOT / "sql" / "athena" / "gold"':
        'SQL_DIR = SQL_ROOT / "gold"',
    'SQL_DIR = Path("sql/athena/bronze")':
        'SQL_DIR = SQL_ROOT / "bronze"',
    "output.relative_to(ROOT)": "output",
}


def main():
    for path in FILES:
        original = path.read_text()
        updated = original

        for old, new in REPLACEMENTS.items():
            updated = updated.replace(old, new)

        if updated == original:
            print(f"SKIPPED: {path.name}")
            continue

        if IMPORT not in updated:
            lines = updated.splitlines(keepends=True)

            for index, line in enumerate(lines):
                if line.startswith(("import ", "from ")):
                    lines.insert(index, IMPORT)
                    break

            updated = "".join(lines)

        path.write_text(updated)

        print(f"UPDATED: {path.name}")

    print("\nRuntime path migration completed.")


if __name__ == "__main__":
    main()