// The model of the new first page. Nothing here talks to a server: offers are samples, and a press says where it leads on the real site.
import { ornament } from './light.js';

const $ = (s, at = document) => at.querySelector(s), $$ = (s) => [...document.querySelectorAll(s)], root = document.documentElement, SITE = '../../../website/';
const kept = (k, v) => { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch { return null; } };
const h = (tag, props, ...kids) => { const e = document.createElement(tag); for (const [k, v] of Object.entries(props ?? {})) k in e ? e[k] = v : e.setAttribute(k, v); e.append(...kids.flat().filter((k) => k != null)); return e; };

const WORDS = {
  ar: {
    title: 'لمّة: أكل قرّب تاريخه، بسعر أقل أو هدية', name: 'لمّة', other: 'English', skip: 'للمحتوى', navStory: 'القصة', navHow: 'كيف بتمشي', navSell: 'للبايعين', enter: 'دخول', wheat: 'سنابل قمح بالشمس',
    h1a: 'قرّب تاريخه،', h1b: 'نزل سعره.', lead: 'لمّة سوق لكل سوريا. محلات وبيوت بيعرضوا أكل ضمن صلاحيته، بسعر أقل أو هدية، وإنت بتحجز القريب منك.', see: 'شوف العروض', near: 'قريب مني',
    storyH: 'كلنا منحتاج بعض.', people: [['بايع عنده برغل', 'عشر أكياس، وباقي لتاريخهم أسبوعين. بينزّلهم بسعر أقل، وبيرجعله جزء من راسماله.'], ['وبيت اشترى أكتر من حاجته', 'عدس أو بيض أو رغيف: بيقدّموه هدية لحدا بيستفيد منه.'], ['وإنت بدك برغل أو عدس', 'بتفتح لمّة، وبتلاقي القريب منك، وبتحجز.'], ['ويلي مرّ تاريخه', 'بيروح علف للحيوانات، مو للأكل البشري.']],
    loaf: 'وما في عرض صغير: رغيف واحد بيكفي.',
    offersIn: 'عروض', place: 'المحافظة', stripH: 'العروض، الأقرب تاريخ أول', afterIn: 'هدول عينات. السعر والمكان وصاحب العرض بيبينوا بعد الدخول، وإيميلك بيكفي.', mapL: 'خريطة شوارع وعليها المحلات المسجّلة', mapNote: 'محلات مسجّلة، شارع بشارع',
    howH: 'كيف بتمشي؟', steps: [['شوف', 'التخفيض والتاريخ مبيّنين للكل.'], ['احجز', 'احكي مع صاحب العرض، واحجز بلا دفع مسبق.'], ['استلم', 'من عنده، أو لعنوانك إذا بيوصّل. والدفع باليد.']],
    safeL: 'السلامة', safe: ['التاريخ مكتوب على كل عرض، والعرض للناس بيوقف مع آخر يوم فيه.', 'المحل الموثّق جنبه علامة، وكل تسليم إلو سجل.'], howMore: 'التفاصيل والسلامة',
    sellH: 'عندك شي قرّب تاريخه؟', sellP: 'صوّره، واكتب اسمه، ومن أي يوم لأي يوم. محل أو معمل أو بيت، حبة وحدة أو كرتونة: أهلا وسهلا.', sell: 'اعرض منتجك', addShop: 'سجّل محلك على الخريطة',
    prices: [['بسعر أقل', 'إنت بتحدد قديش'], ['بالرسمال', 'بلا ربح وبلا خسارة'], ['هدية', 'حصة لكل شخص']], gatherH: 'معالم من كل سوريا سوا على خط واحد',
    foot: 'الناس لبعضها', talkH: 'شكوى أو اقتراح', complaint: 'شكوى', idea: 'اقتراح', letterL: 'احكيلنا', reachL: 'إيميلك أو رقمك', reachP: '(إذا بتحب نرد عليك)', sendIt: 'ابعت', social: ['واتساب', 'إنستغرام', 'فيسبوك'], soon: 'قريباً', photos: 'الصور:', photos2: 'صور المعالم من ويكيميديا كومنز وفليكر، وأسماء مصوّريها بصفحة الصور بالموقع.', tabsH: 'تنقّل', tabHome: 'الرئيسية', tabOffers: 'العروض', tabGive: 'اعرض', tabMe: 'حسابي',
    lessBy: 'أقل بـ {n}%', free: 'هدية', good: 'الصلاحية {d}',
    toOffers: 'بالموقع: بتفتح صفحة العروض.', toSell: 'بالموقع: بتفتح صفحة عرض المنتج.', toShop: 'بالموقع: بتختار محلك على الخريطة.', toDoor: 'بالموقع: بتفتح صفحة الدخول.', toHow: 'بالموقع: بتفتح صفحة التفاصيل.', toOne: 'بالموقع: بيفتح العرض نفسه.', nearSay: 'بالموقع بيسألك عن مكانك، وبيبيّن القريب منك أول. هون مثال: دمشق.', sent: 'هاد نموذج، فكلمتك ما انبعتت لحدا.',
  },
  en: {
    title: 'Lamma: food close to its date, for less or as a gift', name: 'Lamma', other: 'عربي', skip: 'Skip to content', navStory: 'The story', navHow: 'How it works', navSell: 'For sellers', enter: 'Sign in', wheat: 'Ears of wheat in the sun',
    h1a: 'Close to its date,', h1b: 'so it costs less.', lead: 'Lamma is a market for all of Syria. Shops and homes offer food that is within its date, for less or as a gift, and you reserve what is near you.', see: 'See the offers', near: 'Near me',
    storyH: 'We all need one another.', people: [['A seller has burghul', 'Ten bags with two weeks left. They go up for less, and part of the capital comes back.'], ['A home bought more than it needs', 'Lentils, eggs or a loaf: they give it as a gift to somebody who will use it.'], ['You want burghul or lentils', 'You open Lamma, find what is near you, and reserve it.'], ['What is past its date', 'goes to animals as feed, not for people to eat.']],
    loaf: 'And no offer is too small: a single loaf is enough.',
    offersIn: 'Offers in', place: 'Governorate', stripH: 'Offers, the nearest date first', afterIn: 'These are samples. Price, place and giver show after signing in, and your e-mail is enough.', mapL: 'A street map with the registered shops', mapNote: 'Registered shops, street by street',
    howH: 'How it works', steps: [['Look', 'Everybody sees the reduction and the date.'], ['Reserve', 'Talk to the giver, and reserve with nothing to pay in advance.'], ['Get it', 'At their place, or at your address if they deliver. You pay by hand.']],
    safeL: 'Safety', safe: ['The date is written on every offer, and an offer for people ends on its last day.', 'A verified shop carries a mark, and every handover is on record.'], howMore: 'Details and safety',
    sellH: 'Something close to its date?', sellP: 'Photograph it, name it, and say from which day to which day. Shop, factory or home, one piece or a carton: it is welcome.', sell: 'Offer a product', addShop: 'Put your shop on the map',
    prices: [['For less', 'you decide by how much'], ['At cost', 'no gain and no loss'], ['A gift', 'one portion for each person']], gatherH: 'Sights from all over Syria standing together',
    foot: 'Here for one another', talkH: 'Complaint or idea', complaint: 'Complaint', idea: 'Idea', letterL: 'Tell us', reachL: 'Your e-mail or number', reachP: '(if you would like an answer)', sendIt: 'Send', social: ['WhatsApp', 'Instagram', 'Facebook'], soon: 'Soon', photos: 'Photographs:', photos2: 'The sights are from Wikimedia Commons and Flickr; who took them stands on the photographs page of the site.', tabsH: 'Go to', tabHome: 'Home', tabOffers: 'Offers', tabGive: 'Give', tabMe: 'Account',
    lessBy: '{n}% less', free: 'A gift', good: 'Good until {d}',
    toOffers: 'On the site this opens the offers page.', toSell: 'On the site this opens "offer a product".', toShop: 'On the site you choose your shop on the map.', toDoor: 'On the site this opens signing in.', toHow: 'On the site this opens the details.', toOne: 'On the site this opens the offer itself.', nearSay: 'On the site it asks where you are and shows the nearest first. Here is an example: Damascus.', sent: 'This is a model, so your words were not sent to anybody.',
  },
};
const PEOPLE = ['shop', 'hands', 'pick', 'sheep'];
const SIGN = ['<path d="M12 3a9 9 0 0 0-7.700 13.600L3 21l4.500-1.200A9 9 0 1 0 12 3z"/><path fill="currentColor" stroke="none" d="M8.900 7.600c-.4 0-1.300.7-1.300 2 0 2.600 4 6.700 6.900 6.700 1.300 0 2.100-1 2.100-1.600 0-.5-2.100-1.600-2.500-1.600s-.9 1.100-1.300 1.100c-.5 0-3-2.300-3-2.900 0-.4.9-.8.9-1.300 0-.4-.8-2.400-1.800-2.400z"/>', '<rect x="3.500" y="3.500" width="17" height="17" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="16.800" cy="7.200" r="1.100" fill="currentColor" stroke="none"/>', '<circle cx="12" cy="12" r="9"/><path d="M12.600 21v-9.500c0-2 .8-3 2.900-3M9.500 13h5.500"/>'];
const OFFERS = [['bread', 0, 2, 'ربطة خبز', 'A bag of bread'], ['cheese', 40, 12, 'جبنة بيضا، كيلو', 'White cheese, 1 kg'], ['sweets', 31, 9, 'صينية بقلاوة', 'A tray of baklava'], ['labneh', 40, 7, 'لبنة بلدية، نص كيلو', 'Village labneh, 500 g'], ['jam', 40, 25, 'مرطبان مربى', 'A jar of jam'], ['eggs', 33, 10, 'صحن بيض', 'A tray of eggs'], ['kunafa', 40, 4, 'كنافة نابلسية، كيلو', 'Kunafa, 1 kg']];

