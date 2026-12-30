"""Offline creative drafts. Adapted principles from OpenCreative, MIT.

Copyright (c) 2026 Volume Marketing LLC. See third_party/opencreative/LICENSE.
Imported prose is only tokenized. No input templates, prompts, or web requests.
"""
from collections import Counter
from decimal import Decimal, ROUND_DOWN
import math
import re
import unicodedata
from urllib.parse import urlsplit


def _tokens(text):
    text = ''.join(c for c in unicodedata.normalize('NFKD', text.casefold())
                   if unicodedata.category(c) != 'Mn' and c != 'ـ')
    return {t[2:] if t.startswith('ال') and len(t) > 4 else t
            for t in re.findall(r'[^\W_]+', text) if len(t) > 1}


def _name(value, limit):
    if (not isinstance(value, str) or not 1 <= len(value.strip()) <= limit
            or any(unicodedata.category(c).startswith('C') for c in value)
            or not any(c.isalnum() for c in value)):
        raise ValueError(f"Use a plain name of 1–{limit} characters.")
    return ' '.join(value.split())


# Location and action depend on the supplied product, never on competitor claims.
_PROFILES = [
    ('mug mugs tumbler cup كوب اكواب مج كأس', 'coffee قهوة travel سفر', [
        ('Pour cool water to a visible level.', 'صبّ ماءً باردًا حتى يظهر مستواه.'),
        ('Place the mug beside a plate on a small tray.', 'ضع الكوب بجانب طبق على صينية صغيرة.'),
        ('Sit down and lift the mug for a quiet sip.', 'اجلس وارشف من الكوب على مهل.'),
        ('Measure the base across its widest point.', 'قِس عرض القاعدة عند أوسع نقطة.'),
    ]),
    ('app software saas تطبيق برنامج منصة', 'software apps تطبيقات', [
        ('Record one real action and the screen response.', 'سجّل خطوة واحدة وما يظهر بعدها على الشاشة.'),
        ('Repeat one task from the usual starting screen.', 'أعد المهمة من شاشة البداية المعتادة.'),
        ('Finish a sample task, then put the device aside.', 'أكمل مهمة تجريبية ثم ضع الجهاز جانبًا.'),
        ('Show the actual terms for the selected option.', 'اعرض الشروط الفعلية للخيار المحدد.'),
    ]),
    ('bag backpack حقيبة شنطة', 'travel سفر', [
        ('Open the bag and slide a folded shirt inside.', 'افتح الحقيبة وضع فيها قميصًا مطويًا.'),
        ('Try reaching a key beneath the shirt.', 'حاول الوصول إلى مفتاح تحت القميص.'),
        ('Pick up the packed bag at the door.', 'احمل الحقيبة بعد تجهيزها عند الباب.'),
        ('Measure the opening with the tape visible.', 'قِس عرض الفتحة وأظهر شريط القياس.'),
    ]),
    ('salon service repair lesson course صالون خدمة تصليح درس دورة', '', [
        ('Demonstrate the first step on a sample.', 'اشرح الخطوة الأولى على نموذج تجريبي.'),
        ('Walk through one decision at booking.', 'اعرض أحد الخيارات وقت الحجز.'),
        ('Show how a real session wraps up without filming clients.', 'صوّر نهاية الجلسة من دون إظهار العملاء.'),
        ('Point out the exact scope on a current service list.', 'حدّد ما تشمله الخدمة في القائمة الحالية.'),
    ]),
    ('', '', [
        ('Frame the first action and its immediate result.', 'صوّر الخطوة الأولى ونتيجتها المباشرة.'),
        ('Repeat one awkward step using the product.', 'أعد خطوة مربكة باستخدام المنتج.'),
        ('Finish a familiar task and step away.', 'أكمل مهمة مألوفة ثم ابتعد عن الكاميرا.'),
        ('Point to a verified specification or term.', 'أشر إلى مواصفة أو شرط موثّق.'),
    ]),
]

_THEMES = [
    ('price cost expensive fees سعر غالي غالية تكلفة رسوم', 'cost', 'التكلفة'),
    ('fits fit size small space مقاس حجم اصغر مساحة', 'fit', 'المقاس'),
    ('leak leaks seal تسرب يتسرب اغلاق', 'closure', 'الإغلاق'),
    ('slow time minutes wait وقت بطيء انتظار', 'time', 'الوقت'),
    ('buy order online purchase اشتريه اشتري اطلب شراء', 'ordering', 'الطلب'),
]

