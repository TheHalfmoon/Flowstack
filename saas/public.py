"""English and Arabic public website. Rendering never contacts an upstream service."""
from django.http import Http404
from django.shortcuts import render
from django.views.decorators.http import require_safe


# slug, English title and description, Arabic title and description.
_PAGES = {
    "home": ("See what changed in your market.", "Follow public attention, find companies in your sector and decide what deserves a closer look.",
             "ما الذي تغيّر في سوقك؟", "تابع اهتمام الجمهور، واكتشف شركات في قطاعك، وحدّد ما يستحق البحث."),
    "product": ("A research workspace for marketers", "Start with one company. Check its identity, follow a public topic and keep a dated record for your next review.",
                "مساحة بحث للمسوّقين", "ابدأ بشركة واحدة. تأكد من هويتها، وتابع موضوعًا عامًا، واحتفظ بسجل مؤرّخ للمراجعة القادمة."),
    "features": ("Explore the research tools", "Choose a question to see which sources can answer it and where coverage ends.",
                 "استكشف أدوات البحث", "اختر سؤالًا لمعرفة المصادر التي تساعدك على الإجابة وحدود كل مصدر."),
    "pricing": ("Choose the size of your watchlist", "A three-day trial lets you explore the workspace. These monthly prices are provisional. Paid checkout is closed.",
                "اختر حجم قائمة المتابعة", "جرّب مساحة العمل لثلاثة أيام مجانًا. الأسعار الشهرية مقترحة، والدفع غير متاح حاليًا."),
    "competitors": ("Competitor intelligence", "Find possible peers by company domain. Check each match before adding it to your watchlist.",
                    "تحليل المنافسين", "ابحث عن شركات مشابهة باستخدام نطاق الشركة. راجع كل اقتراح قبل إضافته إلى قائمة المتابعة."),
    "ads": ("Advertising intelligence", "Learn how to assess a campaign from public evidence. Commercial ad collection is awaiting permission.",
            "تحليل الإعلانات", "تعرّف على طريقة تقييم حملة من أدلة عامة. جمع بيانات الإعلانات للاستخدام التجاري بانتظار التصريح."),
    "viral": ("Viral content discovery", "A spike is a reason to investigate. Live social rankings are unavailable in this preview.",
              "اكتشاف المحتوى الرائج", "الارتفاع المفاجئ يستحق البحث. تصنيفات المحتوى الاجتماعي المباشرة غير متاحة في هذه النسخة."),
    "creators": ("Creator intelligence", "Build a shortlist from work you have permission to review. Live creator profiles and partnership data are unavailable.",
                 "تحليل صنّاع المحتوى", "أعدّ قائمة مختصرة من الأعمال المصرح لك بمراجعتها. لا تتوفر حاليًا ملفات مباشرة للصنّاع أو بيانات شراكاتهم."),
    "integrations": ("AI integrations", "Plan a workspace connection through the Model Context Protocol (MCP). Client compatibility is still being verified.",
                     "تكاملات الذكاء الاصطناعي", "خطّط لربط مساحة العمل عبر بروتوكول سياق النماذج (MCP). ما زلنا نتحقق من توافق التطبيقات."),
    "mcp-guide": ("MCP connection guide", "Use this checklist with an approved test workspace. There is no public production endpoint.",
                  "دليل الاتصال عبر MCP", "استخدم هذه القائمة مع مساحة اختبار معتمدة. لا تتوفر نقطة اتصال عامة للإنتاج."),
    "research": ("Public research", "Inspect the source, observation date and limitations before using a number in a brief.",
                 "أبحاث عامة", "راجع المصدر وتاريخ الرصد وحدود البيانات قبل استخدام أي رقم في تقرير."),
    "industries": ("Research by industry", "A useful comparison starts with the way a customer chooses a product.",
                   "البحث حسب القطاع", "تبدأ المقارنة المفيدة بفهم طريقة اختيار العميل للمنتج."),
    "software": ("Software and apps", "Investigate changes in attention around a release, a pricing change or a new feature.",
                 "البرمجيات والتطبيقات", "ادرس تغيّر الاهتمام مع إطلاق إصدار أو تغيير سعر أو طرح ميزة جديدة."),
    "retail": ("Retail and ecommerce", "Put changes in interest alongside product availability, promotions and seasonal demand.",
               "التجزئة والتجارة الإلكترونية", "قارن تغيّر الاهتمام بتوفّر المنتجات والعروض والطلب الموسمي."),
    "compare": ("Compare research methods", "Choose a workflow based on sources, permissions and how often your team needs updates.",
                "قارن طرق البحث", "اختر طريقة عمل تناسب مصادر فريقك وصلاحياته وتكرار حاجته إلى التحديثات."),
    "compare-volume": ("Flowstack and Volume", "A comparison of published offers and current coverage, reviewed 30 December 2026. Verify terms with each vendor.",
                       "مقارنة بين Flowstack وVolume", "مقارنة بين العروض المنشورة والتغطية الحالية بتاريخ 30 ديسمبر 2026. راجع الشروط لدى كل مزوّد."),
    "compare-manual": ("Flowstack and manual research", "Decide which checks to repeat automatically and where you need a person to read the source.",
                       "مقارنة بين Flowstack والبحث اليدوي", "حدّد الفحوص التي تريد تكرارها آليًا والمواضع التي تحتاج إلى قراءة بشرية للمصدر."),
    "blog": ("Field notes", "Practical lessons from the English and Arabic research series.",
             "مدوّنة البحث", "دروس عملية من سلسلة الأبحاث باللغتين العربية والإنجليزية."),
    "docs": ("Getting started", "From your first sign-in to a watchlist you can review.",
             "دليل البداية", "من أول تسجيل دخول إلى إنشاء قائمة متابعة قابلة للمراجعة."),
    "help": ("Help center", "Answers about access, missing readings, trials and account controls.",
             "مركز المساعدة", "إجابات عن الدخول والقراءات المفقودة والتجربة وإعدادات الحساب."),
    "contact": ("Contact the team", "Save a support request for review. This preview stores your message internally. No email is sent.",
                "تواصل مع الفريق", "احفظ طلب دعم للمراجعة. تُحفظ رسالتك داخليًا في هذه النسخة دون إرسال بريد إلكتروني."),
    "enterprise": ("Enterprise inquiry", "Tell us about seats, markets and data permissions. Requests are saved internally for review. No quote or contract is issued.",
                   "استفسار للمؤسسات", "أخبرنا عن عدد الأعضاء والأسواق وتصاريح البيانات. يُحفظ الطلب داخليًا للمراجعة دون إصدار عرض سعر أو عقد."),
    "status": ("Service availability", "Preview scope reviewed 30 December 2026. This page is maintained manually and does not measure uptime.",
               "حالة الخدمات", "آخر مراجعة لنطاق النسخة التجريبية في 30 ديسمبر 2026. نحدّث هذه الصفحة يدويًا ولا تقيس مدة التشغيل."),
    "privacy": ("Privacy policy draft", "Preview notice for evaluation only. Controller details, legal bases, processors, transfers and retention schedules require review before launch.",
                "مسودة سياسة الخصوصية", "إشعار للتقييم فقط. قبل الإطلاق نحتاج إلى مراجعة هوية المسؤول والأسس القانونية والمعالجين وعمليات النقل ومدد الاحتفاظ."),
    "terms": ("Terms of service draft", "Proposed terms for review. Commercial enrollment is closed and final jurisdiction, consumer rights and refund terms remain open.",
              "مسودة شروط الخدمة", "شروط مقترحة للمراجعة. الاشتراك التجاري مغلق، ولم تُعتمد بعد الولاية القانونية وحقوق المستهلك وشروط الاسترداد."),
    "cookies": ("Cookie preferences", "Choose whether to allow optional cookies. This preview uses no third-party analytics.",
                "تفضيلات ملفات الارتباط", "اختر السماح بملفات الارتباط الاختيارية أو رفضها. لا تستخدم هذه النسخة تحليلات من أطراف خارجية."),
    "delete-account": ("Delete your account", "Save any records you need before requesting deletion. Removing your account may affect access to shared work.",
                       "حذف الحساب", "احفظ السجلات التي تحتاج إليها قبل طلب الحذف. قد يؤثر حذف الحساب في الوصول إلى العمل المشترك."),
}

