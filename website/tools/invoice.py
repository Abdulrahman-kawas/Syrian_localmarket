"""The two sample invoices of the website (market/demo.js), drawn by the server's own code.

From the folder ``backend``, with its environment:  python ../website/tools/invoice.py
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

WEBSITE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WEBSITE.parent / "backend"))

from app.invoice.sheet import Paper, draw  # noqa: E402

CODE = "SAMPLELAMMA22345"
AT = datetime(2026, 12, 28, 15, 20, tzinfo=UTC)
CONTENT = {
    "seller": {
        "name": "حلويات الورد",
        "shop": True,
        "address_note": "شارع الياسمين، بناء 24، جنب الجامع",
        "area": {"ar": "الإنشاءات، حمص", "en": "Al-Inshaat, Homs"},
        "phone": None,
        "register_no": "00000",
        "tax_no": "000-000-000",
    },
    "buyer": {"name": "أحمد", "tax_no": None},
    "lines": [
        {
            "title": "كنافة نابلسية",
            "quantity": 3,
            "unit": "كيلو",
            "unit_price": "420.00",
            "list_price": "700.00",
            "amount": "1260.00",
        }
    ],
    "delivery_fee": "25.00",
    "record_no": "DI-7W0X-90",
    "at": AT.isoformat(),
    "way": "delivery",
    "pay": "cash",
    "pay_ref": None,
}
PAPER = Paper(
    document="invoice",
    number="000012",
    code=CODE,
    link=f"https://lamma.example/offers.html#receipt={CODE}",
    total=Decimal("1285.00"),
    issued_at=AT,
    voided_at=None,
    void_reason=None,
    sample=True,
)

if __name__ == "__main__":
    folder = WEBSITE / "sample"
    folder.mkdir(exist_ok=True)
    for lang in ("ar", "en"):
        (folder / f"invoice-{lang}.pdf").write_bytes(draw(CONTENT, PAPER, lang))