_SPOKEN_PROOF = {
    'mug': (
        ('Watch the water level as I tilt the jug back.', 'لاحظوا مستوى الماء داخل الكوب وأنا أرفع الإبريق قليلًا.'),
        ('A quiet sip before the first call of the day.', 'رشفة صغيرة على مهل قبل أول مكالمة في هذا اليوم.'),
    ),
    'app': (
        ('Watch the screen right where my finger lands this time.', 'لاحظوا ما يظهر على الشاشة في المكان الذي ألمسه بإصبعي.'),
        ('Now I can put the screen down for a minute.', 'والآن أقدر أترك الجهاز على جنب وأستريح قليلًا من الشاشة.'),
    ),
    'bag': (
        ('I’m putting the shirt in just as I folded it.', 'سأضع القميص داخل الحقيبة كما طويته تمامًا، من دون ضغط.'),
        ('The bag is here by the door when I’m ready.', 'الحقيبة هنا عند الباب، آخذها معي عندما يحين وقت الخروج.'),
    ),
}

_QUESTIONS = {
    'fit': ('Would it fit in the space I have?', 'هل يناسب المساحة الموجودة عندي؟',
            'Compare measurements against the actual space.', 'قارن القياسات بالمساحة المتاحة فعلًا.'),
    'closure': ('How exactly does this close?', 'كيف يُغلق بالضبط؟',
                'Show the closure without claiming a seal.', 'اعرض طريقة الإغلاق من دون ادّعاء منع التسرّب.'),
    'cost': ('What’s included in that price?', 'ماذا يشمل هذا السعر؟',
             'Show verified inclusions and the current total.', 'أظهر السعر الحالي وما يشمله بعد التحقّق.'),
    'time': ('How long does this step take?', 'كم تستغرق هذه الخطوة؟',
             'Film a real timer. Retain the full recording.', 'صوّر مؤقّتًا حقيقيًا واحتفظ بالتسجيل كاملًا.'),
    'ordering': ('Where would I actually order this?', 'من أين أطلبه بالضبط؟',
                 'Show the verified order route. Hide personal data.', 'اعرض طريقة الطلب المؤكدة وأخفِ البيانات الشخصية.'),
}

_FRAMING = [
    ('comparison compare مقارنة', 'Film matched views side by side.', 'صوّر لقطتين متماثلتين جنبًا إلى جنب.'),
    ('walkthrough شرح خطوات', 'Follow the steps from above.', 'صوّر تسلسل الخطوات من الأعلى.'),
    ('test demonstration demo تجربة اختبار', 'Keep the real setting in view.', 'أظهر مكان التجربة في الصورة.'),
]


def _candidates(rows, product, brand, lang):
    words = _tokens(product) - _tokens('the for and with من في مع')
    names, related, scenes = next(p for p in _PROFILES if not p[0] or words & _tokens(p[0]))
    nearby = _tokens(names + ' ' + related)
    options = []
    for row in rows:
        if brand and row['brand'].casefold() != brand.casefold():
            continue
        topic = _tokens(row['topic'])
        related_words = topic | _tokens(row['hook'])
        match = (3 if words & topic else 2 if words & related_words else
                 1 if nearby & related_words else 0)
        if not match:
            continue
        host = (urlsplit(row['source']).hostname or '').removeprefix('www.')
        if not host:
            continue
        lift = row.get('lift')
        # Do not infer commercial success from paid reach or duration.
        if row['kind'] != 'ad' and lift is not None and lift > 1:
            for tags, en, ar in _FRAMING:
                if _tokens(tags) & _tokens(row['format']):
                    options.append((False, match, lift, row, host, (en, ar)[lang], None))
                    break
        for signal in row.get('signals', []):
            tokens = _tokens(signal['text'])
            theme = next(((en, ar) for keys, en, ar in _THEMES
                          if tokens & _tokens(keys)), None)
            if theme:
                kind = (('review', 'مراجعة') if signal['source'] == 'review'
                        else ('comment', 'تعليق'))[lang]
                options.append((True, match, int(signal['source'] == 'review'), row, host,
                                (f'{kind} mentioning {theme[0]}', f'{kind} حول {theme[1]}')[lang],
                                theme[0]))
    return options, scenes, _SPOKEN_PROOF.get(names.partition(' ')[0])