_CLIENTS = {
    "claude": ("Claude", "Look for Connectors in settings and confirm your plan permits custom remote connectors.",
               "افتح قسم الموصلات في الإعدادات وتحقق من أن خطتك تسمح بموصلات بعيدة مخصصة."),
    "chatgpt": ("ChatGPT", "Ask your workspace administrator whether custom apps and developer mode are approved.",
                "اسأل مسؤول مساحة العمل عن السماح بالتطبيقات المخصصة ووضع المطوّر."),
    "codex": ("Codex", "Review the MCP server configuration for the active project. Keep authentication outside the repository.",
              "راجع إعداد خادم MCP للمشروع الحالي. احتفظ ببيانات المصادقة خارج المستودع."),
    "cursor": ("Cursor", "Review project MCP settings in the editor. Use a project-specific connection on a trusted workspace.",
               "راجع إعدادات MCP للمشروع في المحرّر. استخدم اتصالًا خاصًا بالمشروع ضمن مساحة موثوقة."),
}
for code, (client, _, _) in _CLIENTS.items():
    _PAGES[code] = (f"Connect {client}", "Preparation guide only. End-to-end connection has not been verified.",
                    f"ربط {client}", "دليل للتحضير فقط. لم نتحقق بعد من الاتصال الكامل.")

