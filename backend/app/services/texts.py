"""Words the server itself sends to people: codes and push notifications."""

from __future__ import annotations

from html import escape
from typing import Any

from app.core.config import settings

# notice type -> language -> (title, body). ``{title}`` is the offer, ``{name}`` a first name.
_PUSH: dict[str, dict[str, tuple[str, str]]] = {
    "claim_new": {
        "ar": ("حجز جديد", "{name} حجز: {title}"),
        "en": ("New claim", "{name} claimed: {title}"),
    },
    "claim_awaiting": {
        "ar": ("في حدا ناطر جوابك", "{name} بدو: {title}. اقبل أو اعتذر."),
        "en": ("Someone is waiting for you", "{name} would like: {title}. Accept or decline."),
    },
    "claim_accepted": {
        "ar": ("انقبل طلبك", "{title}: العنوان صار عندك بالتطبيق."),
        "en": ("Your request was accepted", "{title}: the address is now in the app."),
    },
    "claim_declined": {
        "ar": ("ما زبطت هالمرة", "{title}: صاحبها اعتذر. في غيرها قريب منك."),
        "en": ("Not this time", "{title}: the giver declined. There is more near you."),
    },
    "claim_lapsed": {
        "ar": ("ما إجا جواب", "{title}: ما حدا رد بالوقت. فيك تطلب غيرها."),
        "en": ("No answer came", "{title}: nobody answered in time. You can ask for another."),
    },
    "claim_cancelled": {
        "ar": ("انلغى الحجز", "{title}"),
        "en": ("Claim cancelled", "{title}"),
    },
    "claim_expired": {
        "ar": ("خلص وقت الحجز", "{title}: ما صار التسليم بالوقت."),
        "en": ("The claim ran out", "{title}: it was not picked up in time."),
    },
    "handover_done": {
        "ar": ("تم التسليم", "{title}. صحتين وهنا."),
        "en": ("Handed over", "{title}. Enjoy your meal."),
    },
    "attest_needs_confirm": {
        "ar": ("أكّد لو سمحت", "{title}: الطرف التاني قال إنو صار التسليم. صح؟"),
        "en": ("Please confirm", "{title}: the other side says it was handed over. Is that right?"),
    },
    "handover_disputed": {
        "ar": ("في خلاف على تسليم", "{title}: الطرف التاني قال إنو ما صار."),
        "en": ("A handover is disputed", "{title}: the other side says it did not happen."),
    },
    "giver_absent": {
        "ar": ("إجا حدا وما لقاك", "{title}: انلغى الحجز ووقفنا العرض."),
        "en": ("Someone came and you were not there", "{title}: the claim has ended."),
    },
    "listing_paused": {
        "ar": ("وقفنا عرضك مؤقتاً", "{title}: ما رديت على طلبين. رجّعه لما تكون موجود."),
        "en": (
            "Your offer is paused",
            "{title}: two requests went unanswered. Resume when you are back.",
        ),
    },
    "listing_frozen": {
        "ar": ("تجمّد عرضك", "{title}: في بلاغ عم نتأكد منه."),
        "en": ("Your offer is frozen", "{title}: we are checking a report."),
    },
    "verification_verified": {
        "ar": ("صار عندك علامة موثّق", "تأكدنا وصارت العلامة ظاهرة للكل."),
        "en": ("You are verified", "We checked, and everybody can see the mark now."),
    },
    "verification_rejected": {
        "ar": ("بخصوص التوثيق", "{reason}"),
        "en": ("About your verification", "{reason}"),
    },
    # A verified business asked to stand somewhere else; its mark stays either way.
    "move_verified": {
        "ar": ("المكان الجديد انقبل", "{name} صار عالخريطة بمكانه الجديد."),
        "en": ("Your new place is on the map", "{name} now stands at its new place."),
    },
    "move_rejected": {
        "ar": ("المكان الجديد بدو توضيح", "{name} ضل محله وموثّق متل ما هو. {reason}"),
        "en": ("About your new place", "{name} stays where it was, and verified. {reason}"),
    },
    "verify_reminder": {
        "ar": ("وثّق محلك", "{name}: لتضل تنشر عروض. الأيام الباقية: {days_left}."),
        "en": (
            "Get your business verified",
            "{name}: to go on posting offers. Days left: {days_left}.",
        ),
    },
    "paid_shop_asked": {
        "ar": ("مدفوع لغيرك", "{name} حابب يدفع عن غيره: {title}. قدّيش السعر؟"),
        "en": ("Paid for somebody else", "{name} would like to pay for: {title}. How much is it?"),
    },
    "paid_shop_agreed": {
        "ar": ("مدفوع لغيرك", "{name} رح يدفع عن غيره: {title}."),
        "en": ("Paid for somebody else", "{name} is going to pay for: {title}."),
    },
    "paid_shop_sent": {
        "ar": ("شوف حسابك", "{name} بيقول دفع: {title}. إذا وصلت، اضغط وصلت."),
        "en": ("Look at your account", "{name} says it is paid: {title}. Confirm once it arrived."),
    },
    "paid_shop_cancelled": {
        "ar": ("مدفوع لغيرك", "{name} غيّر رأيه: {title}."),
        "en": ("Paid for somebody else", "{name} changed their mind: {title}."),
    },
    "paid_shop_left": {
        "ar": ("في حصص لسا ناطرة", "{title}: خلص وقت العرض وباقي {left} مدفوعين. نزّلهم من جديد."),
        "en": (
            "Portions are still waiting",
            "{title}: {left} paid portions are left. Put them up again.",
        ),
    },
    "paid_payer_agreed": {
        "ar": ("المحل وافق", "{name}: {title}. السعر وطرق الدفع صاروا عندك."),
        "en": ("The shop agreed", "{name}: {title}. You can see the price and how to pay."),
    },
    "paid_payer_declined": {
        "ar": ("ما زبطت هالمرة", "{name} اعتذر عن: {title}."),
        "en": ("Not this time", "{name} declined: {title}."),
    },
    "paid_payer_missing": {
        "ar": ("لسا ما وصلت", "{name} ما لقى المبلغ عنده لسا: {title}."),
        "en": ("Not there yet", "{name} has not found the payment yet: {title}."),
    },
    "paid_payer_received": {
        "ar": ("وصلت، يسلمو", "{name} عرض يلي دفعت حقه: {title}."),
        "en": ("It arrived, thank you", "{name} put up what you paid for: {title}."),
    },
    "paid_payer_returned": {
        "ar": ("المبلغ رجع", "{name} بيقول رجّعلك حق: {title}."),
        "en": ("The money came back", "{name} says you got it back for: {title}."),
    },
    "wait_new": {
        "ar": ("حدا ناطر دوره", "{name} ناطر دوره على {title}."),
        "en": ("Somebody is in line", "{name} is waiting for {title}."),
    },
    "turn_ready_reserved": {
        "ar": ("إجا دورك", "{title} صار محجوز إلك."),
        "en": ("It is your turn", "{title} is reserved for you now."),
    },
    "turn_ready_awaiting_giver": {
        "ar": ("إجا دورك", "{title}: بانتظار موافقة صاحب العرض."),
        "en": ("It is your turn", "{title}: waiting for a yes from the giver."),
    },
    "turn_over": {
        "ar": ("خلص الدور", "{title}: ما عاد متاح هالمرة."),
        "en": ("The line is over", "{title} is not available any more."),
    },
    "shop_news": {
        "ar": ("جديد بـ{name}", "{title}"),
        "en": ("New at {name}", "{title}"),
    },
    "shipping_changed": {
        "ar": ("تغيّر الشحن", "{title}: الشحن صار مع {company}. العنوان عندك بالحجز."),
        "en": ("Shipping has changed", "{title}: it goes with {company} now."),
    },
    "shipping_sent": {
        "ar": ("غرضك صار مع شركة الشحن", "{title} مع {company}. لما يوصلك اضغط وصلتني."),
        "en": ("On its way", "{title} is with {company}. Tell us once you have it."),
    },
    "shipping_returned": {
        "ar": ("رجع لعند صاحبه", "{title}: {company} رجّعته لصاحب العرض."),
        "en": ("It went back", "{title}: {company} brought it back to the giver."),
    },
    "shipping_late": {
        "ar": ("وقت الشحن مرّ", "{title} ما وصل لـ{company} بالوقت، فالحجز سكّر."),
        "en": ("Not shipped in time", "{title} did not reach {company} in time. It is closed."),
    },
    "shipping_ask": {
        "ar": ("وصلك الغرض؟", "{title} مع {company} من أسبوع. خبّرنا إذا وصلك."),
        "en": ("Did it arrive?", "{title} has been with {company} for a week. Tell us."),
    },
    # Neutral on purpose: no name of a business and no cause (contract section 7).
    "food_hold": {
        "ar": ("استنى شوي", "في بلاغ عم نتأكد منه على غرض أخدته. لا تاكل منه لحد ما نخبرك."),
        "en": (
            "Please wait",
            "We are checking a report about something you collected. Do not eat it until we "
            "tell you.",
        ),
    },
    "food_warning": {
        "ar": ("لا تاكل منه", "{title}: لا تاكل منه. التفاصيل بالتطبيق."),
        "en": ("Do not eat it", "{title}: please do not eat it. Details are in the app."),
    },
    "food_clear": {
        "ar": ("كلشي تمام", "{title}: تأكدنا، فيك تاكل منه."),
        "en": ("All clear", "{title}: we checked, it is fine to eat."),
    },
    "phone_moved": {
        "ar": ("رقمك صار لحساب تاني", "حدا أثبت إنو الرقم إلو. ضيف رقم جديد من حسابك."),
        "en": ("Your number moved", "Someone proved that the number is theirs."),
    },
    "message_new": {
        "ar": ("رسالة جديدة", "{name}: عن {title}"),
        "en": ("New message", "{name}: about {title}"),
    },
}