def _references(options, lang):
    used, hosts, accounts, themes = set(), Counter(), set(), set()
    for customer in (False, True, False, True):
        eligible = [o for o in options if o[0] == customer and o[3]['id'] not in used
                    and hosts[o[4]] < 2]
        if not eligible:
            yield None, ('Original idea. No distinct matching source available.',
                         'فكرة أصلية بلا مصدر مستقل مناسب.')[lang], '', None
            continue
        _, match, rank, row, host, cue, theme = max(
            eligible, key=lambda o: (o[6] not in themes, -hosts[o[4]], o[3]['account'] not in accounts,
                                     o[1],
                                     o[2], o[3]['date'], o[3]['id']))
        used.add(row['id'])
        accounts.add(row['account'])
        themes.add(theme)
        hosts[host] += 1
        scope = (('Related topic', 'موضوع قريب') if match == 1 else
                 ('Keyword match', 'تطابق لفظي'))[lang]
        if customer:
            basis = (f'{scope} · {cue}. Test this concern separately.',
                     f'{scope} · {cue}. اختبر هذا التساؤل على حدة.')[lang]
            direction = _QUESTIONS[theme][2 + lang]
        else:
            basis = (f'{scope} · {rank:.2f}× usual views. Borrow framing only.',
                     f'{scope} · المشاهدات {rank:.2f} ضعف المعتاد. اقتبس أسلوب التصوير فقط.')[lang]
            direction = cue
        yield row['id'], basis, direction, theme


# Each row contains three spoken takes over the same opening footage and text.
_EN = [
    ('The first move',
     ('What happens if I start here?', 'Watch my hand for a second.', 'Which part moves first?'),
     'One step in real time', 'Move into a tight close-up.',
     'Here’s {}. I’ll start right at the beginning so you can see where my hand goes.',
     'Keep your eye on the middle of the frame here.',
     'Now let’s see that again from the side. See where I started, and where I ended up?',
     'Save this close-up for the first time you try it.'),
    ('The awkward step',
     ('Hang on. I need another hand.', 'Can we do that again?', 'Here’s where things get awkward.'),
     'The part worth comparing', 'Freeze mid-task, then rewind.',
     'Let’s give that another go. This time I’m using {} for the very same job.',
     'I’ll leave the whole step in so you can compare.',
     'Which way would you do it on a busy morning, when you’re already halfway out the door?',
     'Tell me which step you’d want to see side by side.'),
    ('A minute to myself',
     ('Can the rest wait a minute?', 'What’s the rush this morning?', 'Let’s leave the phone over there.'),
     'A quieter morning routine', 'Turn a notification off.',
     'Picture a morning with a little room to spare. Here’s where {} comes into the picture.',
     'I’ll go quiet so you can hear the room, too.',
     'This is the bit I’d keep. A little time to myself before the rest of the day starts.',
     'What would you do with a quiet minute like this?'),
    ('Before deciding',
     ('Can I check one detail first?', 'Does that work for me?', 'What am I actually getting?'),
     'One detail to check', 'Bring the reference into focus.',
     'Before I make up my mind about {}, I want to see this part up close.',
     'Here it is. I’ll hold it still for a moment.',
     'Pause right here and compare that with what you need. It might be different for the next person.',
     'What else should we check? Leave your question below.'),
]

