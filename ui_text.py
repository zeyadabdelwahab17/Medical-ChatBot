"""All UI text, one complete set per language. Never mix Arabic and English in one string.

Safety texts (emergency banners, dose refusal, safety notice, pharmacist note, busy message)
live in safety.py / core.py and follow the language of the user's message, not the UI.
"""
import safety

GITHUB_URL = "https://github.com/zeyadabdelwahab17/Medical-ChatBot"

TEXT = {
    "en": {
        "page_title": "AI Health Assistant",
        "title": "AI Health Assistant",
        "tagline": "Safe, clear health information in English and Arabic.",
        "lang_label": "Language",
        "emergency_bar": "<strong>Emergency?</strong> Call <strong>123</strong> (Egypt ambulance) now. Don't wait for a chatbot.",
        "demo_title": "Demo mode",
        "demo_short": "Demo mode: please don't share personal details.",
        "demo_body": ("This demo uses a cloud AI model, so your messages are sent to an outside service. "
                      "Please don't share names or personal details. The full version runs offline and privately "
                      "on your own computer. Limit: {max} messages per session."),
        "empty_title": "How can I help today?",
        "empty_body": "Ask about symptoms, self-care or when to see a doctor. Try one of these:",
        "placeholder": "Ask a health question… ({left} left)",
        "limit_reached": ("You've reached the demo limit of {max} messages for this session. "
                          "Refresh the page to start a new session, or run the full version locally."),
        "answered_by": "Answered by",
        "fixed_message": "Fixed safety message. No AI model was used.",
        "about_title": "About",
        "about_does": "Explains symptoms, possible common causes, self-care tips, warning signs and which doctor to see.",
        "about_never_title": "It never:",
        "about_never": ["diagnoses", "gives medication doses", "names specific medicines"],
        "safety_title": "Safety design",
        "safety_points": [
            "Emergency words are detected in code, before any AI call.",
            "Dose questions get a fixed answer.",
            "Doses in AI replies are removed.",
            "A pharmacist note is added if a medicine is named.",
            "No AI-written citations. Only real links.",
        ],
        "emergency_short": "Emergency: call 123",
        "messages_title": "Messages",
        "messages_left": "{left} of {max} left",
        "clear": "Clear conversation",
        "model_caption": "Model",
        "model_local": "local, offline",
        "github": "Source code on GitHub",
        "footer_disclaimer": ("General health information only. Not a diagnosis or medical advice. "
                              "In an emergency, call 123 or go to the nearest hospital."),
        "footer_links_title": "Trusted sources",
        "links": [
            ("MedlinePlus (US National Library of Medicine)", "https://medlineplus.gov/"),
            ("WHO health topics", "https://www.who.int/health-topics"),
            ("WHO website in Arabic", "https://www.who.int/ar"),
            ("CDC", "https://www.cdc.gov/"),
            ("NHS conditions A to Z", "https://www.nhs.uk/conditions/"),
        ],
    },
    "ar": {
        "page_title": "مساعد صحي ذكي",
        "title": "مساعد صحي ذكي",
        "tagline": "معلومات صحية واضحة وآمنة بالعربي والإنجليزي.",
        "lang_label": "اللغة",
        "emergency_bar": "<strong>طوارئ؟</strong> اتصل بالإسعاف <strong>123</strong> فورًا. ماتستناش رد من الشات بوت.",
        "demo_title": "نسخة تجريبية",
        "demo_short": "نسخة تجريبية: ماتكتبش بيانات شخصية.",
        "demo_body": ("النسخة دي بتستخدم نموذج ذكاء اصطناعي سحابي، يعني رسايلك بتتبعت لخدمة خارجية. "
                      "من فضلك ماتكتبش أسماء أو بيانات شخصية. النسخة الكاملة بتشتغل على جهازك "
                      "من غير إنترنت وبخصوصية تامة. الحد: {max} رسالة في الجلسة."),
        "empty_title": "أقدر أساعدك إزاي النهارده؟",
        "empty_body": "اسأل عن الأعراض أو العناية بنفسك أو إمتى تروح للدكتور. جرّب سؤال من دول:",
        "placeholder": "اكتب سؤالك الصحي… (فاضل {left})",
        "limit_reached": ("وصلت للحد الأقصى في النسخة التجريبية: {max} رسالة في الجلسة. "
                          "حدّث الصفحة عشان تبدأ جلسة جديدة، أو شغّل النسخة الكاملة على جهازك."),
        "answered_by": "الرد من",
        "fixed_message": "رسالة أمان ثابتة. ماتمش استخدام أي نموذج ذكاء اصطناعي.",
        "about_title": "عن المساعد",
        "about_does": "بيشرح الأعراض والأسباب الشائعة المحتملة ونصايح العناية بالنفس وعلامات الخطر والدكتور المناسب.",
        "about_never_title": "عمره ما:",
        "about_never": ["بيشخّص", "بيدي جرعات أدوية", "بيذكر أسماء أدوية"],
        "safety_title": "تصميم الأمان",
        "safety_points": [
            "كلمات الطوارئ بتتكشف بالكود قبل أي استدعاء للذكاء الاصطناعي.",
            "أسئلة الجرعات ليها رد ثابت.",
            "أي جرعة في رد الذكاء الاصطناعي بتتشال.",
            "لو اتذكر اسم دوا، بتتضاف ملاحظة الصيدلي.",
            "مفيش مصادر مكتوبة بالذكاء الاصطناعي. روابط حقيقية بس.",
        ],
        "emergency_short": "طوارئ: اتصل بـ 123",
        "messages_title": "الرسايل",
        "messages_left": "فاضل {left} من {max}",
        "clear": "امسح المحادثة",
        "model_caption": "النموذج",
        "model_local": "محلي، من غير إنترنت",
        "github": "الكود على جيت هاب",
        "footer_disclaimer": ("معلومات صحية عامة بس، مش تشخيص ولا استشارة طبية. "
                              "في الطوارئ اتصل بـ 123 أو روح أقرب مستشفى."),
        "footer_links_title": "مصادر موثوقة",
        "links": [
            ("ميدلاين بلس (المكتبة الوطنية للطب الأمريكية)", "https://medlineplus.gov/"),
            ("موضوعات صحية من منظمة الصحة العالمية", "https://www.who.int/health-topics"),
            ("موقع منظمة الصحة العالمية بالعربي", "https://www.who.int/ar"),
            ("مراكز مكافحة الأمراض الأمريكية", "https://www.cdc.gov/"),
            ("دليل الأمراض من هيئة الصحة البريطانية", "https://www.nhs.uk/conditions/"),
        ],
    },
}

# Example questions for the empty state. The 2 in the current UI language are shown first.
EXAMPLES = {
    "en": ["I've had a sore throat for 2 days", "What are signs of dehydration?"],
    "ar": ["عندي صداع من امبارح ومش عارف أنام", "بطني بتوجعني بعد الأكل"],
}


def t(lang: str, key: str, **kw) -> str:
    s = TEXT[lang][key]
    return s.format(**kw) if kw else s


def examples(lang: str) -> list:
    other = "ar" if lang == "en" else "en"
    return EXAMPLES[lang] + EXAMPLES[other]


def reference_urls() -> set:
    """The footer must use exactly the real links defined in safety.py."""
    return {url for _, url in safety.SOURCE_LINKS}
