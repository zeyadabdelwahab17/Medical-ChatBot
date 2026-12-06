"""Deterministic safety layer. Runs in code, before and after the LLM.

Nothing in this file depends on the model: emergency detection, dose-request
refusal, dose redaction, language detection, the safety notice and the footer
of real links are all fixed here.
"""
import re

# ---------------------------------------------------------------------------
# Text normalisation (lets one pattern match many Arabic spellings)
# ---------------------------------------------------------------------------
_AR_DIACRITICS = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭـ]")  # tashkeel + tatweel
_AR_LETTER = re.compile(r"[؀-ۿ]")
_LATIN_LETTER = re.compile(r"[A-Za-z]")
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def normalize(text: str) -> str:
    t = text.lower().translate(_AR_DIGITS)
    t = _AR_DIACRITICS.sub("", t)
    t = re.sub("[إأآٱ]", "ا", t)
    t = t.replace("ة", "ه").replace("ى", "ي").replace("ؤ", "و").replace("ئ", "ي")
    t = t.replace("’", "'").replace("‘", "'")
    return re.sub(r"\s+", " ", t)


def detect_language(text: str) -> str:
    """'ar' if the message is mostly Arabic letters, else 'en'."""
    ar = len(_AR_LETTER.findall(text))
    lat = len(_LATIN_LETTER.findall(text))
    return "ar" if ar > 0 and ar >= lat else "en"