_AR = [
    ('الخطوة الأولى',
     ('ماذا يحدث لو بدأنا من هنا؟', 'لاحظوا حركة يدي هنا.', 'من أين نبدأ بالضبط؟'),
     'خطوة واحدة عن قرب', 'اقترب من موضع الحركة.',
     'هذا هو المنتج الذي سنجرّبه اليوم، {}. خلّونا نبدأ من أول خطوة ونشوفها معًا عن قرب.',
     'ركّزوا على هذا الجزء في وسط الصورة، هنا بالضبط.',
     'والآن نعيدها من الجانب حتى تظهر الحركة كاملة. لاحظوا مكان يدي في البداية وأين وصلت في النهاية.',
     'احفظوا المقطع حتى ترجعوا لهذه الخطوة وقت التجربة.'),
    ('لحظة الارتباك',
     ('لحظة، أحتاج يدًا ثالثة!', 'ممكن نعيدها مرة ثانية؟', 'هنا تبدأ الحيرة.'),
     'خطوة تستحق المقارنة', 'توقّف في منتصف الحركة ثم أعد اللقطة.',
     'خلّونا نرجع خطوة للوراء. هذه المرة سنجرّب نفس المهمة مع {} ونشوف كيف تسير الأمور.',
     'سأعرض الخطوة كاملة، من البداية للنهاية، حتى نقارن بين الطريقتين.',
     'تخيّلوا أنكم على وشك الخروج من البيت في الصباح، وكل دقيقة تفرق معكم. أي طريقة تختارون؟',
     'اكتبوا لنا في التعليقات أي خطوة تحبّون أن نجرّبها بالطريقتين.'),
    ('دقيقة هدوء',
     ('ممكن نؤجّل الباقي دقيقة؟', 'لماذا كل هذه العجلة؟', 'نترك الجوال على جنب؟'),
     'صباح على مهل', 'أغلق التنبيهات بحركة واضحة.',
     'تخيّلوا معي صباحًا نقدر نأخذ فيه وقتنا على مهل. في لحظة مثل هذه يأتي دور {}.',
     'اسمعوا صوت المكان للحظة، كما هو، من دون أي موسيقى.',
     'هذه اللحظة بالذات أحب أن أتركها لنفسي، قبل أن تبدأ المواعيد وتصل الرسائل ويزدحم باقي اليوم.',
     'وأنتم، كيف تحبّون أن تقضوا دقيقة هادئة في الصباح؟'),
    ('قبل القرار',
     ('ممكن نشوف التفاصيل عن قرب؟', 'هل يناسبني فعلًا؟', 'ماذا سأحصل عليه بالضبط؟'),
     'تفصيل يستحق الانتباه', 'انقل التركيز إلى المرجع.',
     'قبل أن أقرّر إذا كان {} هو الخيار المناسب لي، أحب أن أتأكد من هذه النقطة.',
     'ها هي أمامكم. سأثبّت الصورة قليلًا حتى تظهر التفاصيل بوضوح.',
     'أوقفوا الفيديو هنا وقارنوا ما تشاهدونه بما تحتاجونه فعلًا. ما يناسبني قد يختلف عما يناسب شخصًا آخر.',
     'ما الذي تحبّون أن نفحصه أيضًا؟ اكتبوا أسئلتكم في التعليقات.'),
]


def _plan(budget, lang):
    cell = (Decimal(str(budget)) / 2).quantize(Decimal('0.01'), rounding=ROUND_DOWN)
    fixed = ('Brief 1 · A/B. Change only the spoken opener. Keep audience, placement, '
             'timing, footage, overlay and offer fixed. ',
             'الفكرة الأولى · غيّر جملة الافتتاح فقط. ثبّت الجمهور وموضع العرض والتوقيت والصورة والنص والعرض. ')[lang]
    if not cell:
        return (fixed + ('Use comparable organic slots. Compare 3-second retention and saves per view '
                         'after 7 days against your 30-day median. Repeat before deciding.',
                         'انشر في فترتين متشابهتين. بعد أسبوع قارن الاحتفاظ لثلاث ثوانٍ والحفظ لكل مشاهدة بوسيط آخر ٣٠ يومًا. كرّر قبل القرار.')[lang],
                ('Organic only. No paid allocation.', 'نشر عضوي فقط، بلا إنفاق إعلاني.')[lang])
    return (fixed + ('Randomize evenly. On day 4 pause only if both 3-second retention and click rate '
                     'trail your 30-day medians by 20% or more. After day 7 check cost per sale. '
                     'No baseline or too few sales? Reserve judgment.',
                     'وزّع عشوائيًا بالتساوي. في اليوم الرابع أوقف النسخة فقط إذا انخفض الاحتفاظ لثلاث ثوانٍ ومعدل النقر معًا ٢٠٪ على الأقل عن وسيطي آخر ٣٠ يومًا. بعد أسبوع راجع تكلفة البيع. أجّل الحكم عند نقص البيانات.')[lang],
            (f'Total caps in your currency · A {cell} · B {cell}. Start smaller if needed. '
             'Scale only within these caps after confirming profitable sales.',
             f'سقف التجربة بعملتك · أ {cell} · ب {cell}. ابدأ بأقل عند الحاجة. لا تزد الإنفاق إلا ضمن السقف وبعد التأكد من ربحية المبيعات.')[lang])


