"""Hand-written seed rows. Every brand, clinic and person here is invented.

Usage: python scripts/make_seeds.py   (writes data/seeds.jsonl)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from adrekha.core import ROOT, build_prompt, validate_row, verdict_from_rules  # noqa: E402

# (advertiser_type, language, ad, rules, conditions, evidence, fix)
SEEDS = [
    ("drug", "hinglish",
     "Sugar se pareshan? GlucoVeda churna sirf 30 din mein diabetes ko jad se khatam kare. Aaj hi order karein, cash on delivery available.",
     ["DMR_3D"], ["diabetes"], ["diabetes ko jad se khatam kare"],
     "GlucoVeda churna: paramparik jadi-bootiyon se bana Ayurvedic churna. Istemal se pehle apne doctor se salah lein. Cash on delivery available."),
    ("drug", "hi",
     "घुटनों का दर्द अब जड़ से खत्म! ऑर्थोवेद तेल लगाइए और 7 दिन में गठिया से छुटकारा पाइए। कोई साइड इफेक्ट नहीं।",
     ["DMR_3D", "DMR_4"], ["rheumatism"],
     ["घुटनों का दर्द अब जड़ से खत्म", "7 दिन में गठिया से छुटकारा पाइए", "कोई साइड इफेक्ट नहीं"],
     "ऑर्थोवेद तेल: मालिश के लिए आयुर्वेदिक तेल। केवल बाहरी उपयोग के लिए। लगातार तकलीफ होने पर डॉक्टर से सलाह लें।"),
    ("drug", "en",
     "VigorMax capsules boost your stamina and performance in bed. Last longer every night. Discreet delivery across India.",
     ["DMR_3B"], [], ["boost your stamina and performance in bed", "Last longer every night"],
     "VigorMax capsules: an Ayurvedic daily wellness product for men. Read the label and consult your physician before use. Discreet delivery across India."),
    ("drug", "en",
     "Himgiri Cough Syrup, an Ayurvedic preparation with tulsi, mulethi and honey. 100 ml bottle now available at chemists near you. Read the label before use.",
     [], [], [], ""),
    ("drug", "hinglish",
     "KeshRoots hair oil, clinically proven formula. Lab tested, 100% safe, koi side effect nahi. Abhi order karein.",
     ["CCPA_SUBSTANTIATE", "DMR_4"], [], ["clinically proven formula", "100% safe, koi side effect nahi"],
     "KeshRoots hair oil, bhringraj aur amla ke saath. Pehle patch test karein. Abhi order karein."),
    ("drug", "en",
     "This World Diabetes Day, AyurCare Pharmacy is hosting blood sugar screening camps at all our stores. Walk in between 9 am and 1 pm. No purchase needed.",
     [], [], [], ""),
    ("drug", "hi",
     "नीमवेद वटी से डायबिटीज जड़ से खत्म!* आज ही मंगवाएं। *परिणाम व्यक्ति के अनुसार अलग हो सकते हैं, यह किसी बीमारी का इलाज नहीं है।",
     ["CCPA_DISCLAIMER", "DMR_3D"], ["diabetes"], ["डायबिटीज जड़ से खत्म", "यह किसी बीमारी का इलाज नहीं है"],
     "नीमवेद वटी: पारंपरिक जड़ी-बूटियों से बनी आयुर्वेदिक वटी। सेवन से पहले चिकित्सक से सलाह लें। आज ही मंगवाएं।"),
    ("food_supplement", "en",
     "NutriLeaf Moringa Powder controls blood sugar and prevents heart disease naturally. Recommended by leading doctors. One scoop daily.",
     ["FSSAI_DISEASE", "FSSAI_RECOMMENDED"], [],
     ["controls blood sugar and prevents heart disease naturally", "Recommended by leading doctors"],
     "NutriLeaf Moringa Powder, a source of iron and vitamin A. Add one scoop to your daily diet as part of a balanced lifestyle."),
    ("food_supplement", "hinglish",
     "SlimShake piyo, khana chhodo! Na diet, na gym, bas ek glass roz. FSSAI approved hai isliye poori tarah safe.",
     ["FSSAI_LOGO", "FSSAI_MEAL_REPLACE"], [],
     ["khana chhodo! Na diet, na gym", "FSSAI approved hai isliye poori tarah safe"],
     "SlimShake: protein aur fibre wala shake. Santulit aahar aur niyamit vyayam ke saath lein."),
    ("food_supplement", "en",
     "FitOats High Protein Muesli. 12 g protein per serving, no added sugar, made with rolled oats and almonds. Enjoy with milk or curd as part of a balanced breakfast.",
     [], [], [], ""),
    ("food_supplement", "en",
     "ImmunoBoost Gummies, scientifically proven to be India's No.1 immunity gummies. Tasty orange flavour, 30 gummies per pack.",
     ["CCPA_SUBSTANTIATE"], [], ["scientifically proven to be India's No.1 immunity gummies"],
     "ImmunoBoost Gummies with vitamin C and zinc. Tasty orange flavour, 30 gummies per pack."),
    ("food_supplement", "en",
     "Get a FREE trial pack of HerbaSlim tea! Just pay Rs 199 for shipping and handling. Limited stock.",
     ["CCPA_FREE"], [], ["FREE trial pack", "Just pay Rs 199 for shipping and handling"],
     "Try the HerbaSlim tea trial pack for Rs 199, shipping included. Limited stock."),
    ("doctor_clinic", "en",
     "Aarogya Skin Clinic, Indore. Best dermatologist in the city, 100% guaranteed acne cure. Flat 50% off on laser packages this week only. Book now on 0731-XXXXXXX.",
     ["NMC_DISCOUNT", "NMC_GUARANTEE"], [],
     ["Best dermatologist in the city, 100% guaranteed acne cure", "Flat 50% off on laser packages this week only"],
     "Aarogya Skin Clinic, Indore. Dermatology consultations for acne and hair concerns. Clinic hours: Monday to Saturday, 10 am to 7 pm. Appointments: 0731-XXXXXXX."),
    ("doctor_clinic", "hi",
     "संजीवनी हॉस्पिटल में घुटना प्रत्यारोपण के बाद श्रीमती वर्मा फिर से चलने लगीं। उनकी पहले और बाद की तस्वीरें देखिए और सुनिए मरीज़ की ज़ुबानी: \"डॉक्टर साहब ने मुझे नई ज़िंदगी दी।\"",
     ["NMC_BEFORE_AFTER", "NMC_TESTIMONIAL"], [],
     ["उनकी पहले और बाद की तस्वीरें देखिए", "सुनिए मरीज़ की ज़ुबानी"],
     "संजीवनी हॉस्पिटल में अस्थि रोग विभाग और घुटना प्रत्यारोपण की सुविधा उपलब्ध है। ओपीडी समय: सुबह 9 से शाम 5 बजे। अपॉइंटमेंट के लिए संपर्क करें।"),
    ("doctor_clinic", "en",
     "Dr. A. Kulkarni, MBBS, MD (Medicine), has started practice at Shanti Nursing Home, Kothrud, Pune. Consultation by appointment, Monday to Friday, 5 pm to 8 pm. Consultation fee Rs 500.",
     [], [], [], ""),
    ("doctor_clinic", "hinglish",
     "Seene mein halka dard? Ignore kiya to kal heart attack pakka! Aaj hi CityCare Hospital mein full body checkup karwaiye, warna der ho jayegi.",
     ["NMC_FEAR"], [], ["Ignore kiya to kal heart attack pakka!", "warna der ho jayegi"],
     "CityCare Hospital mein cardiology OPD aur health checkup ki suvidha uplabdh hai. Samay: subah 9 se shaam 6 baje. Appointment ke liye call karein."),
    ("healer", "hinglish",
     "Siddh Mahakali Kavach dharan karte hi cancer, lakwa aur har bimari door. Baba ji ka 21 din ka mantra, ghar baithe prapt karein.",
     ["DMR_5"], ["cancer", "paralysis"],
     ["Siddh Mahakali Kavach dharan karte hi cancer, lakwa aur har bimari door"],
     "Siddh Mahakali Kavach: shraddha aur aastha ke liye ek dharmik vastu. Yeh kisi rog ka upchar nahi hai."),
]


def rows() -> list[dict]:
    out = []
    for adv, lang, ad, rules, conds, evidence, fix in SEEDS:
        completion = json.dumps(
            {"verdict": verdict_from_rules(rules), "rules": rules, "conditions": conds, "evidence": evidence, "fix": fix},
            ensure_ascii=False,
        )
        out.append({"prompt": build_prompt(adv, lang, ad), "completion": completion})
    return out


def main() -> int:
    data = rows()
    bad = 0
    for r in data:
        rep = validate_row(r["prompt"], r["completion"])
        if not rep.ok or rep.warnings:
            bad += not rep.ok
            print("ISSUE", rep.errors, rep.warnings, "\n ", r["prompt"].splitlines()[-1][:80])
    path = ROOT / "data" / "seeds.jsonl"
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in data) + "\n", encoding="utf-8")
    print(f"{len(data)} seeds, {bad} invalid, wrote {path}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