class _Blank(dict[str, Any]):
    def __missing__(self, key: str) -> str:
        return ""


def push(kind: str, locale: str, data: dict[str, Any]) -> tuple[str, str]:
    if kind == "verification_result":
        kind = f"{'move' if data.get('move') else 'verification'}_{data['state']}"
    elif kind in ("paid_shop", "paid_payer", "turn_ready"):
        kind = f"{kind}_{data['state']}"
    elif kind == "shipping":
        kind = f"shipping_{data['state']}"
        data = {**data, "company": data.get(f"company_{locale}", "")}
    title, body = _PUSH[kind]["en" if locale == "en" else "ar"]
    if kind == "shop_news" and (more := data.get("count", 1) - 1):
        body += f", and {more} more" if locale == "en" else f"، ومعه {more} كمان"
    if note := data.get(f"note_{locale}"):
        body = str(note)
    return title.format_map(_Blank(data)), body.format_map(_Blank(data))


_WHY_EN = {
    "sign_in": "Your code to sign in",
    "verify": "Your sign-up code",
    "reset": "Your code for a new password",
}
_WHY_AR = {"sign_in": "رمز الدخول", "verify": "رمز التسجيل", "reset": "رمز كلمة السر الجديدة"}


def code_email(locale: str, purpose: str, code: str) -> tuple[str, str]:
    """Subject and text. The code is on a line of its own, easy to copy in both scripts."""
    if locale == "en":
        why = _WHY_EN[purpose]
        return (
            f"{why}: {code}",
            f"{why} for {settings.app_name_en}:\n\n{code}\n\n"
            "It works for 10 minutes. We never ask for it by phone or message.\n"
            "If this was not you, ignore this e-mail.\n",
        )
    why = _WHY_AR[purpose]
    return (
        f"{why}: {code}",
        f"{why} بتطبيق {settings.app_name_ar}:\n\n{code}\n\n"
        "بيشتغل 10 دقايق. ما منطلبه منك أبداً بالتلفون أو برسالة.\n"
        "إذا مو إنت طلبته، تجاهل هالإيميل.\n",
    )