def sprint(rows, product, language='en', budget=0, brand=None):
    """Return one plain JSON-compatible sprint for the selected enriched rows."""
    if language not in ('en', 'ar'):
        raise ValueError("Choose en or ar.")
    if (type(budget) not in (int, float) or not 0 <= budget <= 10_000_000
            or not math.isfinite(budget)):
        raise ValueError("Budget must be a number between 0 and 10000000.")
    product = _name(product, 60)
    if brand is not None:
        brand = _name(brand, 128)
    lang = int(language == 'ar')
    options, scenes, spoken = _candidates(rows, product, brand, lang)
    references = _references(options, lang)
    briefs = []
    for i, (title, takes, overlay, visual, intro, proof, context, close) in enumerate((_EN, _AR)[lang]):
        source_id, basis, cue, theme = next(references)
        scene = scenes[i][lang]
        if spoken and i in (0, 2):
            proof = spoken[i // 2][lang]
        if theme:
            scene, cue = cue, ''
            takes = (_QUESTIONS[theme][lang], *takes[1:])
            if i == 1:
                takes = (takes[0], ('Wait, where do I check that?', 'لحظة، أين أجد هذه المعلومة؟')[lang],
                         ('I’d ask about that first.', 'هذا أول سؤال يخطر ببالي.')[lang])
                visual = ('Move between two options.', 'تنقّل بين خيارين.')[lang]
                intro = ('When I’m thinking about switching to {}, that’s the first thing I’d want to check.',
                         'عندما أفكّر في تجربة {} بدلًا من الخيار المعتاد، هذا أول شيء أحب أن أتأكد منه.')[lang]
                proof = ('Here’s the part I’d look at first. Can you see it?',
                         'هذه هي النقطة التي أقصدها. خلّونا نشوفها معًا عن قرب.')[lang]
                context = ('Take the one you use now and check the same thing. Does that change which one you’d choose?',
                           'جرّبوا الآن أن تتأكدوا من نفس النقطة في الخيار الذي تستخدمونه عادةً. هل تغيّر رأيكم بعد المقارنة؟')[lang]
                close = ('Tell me what else you’d compare before making the switch.',
                         'ما الذي تحبّون مقارنته أيضًا قبل تغيير خياركم المعتاد؟')[lang]
        hooks = [dict(spoken=take, overlay=overlay, visual=visual) for take in takes]
        beats = [
            ('0–3s', takes[0], visual),
            ('3–10s', intro.format(product), (('Show the name. ', 'أظهر الاسم. ')[lang] + cue).strip()),
            ('10–15s', proof, ('Uncut · ', 'بلا قطع · ')[lang] + scene),
            ('15–24s', context, (['Replay from the side.', 'Pair both attempts.', 'Widen to the room.',
                                    'Hold the detail.'], ['أعد من الجانب.', 'اعرض المحاولتين.', 'وسّع الكادر.',
                                                           'ثبّت التفصيل.'])[lang][i]),
            ('24–30s', close, ('End on the product.', 'اختم بصورة المنتج.')[lang]),
        ]
        briefs.append(dict(angle=title, source_id=source_id, basis=basis, hooks=hooks,
                           script=[dict(time=t, line=line, shot=shot) for t, line, shot in beats]))
    count = sum(b['source_id'] is not None for b in briefs)
    status = (f'Hypotheses · {count}/4 linked to local rows. Views do not establish sales. '
              'Confirm relevance, rights, actions and claims before filming.',
              f'فرضيات · {count}/4 مرتبطة بمصادر محلية. المشاهدات لا تثبت المبيعات. تحقّق من الصلة والحقوق والخطوات والادعاءات قبل التصوير.')[lang]
    if count < 4:
        status += (' Insufficient evidence for all four.', ' الأدلة لا تكفي للأفكار الأربع.')[lang]
    schedule = ([
        '00–05 min · Set up vertical video. Capture untouched items first.',
        '05–18 · 1. Film the uncut action first, while the setup is fresh.',
        '18–30 · 2. Reset and record both attempts.',
        '30–40 · 3. Capture room sound.',
        '40–50 · 4. Check the reference and hide private details.',
        '50–60 · Retakes. Record all three voice options per brief throughout.',
    ], [
        '٠٠–٠٥ دقيقة · صوّر بالطول. ابدأ بالأشياء قبل استخدامها.',
        '٠٥–١٨ · الأولى. صوّر الحركة كاملة قبل تغيير المشهد.',
        '١٨–٣٠ · الثانية. أعد ترتيب المكان وسجّل المحاولتين.',
        '٣٠–٤٠ · الثالثة. سجّل صوت المكان.',
        '٤٠–٥٠ · الرابعة. راجع المرجع وأخفِ البيانات الخاصة.',
        '٥٠–٦٠ · وقت احتياطي للإعادة. سجّل الافتتاحيات الثلاث مع كل فكرة.',
    ])[lang]
    test, allocation = _plan(budget, lang)
    return dict(product=product, language=language, budget=budget, status=status,
                briefs=briefs, schedule=schedule, test=test, allocation=allocation)
