"""Download Argos Translate offline models for adversary state-media languages.

Pulls models for ru, zh, ko, fa → en, vendoring them under
data/translation/ for air-gap-friendly use. Idempotent.

Usage:
    python scripts/fetch_translation_models.py [--force]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TRANSLATION_DIR = REPO_ROOT / "data" / "translation"

LANG_PAIRS = [
    ("ru", "en"),
    ("zh", "en"),
    ("ko", "en"),
    ("fa", "en"),
]


def fetch_pair(src: str, tgt: str, force: bool) -> None:
    import argostranslate.package as ap

    marker = TRANSLATION_DIR / f".installed_{src}_{tgt}"
    if marker.exists() and not force:
        print(f"[translate] {src}->{tgt} already installed, skipping")
        return

    print(f"[translate] updating package index")
    ap.update_package_index()
    available = ap.get_available_packages()
    pkg = next(
        (p for p in available if p.from_code == src and p.to_code == tgt),
        None,
    )
    if pkg is None:
        print(f"[translate] WARNING: no Argos package for {src}->{tgt}; skipping")
        return

    print(f"[translate] downloading {src}->{tgt}")
    download_path = pkg.download()
    print(f"[translate] installing {src}->{tgt} from {download_path}")
    ap.install_from_path(download_path)
    marker.touch()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="reinstall even if present")
    args = parser.parse_args(argv)

    TRANSLATION_DIR.mkdir(parents=True, exist_ok=True)

    try:
        import argostranslate.package  # noqa: F401
    except ImportError:
        print("[translate] argostranslate not installed. Install dev deps first:")
        print("           pip install -e .")
        return 1

    for src, tgt in LANG_PAIRS:
        fetch_pair(src, tgt, force=args.force)

    print("[translate] done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