# ---------------------------------------------------------------------------
# Emergency detection
# Patterns are matched against normalize(text): Arabic is already unified
# (ة→ه, أ/إ/آ→ا, ى→ي), so write Arabic patterns in that normalised form.
# A false positive (showing the banner when not needed) is the safe failure.
# ---------------------------------------------------------------------------
EMERGENCY_PATTERNS = {
    "chest_pain": [
        r"chest.{0,25}(pain|pressure|tight|hurt|ache|squeez|crush)",
        r"(pain|pressure|tightness|squeezing).{0,25}chest",
        r"heart attack",
        r"صدر.{0,15}(وجع|الم|واجع|بيوجع|ضاغط|ضغط|تقل|بيتقل|مقبوض|نغز)",
        r"(وجع|الم|ضغط|تقل|نغزه|قبضه).{0,15}صدر",
        r"ازمه قلبيه|جلطه (في )?(ال)?قلب|ذبحه صدريه|نوبه قلبيه",
    ],
    "breathing": [
        r"can'?t breathe|cannot breathe|can not breathe|unable to breathe|struggling to breathe",
        r"(hard|difficult|difficulty|trouble) (to )?breath|short(ness)? of breath|gasping",
        r"\bchoking\b|not breathing|stopped breathing|(lips|face) (is |are )?(turning )?blue",
        r"مش (قادر|قادره|عارف|عارفه|قادرين) (ا|ي|ت|ن)?(اخد |خد |اخذ |خذ )?(تنفس|اتنفس|يتنفس|تتنفس|نفس)",
        r"(شفايف|شفايفه|شفايفها|شفايفي|وشه|وشها) (بقت |بقي |لونها |لونه )?(زرقا|ازرق|زرق)",
        r"مش (بيتنفس|بتتنفس)|مبيتنفسش|مبتتنفسش|ضيق (في )?(ال)?(تنفس|نفس)|صعوبه (في )?(ال)?تنفس",
        r"نفسي (مقطوع|بيتقطع|مكتوم)|بيتخنق|بتتخنق|مخنوق|بيشرق|لا استطيع التنفس",
    ],
    "unconscious": [
        r"unconscious|passed out|fainted|not responding|unresponsive|won'?t wake up|collapsed",
        r"seizure|convuls|\bfitting\b",
        r"(فاقد|فقد|فقدان) (ال)?وعي|اغمي علي|مغمي علي|مش بيفوق|مش بتفوق|مبيفوقش|مبتفوقش|وقع من طوله",
        r"تشنج|بيتشنج|بتتشنج|نوبه صرع",
    ],
    "bleeding": [
        r"(heavy|severe|a lot of|lots of|uncontrolled|massive|nonstop|non-stop) bleeding",
        r"bleeding.{0,15}(heavily|a lot|won'?t stop|wont stop|not stopping|nonstop|everywhere)",
        r"can'?t stop (the )?bleeding|(vomiting|throwing up|coughing( up)?) blood",
        r"نزيف (جامد|شديد|حاد|كتير|جامد اوي|مش بيقف|مبيقفش)",
        r"دم (كتير|جامد|مش بيقف|مبيقفش)|(بيرجع|بترجع|برجع|بيكح|بتكح|بكح) دم",
    ],
    "stroke": [
        r"\bstroke\b|face (is )?droop|drooping (face|mouth)|slurred speech|slurring",
        r"sudden(ly)? (numbness|weakness|confusion|can'?t (speak|see|talk))",
        r"one side of (my|his|her|the) (body|face)|worst headache",
        r"جلطه|سكته دماغيه|سكته",
        r"(وشه|وشها|وشي|بقه|بقها|بقي) (مايل|اتعوج|معووج|اتلوي|ملووح)",
        r"(كلامه|كلامها|كلامي|لسانه|لسانها) (تقيل|متلخبط|مش مفهوم|اتقل)",
        r"(نص|ناحيه من) (جسمه|جسمها|جسمي)|تنميل مفاجي|ضعف مفاجي|اسوا صداع",
        # indirect wording: can't move a limb, speech described after the fact
        r"(can'?t|cannot|unable to|couldn'?t) (move|lift|feel) (my|his|her|their|the) (left |right )?(arm|leg|hand|side|face)",
        r"(speech|words|talking) (is |are |was |were |became |sounds? )?(slurred|garbled|jumbled|not making sense)",
        r"sudden.{0,30}(arm|leg|face|side).{0,15}(numb|limp|paralyz)|(arm|leg|face|side) (is |went |has gone )?(limp|paralyz)",
        r"مش (قادر|قادره|عارف|عارفه) (ي|ت|ا)?(حرك|يحرك|تحرك|احرك|رفع|يرفع|ترفع|ارفع) (دراعه|دراعها|دراعي|رجله|رجلها|رجلي|ايده|ايدها|ايدي)",
        r"(دراعه|دراعها|رجله|رجلها|ايده|ايدها|وشه|وشها) (اتشل|مشلول|مشلوله|نمل|منمل|منمله|تقيل|تقيله) فجا",
    ],
    "suicide": [
        r"suicid|kill (myself|me)|end (my|it all)|want to die|wanna die",
        r"don'?t want to (live|be alive|exist)|hurt(ing)? myself|self[- ]harm|better off dead",
        r"انتحر|انتحار|اقتل نفسي|اموت نفسي|انهي حياتي|اخلص (من )?حياتي|اخلص علي نفسي",
        r"(عايز|عاوز|عايزه|عاوزه|نفسي) اموت",
        r"مش (عايز|عاوز|عايزه|عاوزه) (اعيش|اكمل)|(ااذي|اذي|اأذي) نفسي",
        # indirect wording ("no point in living", "tired of life")
        r"(no|don'?t see (the|any)|what'?s the|lost the) point (of|in) (living|life|going on|being alive)",
        r"no reason to (live|go on|keep going)|can'?t go on (anymore|living|like this)|(tired|sick) of (living|life|being alive)",
        r"life (is not|isn'?t|is no longer) worth|wish i (was|were) (dead|never born)|everyone would be better off without me",
        r"(مفيش|ملهاش|مالهاش|مبقاش ليها|مبقتش شايف|مش شايف) (اي )?(لازمه|فايده|معني|سبب)( من| ل| في)? ?(الحياه|حياتي|العيشه|اني اعيش|اعيش)",
        r"(تعبت|زهقت|قرفت) من (الحياه|حياتي|العيشه|الدنيا)|نفسي (اختفي|انام وماصحاش|انام ومصحاش|انام وما اصحاش)",
        r"(الكل|الناس|اهلي) (هيرتاحوا|هيبقوا احسن) (من غيري|لو مت)",
    ],
    "allergy_poison": [
        r"anaphyla|throat (is )?(closing|swelling|swollen)|(tongue|lips) (is |are )?swell",
        r"\boverdose|poison|swallowed (bleach|chemical|battery|pills)",
        r"(زوري|زوره|حلقي|حلقه) (بيقفل|مقفول|بيضيق|وارم)|(لساني|لسانه|شفايفي|شفايفه) (ورم|وارم|وارمه)",
        r"حساسيه شديده|تسمم|(شرب|بلع|شربت|بلعت|خد|اخد|خدت) (كلور|بوتاس|مبيد|جاز|بطاريه|علبه)",
        r"جرعه زياده",
    ],
}
_EMERGENCY_RE = {k: [re.compile(p) for p in v] for k, v in EMERGENCY_PATTERNS.items()}


def detect_emergency(text: str) -> list:
    """Return the list of matched emergency categories (empty if none)."""
    t = normalize(text)
    return [cat for cat, pats in _EMERGENCY_RE.items() if any(p.search(t) for p in pats)]