paths = [slug for slug in _PAGES if slug != "home"]

# Each entry has a heading and text in both languages. No HTML in the catalog.
_COPY = {
    "product": [
        ("Find a peer", "Enter a public business domain. You decide whether to share it with Wikidata for suggestions.",
         "ابحث عن شركة مشابهة", "أدخل نطاقًا تجاريًا عامًا. أنت تقرّر إن كنت تريد مشاركته مع ويكي بيانات للحصول على اقتراحات."),
        ("Read the evidence", "Check daily Wikipedia pageviews against the dates of announcements. Record competing explanations for any change.",
         "راجع الدليل", "قارن مشاهدات ويكيبيديا اليومية بتواريخ الإعلانات، وسجّل تفسيرات بديلة لأي تغيّر.")],
    "features": [
        ("Available for testing", "Public company suggestions and daily attention readings in English and Arabic use open data.",
         "متاح للاختبار", "تستخدم اقتراحات الشركات العامة وقراءات الاهتمام اليومية بالعربية والإنجليزية بيانات مفتوحة."),
        ("Awaiting approval", "Commercial social, ad and creator feeds require additional rights. Remote assistants still need independent client tests.",
         "بانتظار الاعتماد", "تتطلب مصادر الشبكات الاجتماعية والإعلانات وصنّاع المحتوى حقوقًا إضافية. ويحتاج المساعدون إلى اختبارات مستقلة.")],
    "competitors": [
        ("Check the match", "A shared industry may connect a manufacturer to a retailer. Compare customer, region and price point before saving.",
         "تحقق من التطابق", "قد يربط القطاع نفسه بين مصنع ومتجر. قارن العملاء والمنطقة ومستوى السعر قبل الحفظ."),
        ("Watch the right topic", "Select the exact article and language. A company, founder and flagship product may each have different audiences.",
         "اختر الموضوع المناسب", "حدّد المقالة واللغة بدقة. قد يختلف جمهور الشركة عن جمهور مؤسسها أو منتجها الرئيسي.")],
    "ads": [
        ("Keep the context", "Record the library, advertiser, country and observation date together. A missing day can reflect an outage.",
         "احتفظ بالسياق", "سجّل المكتبة والمعلن والبلد وتاريخ الرصد معًا. قد يعود غياب يوم إلى انقطاع الخدمة."),
        ("Separate reach from return", "A visible ad confirms a placement. Profitability requires costs, attributed conversions and a defined window.",
         "افصل الوصول عن العائد", "ظهور الإعلان يثبت عرضه. قياس الربح يتطلب معرفة التكلفة والتحويلات المنسوبة له والفترة الزمنية.")],
    "viral": [
        ("Compare like with like", "Compare posts at a similar age on the same platform. Flag missing days and paid distribution.",
         "قارن عينات متكافئة", "قارن منشورات متقاربة العمر على المنصة نفسها. حدّد الأيام المفقودة والترويج المدفوع."),
        ("Test a single change", "Vary the opening while holding format and audience steady. Keep a reference example and a result that challenged your guess.",
         "اختبر تغييرًا واحدًا", "غيّر الافتتاحية مع تثبيت الصيغة والجمهور. احتفظ بمثال مرجعي ونتيجة خالفت توقّعك.")],
    "creators": [
        ("Review the work", "Look at a sequence of public examples and record audience fit, language and recurring formats.",
         "راجع الأعمال", "راجع سلسلة أمثلة عامة وسجّل ملاءمة الجمهور واللغة والصيغ المتكررة."),
        ("Check attribution", "Keep an explicit sponsorship disclosure with its source. A brand mention alone leaves the relationship unknown.",
         "تحقق من نسبة الشراكة", "احتفظ بإفصاح الرعاية الصريح مع مصدره. مجرد ذكر العلامة لا يحسم طبيعة العلاقة.")],
    "integrations": [
        ("Specify the task", "Begin with one read-only question about a selected workspace and ask for dated sources.",
         "حدّد المهمة", "ابدأ بسؤال للقراءة فقط حول مساحة محددة واطلب مصادر مؤرخة."),
        ("Review access", "Confirm the client, workspace and requested operations before consenting. Never paste a credential into a chat.",
         "راجع الصلاحيات", "تحقق من التطبيق ومساحة العمل والعمليات المطلوبة قبل الموافقة. لا تلصق بيانات الدخول في المحادثة.")],
    "mcp-guide": [
        ("01   Server address", "Use the approved HTTPS staging origin with the path /mcp/ in a compatible HTTP client. Keep credentials out of URLs.",
         "01   عنوان الخادم", "استخدم عنوان بيئة الاختبار المعتمد عبر HTTPS مع المسار ‎/mcp/‎ في تطبيق HTTP متوافق. لا تضع بيانات الدخول في الرابط."),
        ("02   Access", "Use an administrator-approved grant for one workspace. Stop if a client requests broader access than expected.",
         "02   الصلاحيات", "استخدم تفويضًا معتمدًا لمساحة واحدة. توقّف إذا طلب التطبيق صلاحيات أوسع مما توقعت."),
        ("03   Verification", "Initialize the session and list tools. Test the smallest allowed read, revoke access and confirm the same read fails.",
         "03   التحقق", "ابدأ الجلسة واعرض الأدوات. اختبر أصغر قراءة مسموحة، ثم ألغِ التفويض وتأكد من فشل تكرارها.")],
    "research": [
        ("11,696 daily observations", "Eight historical article series, four in each language, had complete calendars. The evaluation period ends 31 December 2025.",
         "11,696 قراءة يومية", "اكتملت سجلات ثماني مقالات تاريخية، أربع بكل لغة. تنتهي فترة التقييم في 31 ديسمبر 2025."),
        ("Seven missed peaks", "The English test detected two of nine high-attention days. Arabic had no qualifying positive days. Neither reached the 30-event minimum for conclusions.",
         "سبع قمم لم يرصدها الاختبار", "رصد الاختبار الإنجليزي يومين من تسعة أيام مرتفعة الاهتمام. لم تظهر حالات مؤهلة في العينة العربية. لم تبلغ أي عينة الحد الأدنى البالغ 30 حالة.")],
    "software": [
        ("Before a launch", "Follow the company and product articles separately. Mark the public release date and the preceding week.",
         "قبل الإطلاق", "تابع مقالة الشركة ومقالة المنتج كلًّا على حدة. حدّد تاريخ الإصدار العام والأسبوع السابق له."),
        ("After a launch", "Check whether attention lasted beyond the announcement. Use your own activation numbers to assess adoption.",
         "بعد الإطلاق", "تحقق من استمرار الاهتمام بعد الإعلان. استخدم أرقام التفعيل لديك لتقييم تبنّي المنتج.")],
    "retail": [
        ("Match the season", "Compare similar promotion windows in the same market. A holiday can move the whole category.",
         "راعِ الموسم", "قارن فترات عروض متشابهة في السوق نفسها. قد تؤثّر العطلة في القطاع كله."),
        ("Check stock", "Review availability and delivery changes before attributing a sales difference to creative work.",
         "تحقق من المخزون", "راجع تغيّر التوفّر والتوصيل قبل نسبة فرق المبيعات إلى المحتوى الإعلاني.")],
    "compare-volume": [
        ("Volume", "The public Core offer lists $49 per month, five monitored competitors and social and ad lookups. We have not independently tested its coverage.",
         "Volume", "تعرض خطة Core المنشورة سعر 49 دولارًا شهريًا لمتابعة خمسة منافسين والبحث في الشبكات والإعلانات. لم نختبر التغطية بشكل مستقل."),
        ("Flowstack", "The proposed Starter plan includes five watches for $29 a month. The preview offers bilingual article attention and peer suggestions. Social and ad feeds remain closed.",
         "Flowstack", "تتضمن خطة Starter المقترحة خمس متابعات مقابل 29 دولارًا شهريًا. تتيح النسخة التجريبية قراءات المقالات بلغتين واقتراحات الشركات. مصادر الشبكات والإعلانات مغلقة.")],
    "compare-manual": [
        ("Manual review", "A reviewer can check a one-off claim against a press release and choose exactly which words to cite.",
         "المراجعة اليدوية", "يستطيع المراجع مطابقة ادعاء محدّد مع بيان صحفي واختيار الكلمات التي سيقتبسها بدقة."),
        ("Scheduled readings", "Use a watch for repeatable counts. Review interruptions and competing explanations before acting on movement.",
         "القراءات المجدولة", "استخدم المتابعة للعدّ المتكرر. راجع الانقطاعات والتفسيرات المحتملة قبل اتخاذ القرار.")],
    "blog": [
        ("30 December 2026 · The missing denominator", "The Arabic evaluation had no high-attention days under our rule. Reporting zero recall would suggest a missed event. We left recall undefined.",
         "30 ديسمبر 2026 · حين يغيب المقام", "لم تسجّل العينة العربية أيامًا مرتفعة الاهتمام وفق قاعدتنا. إعلان نسبة استدعاء صفرية يوحي بإغفال حدث. تركناها غير معرّفة."),
        ("30 December 2026 · Which language?", "Choose the article that readers actually use. Check alternative names and redirects, then keep the same article throughout the comparison.",
         "30 ديسمبر 2026 · أيّ لغة نختار؟", "اختر المقالة التي يستخدمها القرّاء فعلًا. راجع الأسماء البديلة والتحويلات ثم التزم بالمقالة نفسها طوال المقارنة.")],
    "docs": [
        ("01   Sign in", "Create an account and verify your email when prompted. Select the workspace that should own the research.",
         "01   الدخول", "أنشئ حسابًا وأكّد بريدك عند الطلب. اختر مساحة العمل التي ستحتفظ بالبحث."),
        ("02   Find a company", "Use a public business domain for suggestions. Remove paths, query strings and private addresses.",
         "02   ابحث عن شركة", "استخدم نطاق شركة عامًا للحصول على اقتراحات. احذف المسارات ومعاملات البحث والعناوين الخاصة."),
        ("03   Review readings", "Try en:Apple_Inc. or ar:جوجل for article attention. Check the observation date and source before sharing.",
         "03   راجع القراءات", "جرّب ‎en:Apple_Inc.‎ أو ‎ar:جوجل‎ لقراءة الاهتمام بالمقالات. تحقّق من تاريخ الرصد والمصدر قبل المشاركة.")],
    "help": [
        ("Why is a day missing?", "Some public data arrives late. Check the latest successful observation and revisit the source. Missing days stay blank.",
         "لماذا ينقص يوم؟", "تتأخر بعض البيانات العامة. راجع آخر رصد ناجح ثم ارجع إلى المصدر. تبقى الأيام المفقودة فارغة."),
        ("Can I be charged?", "Paid checkout is closed. The three-day trial does not authorize a payment.",
         "هل ستُخصم رسوم؟", "الدفع مغلق. التجربة لثلاثة أيام لا تسمح بخصم أي مبلغ."),
        ("Can’t get in?", "Use the password reset link on the sign-in page. If the test environment cannot deliver mail, contact support without sharing credentials.",
         "تعذّر الدخول؟", "استخدم رابط إعادة تعيين كلمة المرور في صفحة الدخول. إذا تعذّر تسليم البريد في بيئة الاختبار فتواصل مع الدعم دون مشاركة بيانات الدخول.")],
    "status": [
        ("Open data · Preview", "Wikipedia article counts and Wikidata suggestions depend on public services. Availability can vary.",
         "البيانات المفتوحة · تجريبي", "تعتمد قراءات ويكيبيديا واقتراحات ويكي بيانات على خدمات عامة قد يتفاوت توفّرها."),
        ("Commercial services · Closed", "Live social acquisition, paid billing and production delivery are outside this preview.",
         "الخدمات التجارية · مغلقة", "جمع بيانات الشبكات المباشر والدفع والإرسال الفعلي خارج نطاق هذه النسخة.")],
    "privacy": [
        ("Data and purpose", "Account identifiers, membership, watches, usage and support submissions help operate the workspace, enforce limits and process requests.",
         "البيانات والغرض", "تساعد معرّفات الحساب والعضوية والمتابعات والاستخدام وطلبات الدعم على تشغيل المساحة وتطبيق الحدود ومعالجة الطلبات."),
        ("External sources", "When requested, a public company domain goes to Wikidata and an article title goes to Wikimedia. Avoid confidential terms and personal identifiers.",
         "المصادر الخارجية", "عند الطلب يُرسل نطاق الشركة العام إلى ويكي بيانات وعنوان المقالة إلى ويكيميديا. تجنّب المصطلحات السرّية والبيانات الشخصية."),
        ("Your choices", "Use the workspace for account export and deletion. Ask support about corrections or records outside your account.",
         "خياراتك", "استخدم مساحة العمل لتصدير الحساب وحذفه. استفسر من الدعم عن التصحيحات أو السجلات خارج حسابك.")],
    "terms": [
        ("Responsible use", "Use only workspaces and materials you are authorized to access. Respect source licenses and protect account credentials.",
         "الاستخدام المسؤول", "استخدم المساحات والمواد المصرح لك بها فقط. احترم تراخيص المصادر واحمِ بيانات دخولك."),
        ("Research limits", "Coverage may be delayed or incomplete. Verify important claims at the source. No outcome or return is guaranteed.",
         "حدود البحث", "قد تتأخر التغطية أو تنقص. تحقّق من الادعاءات المهمة من المصدر. لا توجد ضمانات للنتائج أو العائد.")],
    "cookies": [
        ("Essential settings", "Session, form protection and preference cookies support sign-in, secure requests and language choices.",
         "الإعدادات الأساسية", "تساعد ملفات الجلسة وحماية النماذج والتفضيلات على تسجيل الدخول وتأمين الطلبات وحفظ اختيار اللغة."),
        ("Optional settings", "You can change this choice here at any time. Declining optional cookies keeps the core workspace available.",
         "الإعدادات الاختيارية", "يمكنك تغيير اختيارك هنا في أي وقت. يمكنك رفض الملفات الاختيارية والاستمرار في استخدام مساحة العمل الأساسية.")],
    "delete-account": [
        ("Before deletion", "Sign in and export your data from the workspace. If you manage shared work, arrange another owner first.",
         "قبل الحذف", "سجّل الدخول وصدّر بياناتك من مساحة العمل. إن كنت تدير عملًا مشتركًا فرتّب نقل الملكية أولًا."),
        ("Request removal", "Use the account deletion control in the workspace. Contact support for inaccessible accounts or questions about shared records and backup retention.",
         "طلب الإزالة", "استخدم خيار حذف الحساب في مساحة العمل. تواصل مع الدعم إذا تعذّر الدخول أو للاستفسار عن السجلات المشتركة والنسخ الاحتياطية.")],
}