_IN_EN = {
    "title": "Sign in to {app}",
    "press": "One press and you are in:",
    "button": "Sign me in",
    "code": "Or type this code on the page:",
    "fine": "Both work for 10 minutes. We never ask for the code by phone or message. "
    "If this was not you, ignore this e-mail.",
}
_IN_AR = {
    "title": "الدخول على {app}",
    "press": "كبسة وحدة وبتفوت:",
    "button": "فوّتني",
    "code": "أو اكتب هالرمز بالصفحة:",
    "fine": "الاتنين بيمشوا 10 دقايق. ما منطلب الرمز منك أبداً بالتلفون أو برسالة. "
    "إذا مو إنت طلبته، تجاهل هالإيميل.",
}
_PAGE = """<!doctype html>
<html lang="{lang}" dir="{dir}"><body style="margin:0;padding:24px 12px;background:#F3F8F4">
<div style="max-width:440px;margin:auto;padding:28px 24px;background:#fff;border-radius:16px;\
font:16px/1.7 system-ui,'Segoe UI',Tahoma,Arial,sans-serif;color:#12312A;text-align:center">
<h1 style="margin:0 0 12px;font-size:22px">{title}</h1>
<p style="margin:0 0 14px">{press}</p>
<p style="margin:0 0 22px"><a href="{link}" style="display:inline-block;padding:13px 40px;\
background:#0B5A47;color:#fff;border-radius:12px;font-weight:bold;text-decoration:none">{button}</a></p>
<p style="margin:0">{code}</p>
<p dir="ltr" style="margin:4px 0 18px;font-size:28px;font-weight:bold;letter-spacing:6px">{digits}</p>
<p style="margin:0;font-size:13px;color:#4C635B">{fine}</p>
</div></body></html>
"""


def sign_in_email(locale: str, digits: str, link: str | None) -> tuple[str, str, str | None]:
    """Subject, text and page: a button that signs in, and the code for another device."""
    subject, plain = code_email(locale, "sign_in", digits)
    if link is None:
        return subject, plain, None
    english = locale == "en"
    app = settings.app_name_en if english else settings.app_name_ar
    words = {k: v.format(app=app) for k, v in (_IN_EN if english else _IN_AR).items()}
    text = "\n\n".join(
        (words["title"], f"{words['press']}\n{link}", words["code"], digits, words["fine"])
    )
    page = _PAGE.format(
        lang="en" if english else "ar",
        dir="ltr" if english else "rtl",
        link=escape(link),
        digits=digits,
        **{k: escape(v) for k, v in words.items()},
    )
    return subject, text + "\n", page