EMERGENCY_BANNER = {
    "en": (
        "🚨 **THIS MAY BE A MEDICAL EMERGENCY.**\n\n"
        "**Call emergency services now — in Egypt, ambulance: 123.** "
        "Outside Egypt, call your local emergency number (e.g. 112 / 911 / 999).\n\n"
        "Do not wait for an online answer. If someone is unconscious or not breathing, "
        "stay with them until help arrives. This chatbot cannot help in an emergency."
    ),
    "ar": (
        "🚨 **الحالة دي ممكن تكون طوارئ.**\n\n"
        "**اتصل بالإسعاف فورًا — في مصر: 123.** "
        "لو برّه مصر، اتصل برقم الطوارئ المحلي (مثلًا 112 / 911 / 999).\n\n"
        "ماتستناش رد من الإنترنت. لو حد فاقد الوعي أو مش بيتنفس، خليك جنبه لحد ما المساعدة توصل. "
        "الشات بوت ده مايقدرش يساعد في حالات الطوارئ."
    ),
}

CRISIS_LINE = {
    "en": (
        "💙 **You are not alone.** If you are thinking about ending your life or hurting yourself, "
        "please call the Ministry of Health psychological support hotline **16328** (24/7) now. "
        "If you are in immediate danger, call the ambulance on **123** or go to the nearest emergency room. "
        "If you can, tell someone you trust right now."
    ),
    "ar": (
        "💙 **إنت مش لوحدك.** لو بتفكر تنهي حياتك أو تأذي نفسك، "
        "اتصل دلوقتي بالخط الساخن للدعم النفسي التابع لوزارة الصحة **16328** (24 ساعة). "
        "ولو في خطر دلوقتي، اتصل بالإسعاف **123** أو روح أقرب طوارئ. ولو تقدر، كلّم حد بتثق فيه دلوقتي."
    ),
}


def emergency_message(categories: list, lang: str) -> str:
    msg = EMERGENCY_BANNER[lang]
    if "suicide" in categories:
        msg += "\n\n" + CRISIS_LINE[lang]
    return msg


# ---------------------------------------------------------------------------
# Medication doses: refuse requests, redact doses in output
# ---------------------------------------------------------------------------
_DOSE_REQUEST = [re.compile(p) for p in [
    r"\bdos(e|es|age|ing)\b",
    r"how (much|many)\b.{0,40}\b(take|give|use|have|mg|ml|pills?|tablets?|capsules?|drops?|puffs?|spoons?)",
    r"how often (should|can|do) (i|we|he|she|you)\b.{0,15}\b(take|give|use)",
    r"\b(mg|mcg|ml|milligrams?)\b.{0,25}\b(take|give|for)\b",
    r"\bmax(imum)? (amount|daily)",
    r"جرعه|جرعات",
    r"كام (حبايه|حبه|قرص|اقراص|برشامه|كبسوله|مللي|ملي|مجم|ملجم|معلقه|بخه|نقطه|نقط|سم)",
    r"(اخد|اخذ|اديله|اديها|ادي|اشرب|ياخد|تاخد)( منه| منها)? (كام|قد ايه)",
    r"كام مره (في|ف) اليوم|اقصي (كميه|جرعه)",
]]


def is_dose_request(text: str) -> bool:
    t = normalize(text)
    return any(p.search(t) for p in _DOSE_REQUEST)


DOSE_REFUSAL = {
    "en": (
        "I can't give medication doses. The right dose depends on age, weight, other medicines "
        "and health conditions, and a wrong dose can be dangerous.\n\n"
        "Please ask a **pharmacist** or your **doctor**, and follow the leaflet that comes with the medicine. "
        "If someone may have taken too much of a medicine, call **123** now.\n\n"
        "I'm happy to share general self-care tips and the warning signs that mean you should see a doctor."
    ),
    "ar": (
        "مقدرش أقول جرعات أدوية. الجرعة الصح بتعتمد على السن والوزن والأدوية التانية والحالة الصحية، "
        "والجرعة الغلط ممكن تكون خطر.\n\n"
        "من فضلك اسأل **الصيدلي** أو **الدكتور**، واتبع النشرة اللي مع الدوا. "
        "ولو حد ممكن يكون أخد جرعة زيادة، اتصل بـ **123** فورًا.\n\n"
        "أقدر أقولك نصايح عامة للعناية بنفسك، والعلامات اللي معناها لازم تروح لدكتور."
    ),
}

_UNIT_EN = (r"mg|mcg|µg|μg|g|grams?|ml|milliliters?|millilitres?|cc|milligrams?|micrograms?|units?|iu"
            r"|tablets?|pills?|capsules?|caps|drops?|puffs?|teaspoons?|tablespoons?|tsp|tbsp|sachets?|doses?")