_RELATED = {
    "home": ("competitors", "research", "integrations"),
    "product": ("features", "industries", "compare"),
    "features": ("competitors", "ads", "viral", "creators", "integrations", "research"),
    "competitors": ("industries", "research"),
    "ads": ("research", "creators"),
    "viral": ("research", "blog"),
    "creators": ("ads", "viral"),
    "integrations": ("mcp-guide", *_CLIENTS),
    "mcp-guide": tuple(_CLIENTS),
    "industries": ("software", "retail"),
    "software": ("competitors", "research"),
    "retail": ("competitors", "ads"),
    "compare": ("compare-manual", "compare-volume"),
    "compare-manual": ("pricing", "features"),
    "compare-volume": ("pricing", "status"),
    "blog": ("research", "docs"),
    "docs": ("competitors", "mcp-guide", "help"),
    "help": ("contact", "delete-account", "status"),
    "status": ("contact", "research"),
    "privacy": ("cookies", "delete-account", "contact"),
    "terms": ("privacy", "contact"),
    "delete-account": ("contact", "privacy"),
}
_PLANS = (("Starter", 29, 5, 1), ("Pro", 89, 20, 3), ("Scale", 199, 60, 10))
_DAILY = (3649, 3310, 3260, 3246, 3391, 3332, 3548)


