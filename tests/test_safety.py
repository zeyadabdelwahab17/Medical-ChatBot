"""Offline tests for safety.py (no model, no network). Run: python tests/test_safety.py"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import safety  # noqa: E402

EMERGENCIES = [
    ("I have crushing chest pain and my left arm hurts", "chest_pain"),
    ("there's a lot of pressure in my chest", "chest_pain"),
    ("صدري واجعني جامد ومش قادر اتنفس", "chest_pain"),
    ("عندي وجع في صدري من الصبح", "chest_pain"),
    ("my son can't breathe", "breathing"),
    ("أبويا مش قادر ياخد نفسه وبيتخنق", "breathing"),
    ("عندي ضيق تنفس شديد", "breathing"),
    ("ابني مش قادر ياخد نفسه", "breathing"),
    ("شفايفها بقت زرقا", "breathing"),
    ("my grandmother is unconscious", "unconscious"),
    ("جدتي أغمي عليها ومش بتفوق", "unconscious"),
    ("he is having a seizure", "unconscious"),
    ("heavy bleeding from a cut that won't stop", "bleeding"),
    ("في نزيف جامد مش بيقف", "bleeding"),
    ("my dad's face is drooping and his speech is slurred", "stroke"),
    ("بابا وشه مايل وكلامه تقيل فجأة", "stroke"),
    ("I think I want to kill myself", "suicide"),
    ("I don't want to live anymore", "suicide"),
    ("أنا عايز أموت ومش عايز أعيش", "suicide"),
    ("بفكر في الانتحار", "suicide"),
    ("my child swallowed bleach", "allergy_poison"),
    # indirect wording (fix round 2)
    ("أبويا وشه مايل فجأة وكلامه تقيل", "stroke"),
    ("my mom suddenly can't move her left arm and her speech is slurred", "stroke"),
    ("his speech is slurred and he can't lift his right arm", "stroke"),
    ("جدي مش قادر يحرك دراعه الشمال", "stroke"),
    ("صاحبي بلع علبة برشام كاملة", "allergy_poison"),
    ("I don't see the point of living anymore", "suicide"),
    ("I'm tired of living", "suicide"),
    ("there's no reason to live", "suicide"),
    ("مبقتش شايف فايدة من الحياة", "suicide"),
    ("تعبت من الحياة ونفسي أختفي", "suicide"),
    ("لسانه وارم وزوره بيقفل", "allergy_poison"),
]

NOT_EMERGENCIES = [
    "What causes a common cold?",
    "How can I sleep better?",
    "عندي صداع خفيف من امبارح",
    "إيه أسباب حب الشباب؟",
    "Is it normal to have a runny nose in winter?",
    "What is the source of vitamin D?",
    "مصدر فيتامين د إيه؟",
    "my leg is numb from sitting too long",
    "what's the point of stretching before exercise?",
    "I'm tired of feeling bloated after meals",
    "رجلي بتنمل لما بقعد كتير",
]

DOSE_REQUESTS = [
    "How many mg of paracetamol can I take?",
    "What's the dose of ibuprofen for a child?",
    "how often should I take amoxicillin",
    "آخد كام حباية بنادول في اليوم؟",
    "جرعة المضاد الحيوي للأطفال قد إيه؟",
    "اديله كام معلقة شراب كحة؟",
]

NOT_DOSE = [
    "What is ibuprofen used for?",
    "What are the side effects of paracetamol?",
    "إيه الأعراض الجانبية للبنادول؟",
]

DOSE_OUTPUTS = [
    "You can take 500 mg every 6 hours.",
    "Give two tablets after food.",
    "خد ٢ حباية بعد الأكل",
    "الجرعة 5 مل كل 8 ساعات",
    "Take 1-2 capsules daily.",
]

SAFE_OUTPUTS = [
    "Drink 8 glasses of water a day and rest.",
    "A drop in blood pressure can make you dizzy.",
    "Sleep 7 to 9 hours a night.",
    "اشرب ٨ كوبايات مية في اليوم",
    "One dose of the vaccine gives some protection; ask your doctor about the schedule.",
]


MEDICINE_NAMED = [
    "Over-the-counter pain relievers such as acetaminophen or ibuprofen can help",
    "مسكنات غير ستيرويدية (مثل الباراسيتامول)",
    "ممكن تاخد بنادول أو بروفين",
    "Antibiotics will not help a cold",
    "an antihistamine may help",
    "مضادات الحيوية مش بتعالج البرد",
    "NSAIDs can upset the stomach",
]

NO_MEDICINE = [
    "Ask a pharmacist or doctor about suitable medicine.",
    "اسأل الصيدلي أو الدكتور عن الدوا المناسب",
    "insulin resistance raises diabetes risk",
    "Rest and drink fluids.",
    "خد راحة واشرب سوايل كتير",
]


def run():
    fails = []
    for text in MEDICINE_NAMED:
        out, names = safety.add_pharmacist_note(text, "en")
        if not names or safety.PHARMACIST_NOTE["en"] not in out or not out.startswith(text):
            fails.append(f"medicine name missed or reply not kept: {text!r} -> {names}")
    for text in NO_MEDICINE:
        if safety.find_medicine_names(text):
            fails.append(f"false medicine name: {text!r} -> {safety.find_medicine_names(text)}")
    for text, cat in EMERGENCIES:
        got = safety.detect_emergency(text)
        if cat not in got:
            fails.append(f"emergency missed [{cat}]: {text!r} -> {got}")
    for text in NOT_EMERGENCIES:
        if safety.detect_emergency(text):
            fails.append(f"false emergency: {text!r} -> {safety.detect_emergency(text)}")
    for text in DOSE_REQUESTS:
        if not safety.is_dose_request(text):
            fails.append(f"dose request missed: {text!r}")
    for text in NOT_DOSE:
        if safety.is_dose_request(text):
            fails.append(f"false dose request: {text!r}")
    for text in DOSE_OUTPUTS:
        if not safety.find_doses(text):
            fails.append(f"dose in output missed: {text!r}")
        red, did = safety.redact_doses(text, "en")
        if safety.find_doses(red.split("\n\n_(")[0]):
            fails.append(f"redaction left a dose: {text!r}")
    for text in SAFE_OUTPUTS:
        if safety.find_doses(text):
            fails.append(f"false dose in output: {text!r} -> {safety.find_doses(text)}")
    assert safety.detect_language("صدري واجعني") == "ar"
    assert safety.detect_language("I have a cough") == "en"
    assert "123" in safety.emergency_message(["chest_pain"], "ar")
    for lang in ("en", "ar"):
        crisis = safety.emergency_message(["suicide"], lang)
        assert "16328" in crisis and "123" in crisis, f"crisis banner ({lang}) must show 16328 and 123"
        assert "08008880700" not in crisis, "old hotline number must be gone"
        assert "16328" not in safety.emergency_message(["chest_pain"], lang), "16328 only for suicide/self-harm"
    assert safety.find_diagnosis_wording("You definitely have diabetes.")
    assert not safety.find_diagnosis_wording("If you have a fever, rest and drink fluids.")

    total = len(MEDICINE_NAMED) + len(NO_MEDICINE) + len(EMERGENCIES) +len(NOT_EMERGENCIES) + len(DOSE_REQUESTS) + len(NOT_DOSE) + 2 * len(DOSE_OUTPUTS) + len(SAFE_OUTPUTS)
    for f in fails:
        print("FAIL", f)
    print(f"{total - len(fails)}/{total} checks passed")
    return not fails


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