let lang = kept('lang') === 'en' ? 'en' : 'ar', gov = 0, clock = 0; const t = (k) => WORDS[lang][k];
const say = (k) => { const p = $('#say'); clearTimeout(clock); p.textContent = t(k); p.hidden = false; clock = setTimeout(() => { p.hidden = true; }, 4200); };
const day = (n) => new Intl.DateTimeFormat(lang === 'ar' ? 'ar-SY-u-nu-latn' : 'en-GB', { day: 'numeric', month: 'long' }).format(Date.now() + n * 864e5);
const offers = () => {
  const some = [...OFFERS.slice(gov % OFFERS.length), ...OFFERS.slice(0, gov % OFFERS.length)];
  $('#cards').replaceChildren(...some.map(([shot, less, days, ar, en]) => h('li', null, h('a', { className: 'card', href: 'offers.html' }, h('span', { className: 'pic' }, h('img', { src: `${SITE}photo/${shot}_s.webp`, alt: '', width: 480, height: 360, loading: 'lazy' })),
    h('span', { className: 'txt' }, h('span', { className: 'cost' }, less ? h('span', { className: 'less' }, t('lessBy').replace('{n}', less)) : h('b', null, t('free'))), h('strong', null, lang === 'ar' ? ar : en), h('span', { className: 'till' }, t('good').replace('{d}', day(days))))))));
  $('#motif').style.setProperty('--motif', `url(${new URL(`${SITE}img/motif_${GOVS[gov][0]}.png`, location.href)})`);
};
function speak() {
  root.lang = lang; root.dir = lang === 'ar' ? 'rtl' : 'ltr'; document.title = t('title'); $('#lang').textContent = t('other'); $('#lang').lang = lang === 'ar' ? 'en' : 'ar';
  for (const e of $$('[data-t]')) e.textContent = t(e.dataset.t); for (const e of $$('[data-label]')) e.setAttribute('aria-label', t(e.dataset.label));
  $('#people').replaceChildren(...t('people').map(([a, b], i) => h('li', null, h('img', { src: `story/${PEOPLE[i]}.webp`, alt: '', width: 900, height: 600, className: PEOPLE[i], loading: 'lazy' }), h('div', null, h('h3', null, a), h('p', null, b)))));
  $('#steps').replaceChildren(...t('steps').map(([a, b]) => h('li', null, h('h3', null, a), h('p', null, b)))); $('#safe').replaceChildren(...t('safe').map((x) => h('li', null, x)));
  $('#prices').replaceChildren(...t('prices').map(([a, b]) => h('div', null, h('dt', null, a), h('dd', null, b))));
  $('#social').replaceChildren(...t('social').map((x, i) => { const e = h('li'); e.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true">${SIGN[i]}</svg>`; e.append(x, h('small', null, t('soon'))); return e; }));
  $('#place').replaceChildren(...GOVS.map((g, i) => h('option', { value: i }, g[lang === 'ar' ? 1 : 2]))); $('#place').value = gov; offers(); showMode();
}
$('#lang').addEventListener('click', () => { lang = lang === 'ar' ? 'en' : 'ar'; kept('lang', lang); speak(); });
$('#place').addEventListener('change', (e) => { gov = Number(e.target.value); offers(); });
$('#near').addEventListener('click', () => { gov = 0; $('#place').value = 0; offers(); $('#around').scrollIntoView({ behavior: 'smooth' }); say('nearSay'); });
document.addEventListener('click', (e) => { const a = e.target.closest('a[href]'); if (!a || /^(#|https:)/.test(a.getAttribute('href'))) return; e.preventDefault(); say(a.dataset.say ?? 'toOne'); });
$('#letter').addEventListener('submit', (e) => { e.preventDefault(); e.target.reset(); say('sent'); });
$('.sky').prepend(ornament()); speak();
new IntersectionObserver(([e]) => root.classList.toggle('quiet', !e.isIntersecting)).observe($('.sky'));
