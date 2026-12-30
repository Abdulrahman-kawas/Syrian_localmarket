"""What the demo is made of: food people know, with something of its own in every
governorate. Prices are in new Syrian pounds."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Food:
    title: str
    category: str
    original: int | None = None  # None: given away
    price: int | None = None
    unit: str | None = None
    quantity: int = 20
    contains: tuple[str, ...] = ()
    description: str | None = None
    storage: str | None = None
    best_before_days: int | None = None
    use_by_days: int | None = None


@dataclass(frozen=True)
class Shop:
    kind: str
    name: str
    foods: tuple[Food, ...]


@dataclass(frozen=True)
class Region:
    owner: str
    neighbours: tuple[str, str]
    bakery: str
    market: str
    kitchen: Shop
    special: Shop


GLUTEN = ("gluten",)

BAKERY = (
    Food("خبز عربي، ربطة", "bread", 60, 35, "ربطة", 40, GLUTEN, "خبز اليوم، زاد عن الطلب."),
    Food("كعك بسمسم", "bread", 45, 25, "قطعة", 30, ("gluten", "sesame")),
    Food("خبز مبارح للي بدو", "bread", quantity=25, contains=GLUTEN, description="منيح للفتة."),
)
MARKET = (
    Food("بندورة بلدية", "vegetables", 90, 50, "كيلو", 60, description="مستوية، للطبخ اليوم."),
    Food("خيار وبقدونس ونعنع", "vegetables", 70, 40, "باقة", 25),
    Food("موز طايب", "fruit", 160, 80, "كيلو", 30),
    Food(
        "لبنة ومكدوس",
        "dairy_eggs",
        220,
        150,
        "علبة",
        15,
        ("milk", "nuts"),
        None,
        "بالبراد",
        None,
        9,
    ),
)
SAKBEH = (
    Food("رز أصفر ببصل مقلي", "cooked", quantity=2),
    Food("مجدرة برغل", "cooked", quantity=3, contains=GLUTEN, description="مع سلطة ولبن."),
    Food("شوربة عدس", "cooked", quantity=4, description="سخنة، جيب وعاء معك."),
    Food("محشي كوسا", "cooked", quantity=3, contains=("meat",)),
    Food("فاصوليا بزيت", "cooked", quantity=2),
    Food("ملوخية ورز", "cooked", quantity=3, contains=("meat",)),
    Food("برغل بحمص", "cooked", quantity=4, contains=GLUTEN),
)

REGIONS: dict[str, Region] = {
    "SY-DI": Region(
        "نزار",
        ("هدى", "أم خالد"),
        "فرن الشام القديمة",
        "خضرة باب السريجة",
        Shop(
            "restaurant",
            "مطعم النوفرة",
            (
                Food("فتة حمص بسمنة", "cooked", 180, 100, "صحن", 12, ("gluten", "milk", "sesame")),
                Food("شاكرية ورز", "cooked", 320, 190, "وجبة", 10, ("milk", "meat")),
            ),
        ),
        Shop(
            "sweets",
            "حلويات الميدان",
            (
                Food("بقلاوة مشكلة", "sweets", 900, 600, "كيلو", 12, ("gluten", "nuts", "milk")),
                Food("كنافة بالجبن", "sweets", 450, 270, "كيلو", 10, ("gluten", "milk")),
            ),
        ),
    ),
    "SY-RD": Region(
        "ماهر",
        ("سلمى", "أبو أيمن"),
        "فرن الغوطة",
        "خضرة دوما",
        Shop(
            "restaurant",
            "مشاوي الزبداني",
            (
                Food("فروج مشوي", "meat", 750, 480, "فروج", 9, ("meat",)),
                Food("شاورما مع سلطة", "cooked", 260, 150, "وجبة", 14, ("gluten", "meat")),
            ),
        ),
        Shop(
            "farm",
            "مزرعة المشمش",
            (
                Food("مربى مشمش", "packaged", 350, 220, "مرطبان", 30, best_before_days=12),
                Food("جوز بلدي", "snacks", 1100, 780, "كيلو", 12, ("nuts",)),
            ),
        ),
    ),
    "SY-HL": Region(
        "أحمد",
        ("فاطمة", "أبو محمود"),
        "فرن باب الحديد",
        "خضرة العزيزية",
        Shop(
            "restaurant",
            "مطبخ حلب الشهباء",
            (
                Food("كبة سفرجلية", "cooked", 450, 280, "وجبة", 10, ("gluten", "meat")),
                Food("محاشي حلبية", "cooked", 400, 240, "وجبة", 12, ("meat",)),
            ),
        ),
        Shop(
            "grocery",
            "محمصة الفستق",
            (
                Food("فستق حلبي", "snacks", 1500, 1100, "كيلو", 15, ("nuts",)),
                Food("زعتر حلبي", "pantry", 260, 160, "كيلو", 25, ("sesame",), None, None, 90),
            ),
        ),
    ),
    "SY-HI": Region(
        "باسل",
        ("مها", "أم فراس"),
        "فرن الساعة",
        "خضرة الحميدية",
        Shop(
            "restaurant",
            "مطعم العاصي",
            (
                Food("كبة مشوية حمصية", "cooked", 380, 230, "وجبة", 14, ("gluten", "meat")),
                Food("مسبحة وفول", "cooked", 150, 80, "صحن", 18, ("sesame",)),
            ),
        ),
        Shop(
            "sweets",
            "حلويات الديك الجني",
            (
                Food("حلاوة الجبن", "sweets", 600, 380, "كيلو", 10, ("milk", "gluten")),
                Food("قمر الدين", "snacks", 240, 150, "لفة", 20, best_before_days=9),
            ),
        ),
    ),
    "SY-HM": Region(
        "وليد",
        ("رنا", "أبو سامر"),
        "فرن النواعير",
        "خضرة سوق الطويل",
        Shop(
            "restaurant",
            "مطعم أم الحسن",
            (
                Food("باطرش حموي", "cooked", 260, 150, "صحن", 12, ("milk", "meat", "sesame")),
                Food("شيش برك", "cooked", 300, 180, "وجبة", 10, ("gluten", "milk", "meat")),
            ),
        ),
        Shop(
            "wholesaler",
            "ألبان السلمية",
            (
                Food(
                    "جبنة بلدية",
                    "dairy_eggs",
                    520,
                    360,
                    "كيلو",
                    40,
                    ("milk",),
                    None,
                    "بالبراد",
                    None,
                    8,
                ),
                Food("بيض بلدي", "dairy_eggs", 420, 300, "طبق", 50, ("egg",), None, None, 14),
            ),
        ),
    ),
    "SY-LA": Region(
        "غسان",
        ("لينا", "أبو يزن"),
        "فرن الصليبة",
        "خضرة الشيخ ضاهر",
        Shop(
            "restaurant",
            "مسمكة الكورنيش",
            (
                Food(
                    "سلمون وسلطان إبراهيم", "fish", 900, 560, "كيلو", 14, ("fish",), None, "على تلج"
                ),
                Food("صيادية سمك", "cooked", 420, 250, "وجبة", 10, ("fish",)),
            ),
        ),
        Shop(
            "farm",
            "بيارة جبلة",
            (
                Food("برتقال أبو صرة", "fruit", 110, 60, "كيلو", 90),
                Food("ليمون حامض", "fruit", 130, 70, "كيلو", 60),
            ),
        ),
    ),
    "SY-TA": Region(
        "حيدر",
        ("نسرين", "أم علي"),
        "فرن الثورة",
        "خضرة الكراج",
        Shop(
            "restaurant",
            "مطعم أرواد",
            (
                Food("سمك مقلي وطراطور", "fish", 480, 290, "وجبة", 12, ("fish", "sesame")),
                Food("فطاير سلق", "bread", 160, 90, "دزينة", 15, GLUTEN),
            ),
        ),
        Shop(
            "farm",
            "معصرة صافيتا",
            (
                Food("زيت زيتون بكر", "pantry", 1600, 1250, "لتر", 25, best_before_days=20),
                Food("زيتون أخضر مرصوص", "pantry", 280, 170, "كيلو", 30),
            ),
        ),
    ),
    "SY-ID": Region(
        "مصطفى",
        ("خديجة", "أبو عمر"),
        "فرن الزيتونة",
        "خضرة أريحا",
        Shop(
            "restaurant",
            "مطبخ إدلب الخضرا",
            (
                Food("كبسة دجاج", "cooked", 350, 210, "وجبة", 15, ("meat",)),
                Food("مقلوبة باتنجان", "cooked", 330, 190, "وجبة", 12, ("meat",)),
            ),
        ),
        Shop(
            "grocery",
            "مونة سلقين",
            (
                Food("تين مجفف", "snacks", 420, 270, "كيلو", 20),
                Food("دبس رمان", "pantry", 380, 240, "قنينة", 25, best_before_days=14),
            ),
        ),
    ),
    "SY-RA": Region(
        "إسماعيل",
        ("نورة", "أبو صالح"),
        "فرن الرافقة",
        "خضرة الفرات",
        Shop(
            "restaurant",
            "مضافة الرقة",
            (
                Food("ثريد باللحمة", "cooked", 420, 250, "وجبة", 12, ("gluten", "meat")),
                Food("تشريب فروج", "cooked", 340, 200, "وجبة", 10, ("gluten", "meat")),
            ),
        ),
        Shop(
            "farm",
            "أغنام البادية",
            (
                Food("سمن عربي", "dairy_eggs", 1500, 1200, "كيلو", 15, ("milk",), None, None, 180),
                Food(
                    "لبن غنم",
                    "dairy_eggs",
                    240,
                    150,
                    "كيلو",
                    20,
                    ("milk",),
                    None,
                    "بالبراد",
                    None,
                    7,
                ),
            ),
        ),
    ),
    "SY-DY": Region(
        "خلف",
        ("عائشة", "أبو جاسم"),
        "فرن الجسر المعلق",
        "خضرة الميادين",
        Shop(
            "restaurant",
            "مطعم الفرات",
            (
                Food("بامية ديرية", "cooked", 360, 210, "وجبة", 12, ("meat",)),
                Food("سمك فرات مشوي", "fish", 620, 390, "كيلو", 9, ("fish",)),
            ),
        ),
        Shop(
            "sweets",
            "كليجة الدير",
            (
                Food("كليجة بالتمر", "sweets", 380, 230, "كيلو", 22, ("gluten", "milk")),
                Food("تمر البوكمال", "fruit", 450, 300, "كيلو", 35, best_before_days=11),
            ),
        ),
    ),
    "SY-HA": Region(
        "شيرين",
        ("بيريفان", "أبو جورج"),
        "فرن الجزيرة",
        "خضرة الخابور",
        Shop(
            "restaurant",
            "مطبخ القامشلي",
            (
                Food("كتل حمر", "cooked", 380, 230, "وجبة", 14, ("gluten", "meat")),
                Food("برغل بشعيرية ولبن", "cooked", 220, 120, "وجبة", 16, ("gluten", "milk")),
            ),
        ),
        Shop(
            "warehouse",
            "مستودع القمح",
            (
                Food("برغل خشن", "pantry", 180, 120, "كيلو", 200, GLUTEN, None, None, 200),
                Food("عدس أحمر", "pantry", 260, 180, "كيلو", 150, best_before_days=18),
            ),
        ),
    ),
    "SY-DR": Region(
        "محمد خير",
        ("سمية", "أبو قاسم"),
        "فرن حوران",
        "خضرة نوى",
        Shop(
            "restaurant",
            "مضافة حوران",
            (
                Food("مليحي حوراني", "cooked", 480, 300, "وجبة", 14, ("gluten", "milk", "meat")),
                Food("كشك مطبوخ", "cooked", 180, 100, "صحن", 12, ("gluten", "milk")),
            ),
        ),
        Shop(
            "farm",
            "مزارع اليرموك",
            (
                Food("كوسا وباتنجان", "vegetables", 100, 55, "كيلو", 80),
                Food("رمان", "fruit", 170, 100, "كيلو", 60),
            ),
        ),
    ),
    "SY-SU": Region(
        "سلمان",
        ("هيام", "أبو كمال"),
        "فرن الجبل",
        "خضرة شهبا",
        Shop(
            "restaurant",
            "مضافة الجبل",
            (
                Food("كباب بندورة مع برغل", "cooked", 340, 200, "وجبة", 10, ("gluten", "meat")),
                Food("فطاير كشك", "bread", 170, 95, "دزينة", 14, ("gluten", "milk")),
            ),
        ),
        Shop(
            "farm",
            "بساتين ظهر الجبل",
            (
                Food("تفاح جبلي", "fruit", 150, 85, "كيلو", 120),
                Food("دبس عنب", "pantry", 330, 220, "مرطبان", 24, best_before_days=15),
            ),
        ),
    ),
    "SY-QU": Region(
        "سليم",
        ("سعاد", "أبو نضال"),
        "فرن الجولان",
        "خضرة خان أرنبة",
        Shop(
            "restaurant",
            "مطعم بحيرة مسعدة",
            (
                Food(
                    "مناقيش جبنة وزعتر", "bread", 160, 90, "وجبة", 18, ("gluten", "milk", "sesame")
                ),
                Food("مقلوبة زهرة", "cooked", 310, 180, "وجبة", 10, ("meat",)),
            ),
        ),
        Shop(
            "farm",
            "كروم الجولان",
            (
                Food("مربى كرز", "packaged", 390, 250, "مرطبان", 26, best_before_days=10),
                Food("عسل جبلي", "pantry", 1800, 1400, "كيلو", 10, best_before_days=21),
            ),
        ),
    ),
}

ALEPPO_BAKERY = (
    Food("خبز صاج", "bread", 80, 45, "ربطة", 35, GLUTEN, "خبز العصر."),
    Food("معجنات محمرة وجبنة", "bread", 240, 130, "علبة", 18, ("gluten", "milk", "nuts")),
    Food("كعك بحليب", "bread", 200, 120, "كيلو", 16, ("gluten", "milk"), None, None, 10),
    Food("صمون زاد من الصبح", "bread", quantity=30, contains=GLUTEN),
)
FACTORY = Food(
    "كراتين معكرونة، 12 كيس",
    "pantry",
    840,
    500,
    "كرتونة",
    400,
    GLUTEN,
    "تاريخها قرب، والكرتونة سليمة. الاستلام من باب المعمل.",
    "مكان ناشف",
    45,
)

# The photographs of the website, for the food they really show. The rest has no picture,
# as with real offers: a wrong one would be worse than none.
PHOTOS = {
    "خبز عربي، ربطة": "bread",
    "خبز مبارح للي بدو": "bread",
    "بندورة بلدية": "tomatoes",
    "لبنة ومكدوس": "labneh",
    "رز أصفر ببصل مقلي": "rice",
    "بقلاوة مشكلة": "sweets",
    "كنافة بالجبن": "kunafa",
    "شاورما مع سلطة": "wrap",
    "جبنة بلدية": "cheese",
    "بيض بلدي": "eggs",
    "مربى كرز": "jam",
}

# What people look for, folded as the app folds it, and how often there is none.
SEARCHES = {
    "مكدوس": 0.9,
    "سكر": 0.8,
    "حليب": 0.6,
    "زيت": 0.5,
    "تمر": 0.4,
    "رز": 0.3,
    "جبنه": 0.2,
    "خبز": 0.05,
}
