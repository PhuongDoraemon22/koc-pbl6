"""Build a small upload bundle from an explicit list of AI source files."""

import argparse
import json
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE_FILES = (
    "packages/ai_core/__init__.py",
    "packages/ai_core/__main__.py",
    "packages/ai_core/datasets.py",
    "packages/ai_core/remote.py",
    "packages/ai_core/training.py",
    "packages/ai_core/smoke.py",
    "packages/ai_core/requirements.txt",
)
NOTEBOOK = "docs/notebooks/content_category_colab.ipynb"
SUITE_NOTEBOOK = "docs/notebooks/koc_ai_vietnam_colab.ipynb"
SUITE_FILES = SOURCE_FILES + (
    "packages/ai_core/vietnamese.py",
    "packages/ai_core/portable.py",
    "packages/ai_core/runtime.py",
    "packages/ai_core/planning.py",
    "packages/ai_core/suite.py",
    "packages/ai_core/forecasting.py",
)


def build_suite_bundle(output_dir, *, root=ROOT):
    root, output_dir = Path(root), Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    archive_path = output_dir / "koc-ai-source.zip"
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in SUITE_FILES:
            archive.write(root / name, arcname=name)
    notebook_copy = output_dir / Path(SUITE_NOTEBOOK).name
    shutil.copyfile(root / SUITE_NOTEBOOK, notebook_copy)
    return {"notebook": str(notebook_copy.resolve()), "source_bundle": str(archive_path.resolve())}


def build_bundle(output_dir, *, root=ROOT):
    root, output_dir = Path(root), Path(output_dir)
    sources = [root / name for name in SOURCE_FILES]
    notebook = root / NOTEBOOK
    if not all(path.is_file() for path in [*sources, notebook]):
        raise FileNotFoundError("Thiếu mã nguồn AI hoặc notebook Colab trong repo.")
    output_dir.mkdir(parents=True, exist_ok=True)
    archive_path = output_dir / "ai-core-colab.zip"
    with zipfile.ZipFile(
        archive_path, "w", compression=zipfile.ZIP_DEFLATED
    ) as archive:
        for name, path in zip(SOURCE_FILES, sources):
            archive.write(path, arcname=name)
    notebook_copy = output_dir / Path(NOTEBOOK).name
    shutil.copyfile(notebook, notebook_copy)
    return {
        "notebook": str(notebook_copy.resolve()),
        "source_bundle": str(archive_path.resolve()),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Chuẩn bị notebook và mã AI để upload lên Colab."
    )
    parser.add_argument("--output-dir", type=Path, default=ROOT / "test-results/colab")
    parser.add_argument("--vietnam-suite", action="store_true")
    args = parser.parse_args(argv)
    print(json.dumps((build_suite_bundle if args.vietnam_suite else build_bundle)(args.output_dir), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
