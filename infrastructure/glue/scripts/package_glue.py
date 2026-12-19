from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[3]

OUTPUT_DIR = ROOT / "infrastructure/glue/dist"

OUTPUT_FILE = OUTPUT_DIR / "aeriq_processing.zip"


def main():
    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    files = [
        ROOT / "src/__init__.py",
        *sorted(
            (ROOT / "src/processing").rglob("*.py")
        ),
    ]

    with ZipFile(
        OUTPUT_FILE,
        mode="w",
        compression=ZIP_DEFLATED,
    ) as archive:

        for file in files:

            relative_path = file.relative_to(ROOT)

            archive.write(
                file,
                arcname=relative_path.as_posix(),
            )

            print(f"[PACKAGED] {relative_path}")

    with ZipFile(OUTPUT_FILE) as archive:

        corrupted_file = archive.testzip()

        if corrupted_file:
            raise RuntimeError(
                f"Corrupted ZIP entry: {corrupted_file}"
            )

    print("\nGLUE PACKAGE SUMMARY")
    print("=" * 60)
    print(f"Archive: {OUTPUT_FILE}")
    print(f"Python files: {len(files)}")
    print(
        f"Size: {OUTPUT_FILE.stat().st_size / 1024:.2f} KB"
    )
    print("Status: SUCCESS")


if __name__ == "__main__":
    main()