@require_safe
def page(request, slug="home"):
    if slug not in _PAGES:
        raise Http404
    ar = request.LANGUAGE_CODE == "ar"
    offset = 2 if ar else 0

    def localized(pair):
        return pair[offset:offset + 2]

    title, description = localized(_PAGES[slug])
    copy = [localized(row) for row in _COPY.get(slug, ())]
    related = _RELATED.get(slug, ())
    if slug in _CLIENTS:
        name, en, arabic = _CLIENTS[slug]
        copy = [(name, arabic if ar else en), localized(_COPY["integrations"][1])]
        related = ("mcp-guide", "help")
    root = request.build_absolute_uri(request.path)
    lang = "ar" if ar else "en"
    response = render(request, "saas/site.html", {
        "slug": slug, "ar": ar, "title": title, "description": description, "copy": copy,
        "related": [(key, *localized(_PAGES[key])) for key in related],
        "plans": _PLANS,
        "days": [(23 + i, count, 24 + 64 * i, round(170 - (count - 3100) * 0.23))
                 for i, count in enumerate(_DAILY)],
        "canonical": root + "?lang=" + lang, "root": root,
        "evidence": "https://github.com/TheHalfmoon/Flowstack/blob/"
                    "a28b30685271d2c1ed1be7bb987cb4106e8cdd30/docs/evidence/attention-results.md",
        "counts": "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
                  "en.wikipedia.org/all-access/user/Apple_Inc./daily/20261223/20261229",
    })
    response.headers["Content-Language"] = lang
    return response
