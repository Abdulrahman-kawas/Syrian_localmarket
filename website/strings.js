// Every sentence on the page, in both languages. [data-t] in the HTML names a key; {x} is filled in by site.js.
window.TEXT = {
  ar: {
    title: 'لمّة: الناس لبعضها', name: 'لمّة', other: 'English',
    navWhy: 'الفكرة', navOffers: 'العروض', navHand: 'التسليم', navFactory: 'المعامل', open: 'فتح التطبيق', skip: 'للمحتوى',
    h1: 'الناس لبعضها', lead: 'منتج قرّب تاريخ صلاحيته؟ نزّل سعره، وبيوصل للناس وهو طيّب، وبيرجعلك جزء من ثمنه.',
    whyH: 'كلنا منحتاج بعض', whyP: 'التاجر والجار، والبيت والمعمل. منتج قرّب تاريخه، بسعر أقل أو هدية، ورغيف واحد بيكفي.', why: [
      { h: 'راحة للناس', p: 'شي طيّب بسعر أقل، أو هدية من جار. والكل على الراس والعين.' },
      { h: 'سند للبايع', p: 'تعب على بضاعته، فبيرجعله جزء من كلفتها، وزباين جداد بيعرفوا دربه.' },
      { h: 'إيد بإيد', p: 'كلنا مرة منقدّم ومرة منكون ضيوف. وصحن واحد من القلب بيسوى سفرة كاملة.' },
      { h: 'هدر أقل، خسارة أخف', p: 'خير البلد بيوصل للناس، والحمل أخف على التاجر والمعمل والمزرعة. وللحيوانات حصتها.' } ],
    free: 'هدية', money: '{n} ل.س', pm: 'المسا', noon: 'الضهر', pick: 'أمثلة',
    how: { off: 'بسعر أقل', cost: 'بالرسمال', free: 'هدية', animals: 'للحيوانات' },
    then: { off: 'بيعوّض جزء من ثمنه', cost: 'لا ربح ولا خسارة', free: 'كل حصة لشخص واحد', animals: 'كل شي إلو فايدة' },
    see: 'شوف العروض', give: 'عندي أكل', 
    giveH: 'قرّب تاريخه؟ نزّل سعره', giveP: 'إنت بتقرر السعر، ومن أي تاريخ لأي تاريخ. حبة وحدة أو كرتونة، أهلا وسهلا.',
    q1: 'شو عندك؟', q2: 'لإيمت صلاحيته؟', q3: 'العرض من تاريخ لتاريخ', q4: 'كيف بدك تعرضه؟', expiry: 'الصلاحية لحد', offer: 'العرض', fromDay: 'من', toDay: 'لـ', range: 'من {a} لـ {b}', cutLabel: 'التخفيض', late: 'عرض الناس بيوقف مع تاريخ الصلاحية: {t}.', over: 'مرّ تاريخه، فبينعرض للحيوانات بس.', photos: 'الصور ومصوّروها', noMeat: 'فيها لحمة، والعلف لازم يكون بلا لحمة', notPeople: 'مو للأكل البشري', yours: 'هيك بيطلع العرض',
    keep: [{ h: 'بيذكّرك قبل التاريخ', p: 'لما يقرّب تاريخ الصلاحية بيسألك: بدك تنزّل السعر؟ والخيار إلك.' }, { h: 'السعر بإيدك', p: 'بتغيّره وقت بدك. ويلي حجز بيضل على السعر يلي حجز عليه.' }, { h: 'منتجاتك محفوظة', p: 'بتعرض المنتج من جديد بضغطتين، بلا كتابة.' }],
    navGive: 'عندي أكل', navAnimals: 'للحيوانات',
    aniH: 'وللحيوانات حصتها', aniP: 'خبز، ورق خضرة، أو شي مرّ تاريخه: بكبسة وحدة بيصير علف. جامع العلف بيمر على الكل بجولة وحدة وبيوصّله للمزرعة.',
    round: 'جولة على الكل', roundAgain: 'جولة تانية', stops: ['بيت', 'فرن', 'خضرجي', 'بقالية', 'مطعم', 'فرن', 'مزرعة'], mapLabel: 'خريطة جولة جامع العلف',
    ani: ['بينزل العرض، وبيوصل خبر فوراً لكل مين عم يدور على علف قريب.', 'التطبيق بيرتّب الطريق الأقصر.', 'كل تسليم مسجّل: من الفرن، للجامع، للمزرعة.', 'العلف لازم يكون نضيف: بلا عفن، بلا نايلون، بلا لحمة.'],
    offersH: 'نفس المنتج، عند كل المحلات', offersP: 'اختار المنتج، وشوف مين عنده ياه هلأ وبقديش.', near: 'الأقرب', cheap: 'الأوفر', until: 'الصلاحية {t}', was: 'كان {n}', verified: 'موثّق', notYet: 'لسا ما توثّق', deals: '{d} تسليم مع {p} شخص', cold: 'مبرّدة من المحل لإيدك', sample: 'المحلات والأسعار بهالصفحة عينات للعرض.',
    m: '{n} م', km: '{n} كم',
    handH: 'كل تسليم إلو سجل', handP: 'صاحب الحجز بيطلع على موبايله رقم بيتغيّر كل دقيقة. صاحب العرض بيضغط نفس الرقم، وبينكتب التسليم عند التنين.',
    her: 'موبايل سامية', ask: 'ضغط الرقم الظاهر عند سامية', wrong: 'مو هاد الرقم. الصورة فوق الرقم بتساعد.', done: 'تم التسليم', from: 'من', to: 'إلى', shopName: 'حلويات السلام', person: 'سامية', again: 'تجربة تانية', ways: 'وفي كمان مسح المربّع، وكتابة الرقم، وطريقة للموبايل الطافي.', alias: 'اسم مستعار',
    facH: 'للمعامل والمستودعات', facP: 'شو وضع البضاعة؟', factories: [
      { k: 'أكتر من الطلب', h: 'للناس، أو لجمعية', p: 'بيع بالكرتونة بتخفيض، أو الكمية كلها هدية لجمعية موثّقة.' },
      { k: 'وزنها أخف', h: 'للناس، والسبب مكتوب', p: 'الأكل سليم، والوزن أخف من المكتوب عليها. السعر أقل، والزبون بيعرف السبب قبل ما يحجز.' },
      { k: 'تغليفها متضرر', h: 'للناس، والسبب مكتوب', p: 'العلب من جوا سليمة ومسكّرة، وبس الكرتونة تأثرت.' },
      { k: 'مرّ تاريخها', h: 'علف، مو للأكل البشري', p: 'بتوصل للمزرعة من قسم خاص فيها، وما بترجع تنعرض كأكل للناس أبداً.' },
      { k: 'فيها عفن أو تلوّث', h: 'ما بتنعرض بالتطبيق', p: 'لا للناس ولا للحيوانات، مشان سلامة الكل. التطبيق ما بيقبل هالعرض.' } ],
    govH: 'كل محافظة بنقشتها', govP: 'النقشة واللون من شي بيشبه المكان. اضغط على محافظتك وشوف عروضها.',
    foot: 'الناس لبعضها، ببيوتها ومحلاتها ومعاملها بسوريا. الدفع كاش وقت الاستلام.',
  },
  en: {
    title: 'Lamma: here for one another', name: 'Lamma', other: 'عربي',
    navWhy: 'The idea', navOffers: 'Offers', navHand: 'Handover', navFactory: 'Factories', open: 'Open the app', skip: 'Skip to content',
    h1: 'Here for one another', lead: 'A product close to its expiry date? Lower its price. It reaches people while it is good, and part of its cost comes back to you.',
    whyH: 'We all need one another', whyP: 'Trader and neighbour, home and factory. A product close to its date, for less or as a gift, and a single loaf is enough.', why: [
      { h: 'Easier for people', p: 'Something good for less, or a gift from a neighbour. Everybody is welcome.' },
      { h: 'Fair to sellers', p: 'Part of the cost comes back to them, and new customers find their door.' },
      { h: 'Hand in hand', p: 'A host one day, a guest the next. One plate, given gladly, is a feast.' },
      { h: 'Less waste, smaller losses', p: 'The country\'s food reaches people. Traders, factories and farms carry a lighter load, and animals get their share.' } ],
    free: 'Free', money: 'SYP {n}', pm: 'pm', noon: 'pm', pick: 'Examples',
    how: { off: 'For less', cost: 'At cost', free: 'Free', animals: 'For animals' },
    then: { off: 'Part of the cost comes back', cost: 'No gain, no loss', free: 'One portion for each person', animals: 'Everything has its use' },
    see: 'See the offers', give: 'I have food', 
    giveH: 'Close to its date? Lower the price', giveP: 'You decide the price, and from which date to which date. One piece or a whole carton, it is welcome.',
    q1: 'What do you have?', q2: 'When does it expire?', q3: 'The offer, from date to date', q4: 'How do you offer it?', expiry: 'Expires', offer: 'Offer', fromDay: 'From', toDay: 'Until', range: '{a} to {b}', cutLabel: 'Reduction', late: 'An offer for people ends with the expiry date: {t}.', over: 'It is past its date, so it can go to animals only.', photos: 'The photographs and who took them', noMeat: 'It has meat in it, and feed has to be without meat', notPeople: 'Not for people to eat', yours: 'This is how it will look',
    keep: [{ h: 'It reminds you in time', p: 'When the expiry date comes close it asks: lower the price? You choose.' }, { h: 'The price is yours to set', p: 'Change it whenever you like. Whoever reserved keeps the price they reserved at.' }, { h: 'Your products are saved', p: 'Offer one again in two taps, with nothing to type.' }],
    navGive: 'I have food', navAnimals: 'For animals',
    aniH: 'And animals get their share', aniP: 'Bread, vegetable leaves, something past its date: one press turns it into feed. A collector calls on everybody in a single round and brings it to the farm.',
    round: 'Go round them all', roundAgain: 'Another round', stops: ['Home', 'Bakery', 'Greengrocer', 'Grocery', 'Restaurant', 'Bakery', 'Farm'], mapLabel: 'Map of a feed collector\'s round',
    ani: ['The offer goes up, and whoever looks for feed nearby hears of it at once.', 'The app puts the stops in the shortest order.', 'Every handover is on record: bakery, collector, farm.', 'Feed has to be clean: no mould, no plastic, no meat.'],
    offersH: 'One product, every shop', offersP: 'Pick a product and see who has it now, and for how much.', near: 'Nearest', cheap: 'Best price', until: 'expires {t}', was: 'was {n}', verified: 'Verified', notYet: 'Not verified yet', deals: '{d} handovers with {p} people', cold: 'Chilled from the shop to your hand', sample: 'The shops and prices on this page are samples.',
    m: '{n} m', km: '{n} km',
    handH: 'Every handover is on record', handP: 'The person who reserved sees a number that changes every minute. The giver taps the same number, and both of them have the record.',
    her: "Samia's phone", ask: "Tap the number on Samia's phone", wrong: 'Not that one. The picture above the number helps.', done: 'Handed over', from: 'From', to: 'To', shopName: 'Al Salam Sweets', person: 'Samia', again: 'Try again', ways: 'You can also scan the square, type the number, or use the way for a phone that is off.', alias: 'Alias',
    facH: 'For factories and warehouses', facP: 'How are the goods?', factories: [
      { k: 'More than was ordered', h: 'To people, or to a charity', p: 'Sold by the carton at a reduced price, or the whole lot as a gift to a verified charity.' },
      { k: 'Lighter weight', h: 'To people, with the reason stated', p: 'The food is sound and weighs less than the label says. The price is lower, and buyers know why before they reserve.' },
      { k: 'Dented carton', h: 'To people, with the reason stated', p: 'The tins inside are sound and sealed. Only the carton took the knock.' },
      { k: 'Past its date', h: 'Feed, not for people to eat', p: 'It goes to a farm through a section of its own and is never offered to people as food again.' },
      { k: 'Mould or contamination', h: 'Not accepted by the app', p: 'Not for people and not for animals, to keep everybody safe. The app does not accept this offer.' } ],
    govH: 'Every governorate has its pattern', govP: 'Pattern and colour come from something that belongs to the place. Press yours and see its offers.',
    foot: 'Here for one another: homes, shops and factories in Syria. Today with food, and cash on collection.', still: 'This browser cannot show the live model, so this is a still picture.',
  },
};
// What the page shows at the top: a product close to its expiry date. Days are counted from the day somebody looks.
// [picture, Arabic, English, usual price, price now, days until it expires, days the offer lasts]
window.FOODS = [
  ['cheese', 'جبنة بيضا، كيلو', 'White cheese, 1 kg', 600, 360, 12, 10],
  ['jam', 'مرطبان مربى', 'A jar of jam', 250, 150, 25, 20],
  ['cans', 'علبة بازيلا', 'A tin of peas', 90, 45, 18, 15],
  ['labneh', 'لبنة، نص كيلو', 'Labneh, 500 g', 300, 180, 7, 6],
  ['sweets', 'صينية بقلاوة', 'A tray of baklava', 350, 240, 9, 7],
];
// The form's examples: picture, Arabic, English, usual price, what it cost, days until it expires, 1 if there is meat in it
window.HAVE = [['cheese', 'جبنة بيضا، كيلو', 'White cheese, 1 kg', 600, 400, 12], ['cans', 'علبة بازيلا', 'A tin of peas', 90, 40, 18], ['jam', 'مرطبان مربى', 'A jar of jam', 250, 130, 25], ['eggs', 'صحن بيض', 'A tray of eggs', 450, 320, 10], ['bread', 'ربطة خبز', 'A bag of bread', 40, 25, 3], ['meat', 'لحمة، كيلو', 'Meat, 1 kg', 1400, 1000, 3, 1]];
window.GOVS = [
  ['damascus', 'دمشق', 'Damascus', '#1F4E96', '#A3C0F2', '#86CBBE', 'نسيج الدامسكو', 'Damask weave'], ['rif_dimashq', 'ريف دمشق', 'Rif Dimashq', '#A03363', '#F1A6C4', '#F6B26B', 'زهر المشمش والورد', 'Apricot blossom and rose'],
  ['aleppo', 'حلب', 'Aleppo', '#4F6724', '#B9D184', '#E0A3B4', 'صابون الغار', 'Laurel soap'], ['homs', 'حمص', 'Homs', '#454C5C', '#B9C1D2', '#F2B99C', 'أعمدة تدمر', "Palmyra's colonnade"],
  ['hama', 'حماة', 'Hama', '#693C70', '#D9AEE0', '#93CFC9', 'الناعورة', 'The noria'], ['latakia', 'اللاذقية', 'Latakia', '#0B5E8A', '#8CC8EE', '#F3C94B', 'مسمارية أوغاريت', 'Ugaritic script'],
  ['tartus', 'طرطوس', 'Tartus', '#0E6657', '#80CDBB', '#F29C86', 'مراكب أرواد', 'Arwad boats'], ['idlib', 'إدلب', 'Idlib', '#626014', '#D3CE79', '#8FCBD6', 'غصن الزيتون', 'Olive branch'],
  ['raqqa', 'الرقة', 'Raqqa', '#08676F', '#79CDD3', '#D3B8E0', 'خزف الرقة', 'Raqqa ware'], ['deir_ez_zor', 'دير الزور', 'Deir ez-Zor', '#23693C', '#8FCF9F', '#F1DB86', 'الجسر المعلّق', 'The suspension bridge'],
  ['hasakah', 'الحسكة', 'Hasakah', '#8C4A1B', '#EDB48C', '#EBCB74', 'سنابل الجزيرة', 'Jazira wheat'], ['daraa', 'درعا', 'Daraa', '#A8351F', '#F5AA98', '#B4C2CA', 'مدرّج بصرى', 'Bosra theatre'],
  ['suwayda', 'السويداء', 'As-Suwayda', '#5D3D8F', '#C9B2EF', '#E7CF87', 'أطباق القش', 'Straw trays'], ['quneitra', 'القنيطرة', 'Quneitra', '#7D5600', '#EDC36A', '#A8D08D', 'النفل والنحل', 'Clover and honeycomb'],
];
// Samples. shop: [ar, en, metres, price, old price, days until it expires, verified, deals, people]
window.PRODUCTS = [
  { img: 'bread', ar: 'خبز، 10 أرغفة', en: 'Bread, 10 loaves', shops: [['فرن النور', 'Al Nour Bakery', 350, 60, 120, 3, 1, 212, 140], ['فرن الحارة', 'Al Hara Bakery', 620, 50, 110, 2, 1, 96, 71], ['مخبز السنابل', 'Al Sanabel Bakery', 1400, 45, 120, 3, 0, 8, 7]] },
  { img: 'sweets', ar: 'بقلاوة، كيلو', en: 'Baklava, 1 kg', shops: [['حلويات السلام', 'Al Salam Sweets', 900, 650, 1000, 9, 1, 48, 31], ['حلويات الورد', 'Al Ward Sweets', 1700, 520, 950, 7, 1, 130, 88], ['حلويات الياسمين', 'Al Yasmin Sweets', 2300, 480, 1100, 6, 0, 5, 5]] },
  { img: 'meat', cold: 1, ar: 'لحمة، كيلو', en: 'Meat, 1 kg', shops: [['ملحمة الشام', 'Al Sham Butcher', 520, 900, 1400, 3, 1, 118, 83], ['لحّام الساحة', 'Square Butcher', 850, 820, 1350, 3, 1, 64, 49], ['ملحمة الريف', 'Al Reef Butcher', 2600, 780, 1400, 2, 0, 6, 6]] },
  { img: 'labneh', ar: 'لبنة بلدية، نص كيلو', en: 'Village labneh, 500 g', shops: [['ألبان الوادي', 'Al Wadi Dairy', 600, 180, 300, 7, 1, 164, 97], ['بقالية أبو سمير', 'Abu Samir Grocery', 240, 210, 300, 5, 1, 33, 26], ['ألبان الريف', 'Al Reef Dairy', 1900, 150, 290, 4, 0, 2, 2]] },
  { img: 'eggs', ar: 'بيض، صحن 30', en: 'Eggs, tray of 30', shops: [['بقالية النور', 'Al Nour Grocery', 1100, 300, 450, 10, 1, 75, 52], ['سوبرماركت الساحة', 'Square Supermarket', 480, 340, 450, 8, 1, 41, 37], ['مزرعة الغوطة', 'Al Ghouta Farm', 3200, 280, 450, 6, 1, 58, 40]] },
  { img: 'cans', ar: 'علب بازيلا، دزينة', en: 'Tinned peas, dozen', shops: [['مستودع الخير', 'Al Khair Warehouse', 1600, 480, 960, 18, 1, 87, 60], ['سوبرماركت المدينة', 'City Supermarket', 700, 620, 960, 25, 1, 190, 151]] },
];
