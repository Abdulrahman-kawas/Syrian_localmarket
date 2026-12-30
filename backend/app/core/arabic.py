"""Arabic text folding for search. Python twin of the SQL functions in migration 0003.

Listings are indexed by the SQL functions ``ar_fold`` / ``ar_tokens``; queries are
built here. Both sides must agree on every character, and
``tests/test_arabic.py`` checks that against a real database with random input.
"""

from __future__ import annotations

import re
import unicodedata

# Marks that carry no meaning for search: tashkeel, superscript alef, tatweel, the
# standalone hamza, and invisible direction / joiner characters.
STRIP_CLASS = (
    "\u0610-\u061a\u0621\u0640\u064b-\u065f\u0670\u06d6-\u06ed"
    "\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff"
)
# Letters people swap freely, plus Persian forms and both sets of eastern digits.
FOLD_FROM = (
    "\u0622\u0623\u0625\u0671\u0649\u0629\u0624\u0626\u06a9\u06cc\u06c1"
    "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669"
    "\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9"
)
FOLD_TO = (
    "\u0627\u0627\u0627\u0627\u064a\u0647\u0648\u064a\u0643\u064a\u0647" "0123456789" "0123456789"
)
# Everything that counts as part of a word (before folding).
WORD_CLASS = (
    "0-9A-Za-z\u00c0-\u00d6\u00d8-\u00f6\u00f8-\u00ff"
    "\u0622-\u063a\u0641-\u064a\u0660-\u0669\u0671-\u06d3\u06d5\u06f0-\u06f9"
)
MAX_TOKEN = 64

_STRIP_RE = re.compile(f"[{STRIP_CLASS}]")
_SPLIT_RE = re.compile(f"[^{WORD_CLASS}]+")
_FOLD_TABLE = str.maketrans(FOLD_FROM, FOLD_TO)
_ASCII_LOWER = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")
# "the", optionally glued to and / so / with / like, or "for the" (lil-). It is looked for
# before folding, while the hamza still tells "the milk" (al-halib) from dairy (alban).
_ARTICLE_RE = re.compile(
    "^(?:[\u0648\u0641\u0628\u0643]?[\u0627\u0671]\u0644|\u0644\u0644)(?=.{2})"
)


def _strip(text: str) -> str:
    return _STRIP_RE.sub("", unicodedata.normalize("NFKC", text))


def _fold_letters(text: str) -> str:
    return text.translate(_FOLD_TABLE).translate(_ASCII_LOWER)


def fold(text: str) -> str:
    """Fold spelling variants so that equal words compare equal."""
    return _fold_letters(_strip(text))


def _word_forms(text: str) -> list[tuple[str, str]]:
    """Every word, folded, paired with itself minus a leading 'the'."""
    words = [w[:MAX_TOKEN] for w in _SPLIT_RE.split(_strip(text)) if w]
    return [(_fold_letters(w), _fold_letters(_ARTICLE_RE.sub("", w))) for w in words]


def phrase(text: str) -> str:
    """The words in their order, folded and without articles: two texts that a person would
    call the same name give the same phrase."""
    return " ".join(bare for _, bare in _word_forms(text))


def tokens(text: str) -> set[str]:
    """Index terms: every word as written, plus the word without a leading 'the'."""
    return {form for pair in _word_forms(text) for form in pair}


# Different words for the same food, folded. Only the query knows them, so the list may
# grow without rebuilding the index.
_SAME_FOOD = (
    ("رز", "ارز"),  # ruzz, aruzz: rice
    ("بندوره", "طماطم"),  # tomatoes
    ("بطاطا", "بطاطس"),  # potatoes
    ("فروج", "دجاج"),  # chicken
)
_OTHER_NAMES = {word: group for group in _SAME_FOOD for word in group}


def search_query(text: str, max_terms: int = 6) -> str | None:
    """A ``tsquery`` literal that prefix-matches every word, or None if none is left.

    Each word matches with or without its article, so "the bread" finds "bread", and
    "alban" typed without its hamza still finds dairy. Other names of a food match too.
    """
    terms: list[str] = []
    for word, bare in _word_forms(text)[:max_terms]:
        forms = list(
            dict.fromkeys((word, bare, *_OTHER_NAMES.get(word, ()), *_OTHER_NAMES.get(bare, ())))
        )
        # Words contain only WORD_CLASS characters, so quoting cannot be escaped.
        alternatives = " | ".join(f"'{form}':*" for form in forms)
        terms.append(f"({alternatives})" if len(forms) > 1 else alternatives)
    return " & ".join(terms) or None
