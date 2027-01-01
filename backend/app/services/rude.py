"""Words that nobody should be called by, and no name should hold (contract 14.2).

Only whole words count, because many of them are also inside ordinary ones: a name is not
refused for a few letters. The few that are in no other word are looked for everywhere.
The list is short on purpose; what it does not know is reported like anything else.
"""

from __future__ import annotations

import re

from app.core.arabic import fold, phrase

_WORDS = """
كلب كلبة كلاب جرو حمار حمارة حمير بهيم بهيمة بهايم خنزير خنزيرة خنازير حقير حقيرة واطي واطية
نذل نذلة سافل سافلة سفلة وسخ وسخة قذر قذرة غبي غبية أغبياء أهبل هبلة أجدب جدبة معتوه متخلف متخلفة
منحط منحطة حثالة زبالة حرامي حرامية نصاب نصابة كذاب كذابة خاين خائن عاهرة عاهر داعرة قحبة قحاب
قواد ديوث عرص عرصة معرص لوطي خول مخنث منيك منيكة نيك نايك انيك كس كسك كسها طيز طيزي زب زبي
زق خرا خرى خرة خراء شخاخ لعين لعنة ملعون ملعونة يلعن كافر كافرة كفار مرتد إرهابي إرهابية
داعشي دواعش شبيح شبيحة
fuck fuk fck shit shitty bullshit ass asshole arse bastard bitch slut whore cunt twat prick wanker
dickhead pussy penis porn sex sexy nigger nigga faggot fag retard retarded idiot moron stupid
terrorist nazi hitler isis
khara 5ara manyak manyok manyouk kahba sharmouta 3ars 3rs 7mar 7mara ibn-kalb zbale
"""
_ANYWHERE = (
    "شرموط شراميط منيوك منايك كسمك كسختك كسامك ابنالكلب ابنالحرام ابنحرام بنتالكلب"
    " fuck motherf bitch asshole nigger faggot whore sharmout sharmut sharmoot kosomak kosomk"
)
_LOOKALIKES = str.maketrans("013457@$!", "oieastasi")
_AGAIN = re.compile(r"(.)\1{2,}")
_RUDE = frozenset(phrase(word).replace(" ", "") for word in _WORDS.split())
_PARTS = tuple(fold(word) for word in _ANYWHERE.split())


def _spellings(word: str) -> tuple[str, str]:
    """A letter that somebody leans on counts once, or twice."""
    return _AGAIN.sub(r"\1", word), _AGAIN.sub(r"\1\1", word)


def is_rude(text: str) -> bool:
    plain = fold(text)
    # Also with something between the letters, or digits and signs instead of them.
    joined = "".join(re.findall(r"\w", plain.replace("_", "")))
    signs = re.sub(r"[^\w]|_", "", plain.translate(_LOOKALIKES))
    words = phrase(text).split()
    words += phrase(plain.translate(_LOOKALIKES)).split()
    words += [word.removeprefix("يا") for word in words] + [joined, signs]
    whole = _spellings(joined) + _spellings(signs)
    return not _RUDE.isdisjoint(form for word in words for form in _spellings(word)) or any(
        part in word for part in _PARTS for word in whole
    )