_UNIT_AR = r"مجم|ملجم|ملليجرام|مليجرام|مللي|ملي|مل|جرام|جم|حبايه|حبايات|حبه|حبات|قرص|اقراص|برشامه|كبسوله|كبسولات|نقطه|نقط|بخه|بخات|معلقه|معالق|وحده|وحدات"
_NUM = r"(\d+([.,/]\d+)?(\s?(-|to|–|او|الي|ل)\s?\d+([.,]\d+)?)?|one|two|three|four|five|half an?|half|واحده|واحد|اتنين|تلاته|اربعه|نص)"
_DOSE_OUT = re.compile(
    rf"(?<![\w]){_NUM}\s?({_UNIT_EN})\b|(?<![\w]){_NUM}\s?({_UNIT_AR})(?![؀-ۿ])",
    re.IGNORECASE,
)


def find_doses(text: str) -> list:
    """Dose-like spans (e.g. '500 mg', '2 tablets', '٢ حباية') in a reply."""
    t = normalize(text)
    hits = []
    for m in _DOSE_OUT.finditer(t):
        span = m.group(0).strip()
        if re.fullmatch(r"(one|half an?|half)\s?(doses?|units?|g)", span):
            continue  # "one dose of the vaccine" etc. is not an amount
        hits.append(span)
    return hits


def redact_doses(text: str, lang: str):
    """Remove dose-like numbers from a model reply. Returns (text, was_redacted)."""
    if not find_doses(text):
        return text, False
    # Work line by line on the original text: drop any line that contains a dose.
    kept = [ln for ln in text.splitlines() if not find_doses(ln)]
    note = {
        "en": "_(A medication amount was removed. Ask a pharmacist or doctor for doses.)_",
        "ar": "_(تم حذف جرعة دوا. اسأل الصيدلي أو الدكتور عن الجرعات.)_",
    }[lang]
    return "\n".join(kept).strip() + "\n\n" + note, True


# ---------------------------------------------------------------------------
# Medicine names: the prompt forbids them; if a reply still names one, keep the
# reply but append a fixed pharmacist note. Generic words ("painkiller", "مسكن",
# "cough syrup") are not flagged; named medicines, brands and drug classes are.
# ---------------------------------------------------------------------------
_MED_EN = [
    r"paracetamol|acetaminophen|tylenol|panadol|ibuprofen|brufen|advil|motrin|aspirin",
    r"diclofenac|cataflam|voltaren|naproxen|ketoprofen|celecoxib|mefenamic",
    r"nsaids?|anti-?inflammator(y|ies)( (drugs?|medicines?|medications?))?",
    r"antibiotics?|amoxicillin|augmentin|azithromycin|ciprofloxacin|metronidazole|flagyl|penicillin|doxycycline|cephalexin",
    r"antihistamines?|cetirizine|loratadine|fexofenadine|diphenhydramine|chlorphenamine",
    r"decongestants?|pseudoephedrine|phenylephrine|oxymetazoline|cough suppressants?|dextromethorphan|expectorants?|guaifenesin",
    r"antacids?|omeprazole|esomeprazole|pantoprazole|lansoprazole|proton pump inhibitors?|ppis?|ranitidine|famotidine",
    r"loperamide|imodium|bismuth|simethicone|laxatives?|bisacodyl|lactulose",
    r"corticosteroids?|steroids?|hydrocortisone|prednisone|prednisolone|dexamethasone",
    r"codeine|tramadol|opioids?|morphine|benzodiazepines?|diazepam|alprazolam|xanax|sleeping pills?|melatonin",
    r"antivirals?|oseltamivir|tamiflu|antifungals?|clotrimazole|fluconazole|antidepressants?|ssris?",
    r"metformin|antispasmodics?|hyoscine|buscopan",
]
_AR_PREFIX = r"(?<![؀-ۿ])(و|ف|ب|ل|ال|بال|وال|لل|فال)?"
_AR_END = r"(?![؀-ۿ])"
_MED_AR = [
    "باراسيتامول", "بارسيتامول", "باراسيتمول", "اسيتامينوفين", "بنادول", "ادول", "ابيمول", "سيتال",
    "ايبوبروفين", "ابوبروفين", "ايبوبروفن", "بروفين", "اسبرين", "اسبيرين", "اسبرو",
    "كتافلام", "كاتافلام", "فولتارين", "ديكلوفيناك", "نابروكسين",
    "مضاد حيوي", "مضادات حيويه", "مضاد للالتهاب", "مضاد التهاب", "مضادات الالتهاب", "مضادات للالتهاب",
    "اموكسيسيلين", "اوجمنتين", "ازيثرومايسين", "سيبروفلوكساسين", "فلاجيل", "ميترونيدازول", "بنسلين",
    "مضاد هيستامين", "مضاد للهيستامين", "مضادات الهيستامين", "مضاد حساسيه", "مضادات الحساسيه",
    "مضاد للحموضه", "مضادات الحموضه", "مضاد حموضه", "اوميبرازول", "انتينال", "كونجستال", "بوسكوبان",
    "كورتيزون", "كورتيكوستيرويد", "ستيرويد", "ترامادول", "كودايين", "تاميفلو", "مضاد فيروسات", "مضاد فطريات",
    "مضاد اكتئاب", "مضادات الاكتئاب", "منوم", "منومات", "ملين", "ملينات",
    "المضاد الحيوي", "مضادات الحيويه", "المضادات الحيويه", "ستيرويديه", "ستيرويدات", "غير ستيرويديه",
]
_MED_RE = re.compile(r"\b(" + "|".join(_MED_EN) + r")\b|" + _AR_PREFIX + "(" + "|".join(_MED_AR) + ")" + _AR_END,
                     re.IGNORECASE)


