"""Search that forgives spelling. The index is built by SQL and the query by Python, so
both must agree on every character."""

from __future__ import annotations

import random

import pytest
from sqlalchemy import bindparam, text

from app.core import arabic
from tests.conftest import requires_db

_ARABIC = "".join(map(chr, range(0x0600, 0x0700)))
_LATIN = "".join(map(chr, range(0x20, 0x7F))) + "".join(map(chr, range(0xA0, 0x180)))
# Ligatures and joined shapes, which some keyboards and copied texts contain.
_SHAPES = "".join(map(chr, range(0xFB50, 0xFBB2))) + "".join(map(chr, range(0xFE80, 0xFEFD)))
_INVISIBLE = "\u200b\u200c\u200d\u200e\u200f\u202b\u2067\ufeff\n\t"
_ALPHABETS = (_ARABIC, _ARABIC + " ", "الوبكلفـًَّ آأإةىئؤ", _LATIN, _SHAPES + _INVISIBLE + " ")


def _texts(count: int) -> list[str]:
    rng = random.Random(20261228)  # noqa: S311 - the same texts in every run
    return [
        "".join(rng.choices(rng.choice(_ALPHABETS), k=rng.randint(0, 40))) for _ in range(count)
    ]


@requires_db
def test_sql_and_python_agree(db) -> None:
    texts = _texts(4_000)
    query = text(
        "SELECT ar_fold(t), tsvector_to_array(ar_tokens(t))"
        " FROM unnest(:texts) WITH ORDINALITY AS x(t, n) ORDER BY n"
    ).bindparams(bindparam("texts", value=texts))
    rows = db.execute(query).all()
    assert len(rows) == len(texts)
    for source, (folded, words) in zip(texts, rows, strict=True):
        assert folded == arabic.fold(source), ascii(source)
        assert set(words) == arabic.tokens(source), ascii(source)


def _found(db, title: str, typed: str) -> bool:
    query = arabic.search_query(typed)
    assert query is not None
    return bool(
        db.scalar(
            text("SELECT ar_tokens(:title) @@ CAST(:q AS tsquery)"), {"title": title, "q": query}
        )
    )


@requires_db
@pytest.mark.parametrize(
    ("title", "typed"),
    [
        ("أرز بحليب", "ارز"),
        ("أرز بحليب", "رز"),
        ("رز وبازلا", "الأرز"),
        ("كبّة لبنيّة", "كبه"),
        ("خبز عربي", "الخبز"),
        ("الخبز العربي", "خبز"),
        ("ألبان وأجبان", "البان"),
        ("بندورة بلدية", "طماطم"),
        ("فروج مشوي", "دجاج"),
        ("شوربة عدس", "شورب"),
        ("مربى مشمش ٢٥٠ غرام", "250"),
        ("Fresh Bread", "bread"),
        ("خــبــز", "خبز"),
    ],
)
def test_the_same_food_however_it_is_written(db, title: str, typed: str) -> None:
    assert _found(db, title, typed)


@requires_db
@pytest.mark.parametrize(
    ("title", "typed"),
    [("حليب طازج", "البان"), ("خبز عربي", "خبز صاج"), ("تفاح", "بفاح")],
)
def test_other_food_is_not_found(db, title: str, typed: str) -> None:
    assert not _found(db, title, typed)


@requires_db
@pytest.mark.parametrize("typed", ["'", "خبز' | '", "a & !b", ":*", "\\", "خبز:*A", "<->"])
def test_no_input_breaks_the_query(db, typed: str) -> None:
    query = arabic.search_query(typed)
    if query is not None:
        db.scalar(text("SELECT CAST(:q AS tsquery)::text"), {"q": query})


def test_nothing_to_look_for() -> None:
    assert arabic.search_query("  ،؟! ") is None
    assert arabic.search_query("") is None
