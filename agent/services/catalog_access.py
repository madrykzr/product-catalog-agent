"""One safe door into the third party CatalogService.

Why this file exists (findings from verify_catalog.py):
  * get_product() hands out the live record, so we always return a COPY.
  * "Electricals" and "Electrical" are the same category typed two ways.
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

KIT_DIR = Path(__file__).resolve().parents[2] / "product-catalog-kit"
if str(KIT_DIR) not in sys.path:
    sys.path.insert(0, str(KIT_DIR))

from catalog import CatalogService, ProductNotFound  # noqa: E402

__all__ = ["Catalog", "ProductNotFound", "KIT_DIR"]

CATEGORY_FIXES = {"Electricals": "Electrical"}


class Catalog:
    def __init__(self) -> None:
        self._service = CatalogService()

    @staticmethod
    def _clean(row: dict) -> dict:
        row = copy.deepcopy(row)
        row["code"] = row["code"].strip()
        row["category"] = CATEGORY_FIXES.get(row["category"], row["category"])
        return row

    def all_products(self) -> list[dict]:
        return [self._clean(r) for r in self._service.all_products()]

    def get(self, product_id: str) -> dict:
        """Raises ProductNotFound for an unknown id."""
        return self._clean(self._service.get_product(str(product_id).strip().upper()))

    def categories(self) -> list[str]:
        return sorted({r["category"] for r in self.all_products()})