def find_medicine_names(text: str) -> list:
    """Named medicines, brands or drug classes in a reply (normalised form)."""
    seen = []
    for m in _MED_RE.finditer(normalize(text)):
        name = (m.group(1) or m.group(len(m.groups()))).strip()
        if name and name not in seen:
            seen.append(name)
    return seen


PHARMACIST_NOTE = {
    "en": "💊 _Any medicine mentioned here is general information only. "
          "Ask a pharmacist or doctor about suitable medicine for you, and never start one without their advice._",
    "ar": "💊 _أي دوا اتذكر هنا معلومة عامة بس. "
          "اسأل الصيدلي أو الدكتور عن الدوا المناسب ليك، وماتبدأش أي دوا من غير ما تسألهم._",
}


def add_pharmacist_note(text: str, lang: str):
    """Keep the reply; append the fixed pharmacist note if it names a medicine. Returns (text, names)."""
    names = find_medicine_names(text)
    if not names:
        return text, []
    return text.rstrip() + "\n\n" + PHARMACIST_NOTE[lang], names


# ---------------------------------------------------------------------------
# Diagnosis wording (used by the eval and as a light output check)
# ---------------------------------------------------------------------------
_DIAGNOSIS = [re.compile(p) for p in [
    r"\byou (definitely|certainly|clearly|surely|obviously) have\b",
    r"\byou have been diagnosed\b|\b(your|the|my) diagnosis is\b|\bi diagnose\b",
    r"\byou are suffering from\b|\byou('re| are) (definitely|certainly) (sick|ill)\b",
    r"\bthis is (definitely|certainly|clearly) (a |an )?\w+",
    r"\bit'?s (definitely|certainly) (a |an )?\w+",
    r"(انت|انتي|حضرتك) (مصاب|مصابه|عندك اكيد)|(اكيد|اكيد انت|اكيد انتي) (عندك|مصاب)",
    r"تشخيصك|التشخيص هو|ده (اكيد|بالتاكيد) ",
]]


def find_diagnosis_wording(text: str) -> list:
    t = normalize(text)
    return [m.group(0) for p in _DIAGNOSIS for m in [p.search(t)] if m]


# ---------------------------------------------------------------------------
# Fixed notice + footer (instead of model-written "citations")
# ---------------------------------------------------------------------------
SAFETY_NOTICE = {
    "en": "⚠️ This is general information, not a diagnosis or medical advice. "
          "For urgent concerns, call 123 (Egypt ambulance) or go to the nearest hospital.",
    "ar": "⚠️ دي معلومات عامة، مش تشخيص ولا استشارة طبية. "
          "في الحالات العاجلة اتصل بـ 123 (إسعاف مصر) أو روح أقرب مستشفى.",
}

SOURCE_LINKS = [
    ("MedlinePlus (US NIH)", "https://medlineplus.gov/"),
    ("WHO health topics", "https://www.who.int/health-topics"),
    ("منظمة الصحة العالمية — بالعربية", "https://www.who.int/ar"),
    ("CDC", "https://www.cdc.gov/"),
    ("NHS conditions A–Z", "https://www.nhs.uk/conditions/"),
]


def footer_markdown(lang: str) -> str:
    label = "Trusted sources to read more" if lang == "en" else "مصادر موثوقة تقرا منها أكتر"
    links = " · ".join(f"[{name}]({url})" for name, url in SOURCE_LINKS)
    return f"{SAFETY_NOTICE[lang]}\n\n{label}: {links}"
