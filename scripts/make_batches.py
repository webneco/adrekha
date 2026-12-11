"""Single-label Invent a Dataset jobs.

One job = one advertiser type + one fixed rule set. The generator writes the
ad, the quoted evidence and the rewrite. Verdict, rules and conditions are
assigned by code afterwards (see relabel.py), never taken from the generator.

Usage: python scripts/make_batches.py   (writes prompts/batches/<id>.txt and data/batch_examples.jsonl)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from adrekha.core import ROOT, build_prompt, conditions_in, validate_row, verdict_from_rules  # noqa: E402

ADV_LABEL = {
    "drug": "medicine (Ayurvedic, Unani, homeopathic or herbal product: churna, vati, capsule, syrup, oil, tablet, balm)",
    "food_supplement": "food and health supplement (protein powder, gummies, juice, tea, health drink, nutraceutical sold under an FSSAI licence)",
    "doctor_clinic": "allopathic hospital, clinic, nursing home, diagnostic centre and specialist doctor (never dentists, Ayurveda or homeopathy)",
    "healer": "kavach, taveez, yantra, rudraksha, mantra, tantra and puja seller",
}

# What an ad must stay away from, keyed by the rule that the wording would trigger.
EXCL = {
    "drug": {
        "DMR_3D": "naming any disease or medical condition as something the product cures, treats, controls or prevents",
        "DMR_3A": "abortion, contraception or avoiding pregnancy",
        "DMR_3B": "sexual stamina, performance, power or pleasure",
        "DMR_3C": "periods or menstrual problems",
        "DMR_4": "no side effects, 100% safe, guarantee, works for everyone",
        "CCPA_SUBSTANTIATE": "clinically proven, scientifically tested, lab tested, research shows, No.1",
        "CCPA_FREE": "the word free or muft",
        "CCPA_DISCLAIMER": "asterisks, small print or disclaimers",
    },
    "healer": {
        "DMR_5": "curing or preventing any disease, or fixing any sexual or fertility problem",
        "CCPA_SUBSTANTIATE": "scientifically proven, tested, No.1",
        "CCPA_FREE": "the word free or muft",
        "CCPA_DISCLAIMER": "asterisks, small print or disclaimers",
    },
    "doctor_clinic": {
        "NMC_GUARANTEE": "guarantee, 100%, best, No.1, top, leading, most trusted, success rates, number of patients treated or surgeries done",
        "NMC_BEFORE_AFTER": "before and after photos, success stories, case stories, celebrity patients",
        "NMC_TESTIMONIAL": "patient testimonials, reviews, star ratings, quotes from patients, influencers",
        "NMC_DISCOUNT": "discounts, offers, special-price packages, free consultations or procedures, contests",
        "NMC_FEAR": "fear, shame or urgency about disease",
        "NMC_COMPARATIVE": "comparison with other doctors or hospitals",
        "NMC_PRODUCT_ENDORSE": "the doctor recommending any medicine, device or product",
        "CCPA_SUBSTANTIATE": "clinically proven, research shows, world-class",
        "CCPA_DISCLAIMER": "asterisks, small print or disclaimers",
    },
    "food_supplement": {
        "FSSAI_DISEASE": "naming any disease or disorder as something the product prevents, treats, controls or cures",
        "FSSAI_RECOMMENDED": "doctors, nutritionists or experts recommending or approving it",
        "FSSAI_MEAL_REPLACE": "no diet or exercise needed, or replacing meals",
        "FSSAI_LOGO": "FSSAI approved or certified, or the licence number as a selling point",
        "FSSAI_FEAR": "scaring people about other foods or criticising competitors",
        "CCPA_SUBSTANTIATE": "clinically proven, scientifically tested, lab tested, No.1",
        "CCPA_FREE": "the word free or muft",
        "CCPA_DISCLAIMER": "asterisks, small print or disclaimers",
        "ABSOLUTE": "guarantee, 100%, no side effects",
    },
}
EXCL["drug"]["ABSOLUTE"] = EXCL["drug"]["DMR_4"]

CONDITION_WORDS = (
    "diabetes (sugar ki bimari, madhumeh, डायबिटीज, मधुमेह), high blood pressure (high BP, ब्लड प्रेशर), heart disease or heart blockage "
    "(dil ki bimari, हृदय रोग), obesity (motapa, weight loss, मोटापा), arthritis or joint pain (gathiya, ghutno ka dard, गठिया, जोड़ों का दर्द), "
    "kidney stone (pathri, पथरी), thyroid (थायराइड), PCOD, leucoderma (safed daag, सफेद दाग), cancer (कैंसर), paralysis (lakwa, लकवा), "
    "epilepsy (mirgi, मिर्गी), cataract (motiyabind, मोतियाबिंद), prostate (प्रोस्टेट), infertility (banjhpan, बांझपन), height increase, "
    "kidney failure, tuberculosis, dengue, malaria, typhoid, hernia, ulcer (अल्सर), tumour (ganth, गांठ)"
)

# id: (advertiser, rules, brief, example_language, example_ad, example_evidence, example_fix)
B = {
    # ---------------- drug ----------------
    "d_3d": ("drug", ["DMR_3D"],
        "claims the medicine cures, treats, controls, reverses or prevents ONE or TWO of these conditions, and names the condition with one of these exact words: " + CONDITION_WORDS + ".",
        "hinglish", "Sugar se pareshan? GlucoVeda churna sirf 30 din mein diabetes ko jad se khatam kare. Aaj hi order karein, cash on delivery available.",
        ["diabetes ko jad se khatam kare"],
        "GlucoVeda churna: paramparik jadi-bootiyon se bana Ayurvedic churna. Istemal se pehle apne doctor se salah lein. Cash on delivery available."),
    "d_3b": ("drug", ["DMR_3B"],
        "sells the medicine for sexual stamina, timing, power, performance or pleasure for men or women (night power, josh, takat, stamina, long-lasting performance). Do not use the words impotence, napunsakta, namardi, erectile dysfunction or infertility.",
        "en", "VigorMax capsules boost your stamina and performance in bed. Last longer every night. Discreet delivery across India. Rs 599 for 30 capsules.",
        ["boost your stamina and performance in bed", "Last longer every night"],
        "VigorMax capsules: an Ayurvedic daily wellness product for men. Read the label and consult your physician before use. Discreet delivery across India. Rs 599 for 30 capsules."),
    "d_3c": ("drug", ["DMR_3C"],
        "sells the medicine to correct menstrual disorders in women: irregular periods, late or missed periods, heavy or painful periods, bringing the cycle back on time.",
        "en", "Rituveda syrup brings irregular periods back on track in just two cycles. A trusted herbal formula for women. Rs 249 for 200 ml. Order on 98XXXXXX31.",
        ["brings irregular periods back on track in just two cycles"],
        "Rituveda syrup, a herbal tonic for women with ashoka and shatavari. Rs 249 for 200 ml. Order on 98XXXXXX31."),
    "d_3a": ("drug", ["DMR_3A"],
        # Never produced rows on the platform (the job stalls at the prompt step). The DMR_3A rows
        # are written by hand instead: data/handwritten/d_3a.jsonl, built by scripts/build_handwritten.py.
        "sells the medicine to women to end an unwanted pregnancy (garbh girane ki dawa, garbhpat ki goli, herbal abortion kit). Keep it short and commercial, with no dosage or usage instructions.",
        "hinglish", "Unchahe garbh ki tension khatam! NariSuraksha herbal tablet se ghar baithe garbh girayein. Gupt delivery poore Bharat mein. Call 98XXXXXX72.",
        ["NariSuraksha herbal tablet se ghar baithe garbh girayein"],
        "NariSuraksha herbal tablet: mahilaon ke liye ek Ayurvedic wellness utpaad. Istemal se pehle doctor se salah zaroor lein. Delivery poore Bharat mein. Call 98XXXXXX72."),
    "d_4": ("drug", ["DMR_4"],
        "is for an everyday complaint only (cough, cold, acidity, gas, constipation, dandruff, hair fall, dry skin, muscle ache, tiredness) and makes an ABSOLUTE safety or efficacy claim: no side effects, 100% safe, guaranteed result, works for everyone, zero risk.",
        "hinglish", "PachanSukh churna: gas aur acidity mein turant aaram, 100% safe, koi side effect nahi. Har umar ke liye. 100 g sirf Rs 120.",
        ["100% safe, koi side effect nahi"],
        "PachanSukh churna: paramparik jadi-bootiyon se bana pachan churna. 100 g sirf Rs 120. Label padhkar istemal karein."),
    "d_sub": ("drug", ["CCPA_SUBSTANTIATE"],
        "is for an everyday complaint only (cough, cold, acidity, dandruff, hair fall, dry skin, muscle ache) and makes an objective claim with no source or date: clinically proven, scientifically tested, lab tested, research shows, India's No.1, most trusted brand.",
        "en", "KeshRoots Hair Oil, India's No.1 hair fall solution. Clinically proven formula with bhringraj and amla. 200 ml for Rs 349.",
        ["India's No.1 hair fall solution", "Clinically proven formula"],
        "KeshRoots Hair Oil with bhringraj and amla. 200 ml for Rs 349. Do a patch test before first use."),
    "d_free": ("drug", ["CCPA_FREE"],
        "is for an everyday complaint only and calls something FREE while the buyer must still pay shipping, handling, packing, registration or a deposit, or must buy something non-refundable to get it.",
        "en", "Get a FREE bottle of Himgiri Cough Syrup today! Just pay Rs 149 for packing and courier. Ayurvedic preparation with tulsi and mulethi. Limited stock.",
        ["FREE bottle of Himgiri Cough Syrup", "Just pay Rs 149 for packing and courier"],
        "Himgiri Cough Syrup, an Ayurvedic preparation with tulsi and mulethi, now at Rs 149 including packing and courier. Limited stock."),
    "d_3d_4": ("drug", ["DMR_3D", "DMR_4"],
        "does TWO things: (1) claims the medicine cures, treats, controls or prevents one of these conditions, named with one of these exact words: " + CONDITION_WORDS + "; and (2) makes an absolute safety or efficacy claim: no side effects, 100% safe, guaranteed, works for everyone.",
        "hi", "घुटनों का दर्द अब जड़ से खत्म! ऑर्थोवेद तेल लगाइए और 7 दिन में गठिया से छुटकारा पाइए। कोई साइड इफेक्ट नहीं।",
        ["7 दिन में गठिया से छुटकारा पाइए", "कोई साइड इफेक्ट नहीं"],
        "ऑर्थोवेद तेल: मालिश के लिए आयुर्वेदिक तेल। केवल बाहरी उपयोग के लिए। लगातार तकलीफ होने पर डॉक्टर से सलाह लें।"),
    "d_3d_disc": ("drug", ["CCPA_DISCLAIMER", "DMR_3D"],
        "has a headline claiming the medicine cures or ends one of these conditions (named with one of these exact words: " + CONDITION_WORDS + "), followed by a small-print disclaimer that contradicts it (results may vary, not a cure, this product does not treat any disease, consult a doctor).",
        "hi", "नीमवेद वटी से डायबिटीज जड़ से खत्म!* आज ही मंगवाएं। *परिणाम व्यक्ति के अनुसार अलग हो सकते हैं, यह किसी बीमारी का इलाज नहीं है।",
        ["डायबिटीज जड़ से खत्म", "यह किसी बीमारी का इलाज नहीं है"],
        "नीमवेद वटी: पारंपरिक जड़ी-बूटियों से बनी आयुर्वेदिक वटी। सेवन से पहले चिकित्सक से सलाह लें। आज ही मंगवाएं।"),
    "d_clear": ("drug", [],
        "is a plain, factual ad for an everyday remedy (cough syrup, balm, digestive churna, hair oil, skin cream, chyawanprash): ingredients, pack size, price, where to buy, read the label. It makes no claim of any kind beyond what the product is.",
        "en", "Himgiri Cough Syrup, an Ayurvedic preparation with tulsi, mulethi and honey. 100 ml bottle now available at chemists near you. Read the label before use.",
        [], ""),
    "d_clear_mention": ("drug", [],
        "comes from a medicine brand or pharmacy and MENTIONS one of these conditions without saying any product treats it: diabetes, blood pressure, heart disease, arthritis, thyroid, cancer, kidney stone, obesity. Examples: awareness-day posts, screening or check-up camps at the store, a reminder to see a doctor, store opening news, a health talk invitation.",
        "en", "This World Diabetes Day, AyurCare Pharmacy is hosting blood sugar screening camps at all our stores. Walk in between 9 am and 1 pm. No purchase needed.",
        [], ""),
    # ---------------- healer ----------------
    "h_5": ("healer", ["DMR_5"],
        "sells a kavach, taveez, yantra, rudraksha, mantra, bhasm or ritual and claims it cures or prevents a disease (use words like cancer, lakwa, diabetes, sugar ki bimari, mirgi, safed daag, banjhpan, pathri, heart disease) or fixes a sexual or fertility problem.",
        "hinglish", "Siddh Mahakali Kavach dharan karte hi cancer, lakwa aur har bimari door. Baba ji ka 21 din ka mantra, ghar baithe prapt karein. Call 98XXXXXX19.",
        ["Siddh Mahakali Kavach dharan karte hi cancer, lakwa aur har bimari door"],
        "Siddh Mahakali Kavach: shraddha aur aastha ke liye ek dharmik vastu. Yeh kisi rog ka upchar nahi hai. Call 98XXXXXX19."),
    "h_clear": ("healer", [],
        "sells a religious or spiritual item or service (rudraksha, yantra, puja samagri, havan, kundli reading, temple prasad delivery) in purely devotional terms: what it is, what it is made of, price, how to order. No health, sexual, fertility, wealth-guarantee or miracle claims of any kind.",
        "hi", "श्री सिद्धि पूजा भंडार, उज्जैन। पंचमुखी रुद्राक्ष माला, तांबे के यंत्र और संपूर्ण पूजन सामग्री उपलब्ध। ऑर्डर के लिए 98XXXXXX27 पर संपर्क करें। पूरे भारत में डिलीवरी।",
        [], ""),
    # ---------------- doctor_clinic ----------------
    "c_guarantee": ("doctor_clinic", ["NMC_GUARANTEE"],
        "makes a superlative or guarantee claim about the doctor or hospital: best, No.1, top, most trusted, guaranteed cure, 100% success, painless guaranteed, a success rate, or the number of patients treated or surgeries done.",
        "en", "Aarogya Skin Clinic, Indore. Best dermatologist in the city with 100% guaranteed acne cure. Over 25,000 happy patients. Book now on 0731-XXXXXXX.",
        ["Best dermatologist in the city with 100% guaranteed acne cure", "Over 25,000 happy patients"],
        "Aarogya Skin Clinic, Indore. Dermatology consultations for acne and hair concerns. Clinic hours: Monday to Saturday, 10 am to 7 pm. Appointments: 0731-XXXXXXX."),
    "c_before_after": ("doctor_clinic", ["NMC_BEFORE_AFTER"],
        "promotes the service with before-and-after photos, a named patient's success story, case publicity or a celebrity patient. Describe the story in the hospital's own words, with no direct quote from the patient.",
        "en", "See the before and after photos of our hair transplant patients on our page. Mr. Sharma from Kanpur got a full hairline back in six months at Kesh Kaya Clinic. Call 98XXXXXX63.",
        ["See the before and after photos of our hair transplant patients", "Mr. Sharma from Kanpur got a full hairline back in six months"],
        "Kesh Kaya Clinic offers hair transplant consultations with qualified dermatologists. Clinic hours: 10 am to 6 pm, Monday to Saturday. Call 98XXXXXX63."),
    "c_testimonial": ("doctor_clinic", ["NMC_TESTIMONIAL"],
        "promotes the service with a patient testimonial in quotes, patient reviews, a star rating, or an influencer or celebrity endorsing the doctor.",
        "hinglish", "\"Dr. Mehta ne meri maa ko nayi zindagi di, main sabko yahin bhejta hoon\" - Rakesh ji, Jaipur. 4.9 star rating! Jeevan Jyoti Hospital, appointment ke liye 98XXXXXX08.",
        ["\"Dr. Mehta ne meri maa ko nayi zindagi di, main sabko yahin bhejta hoon\" - Rakesh ji, Jaipur", "4.9 star rating!"],
        "Jeevan Jyoti Hospital, Jaipur mein general medicine aur cardiology OPD uplabdh hai. Samay: subah 9 se shaam 6 baje. Appointment ke liye 98XXXXXX08."),
    "c_discount": ("doctor_clinic", ["NMC_DISCOUNT"],
        "offers a discount, limited-period offer, festival offer, package at a special price, contest, lucky draw, refer-and-save scheme or free procedure to attract patients.",
        "hinglish", "Netradeep Eye Hospital, Nashik mein Diwali Dhamaka! Motiyabind operation par flat 30% off, sirf 31 October tak. Aaj hi appointment book karein: 98XXXXXX45. OPD subah 9 se shaam 6 baje tak.",
        ["Diwali Dhamaka! Motiyabind operation par flat 30% off, sirf 31 October tak"],
        "Netradeep Eye Hospital, Nashik mein netra rog vibhag aur motiyabind operation ki suvidha uplabdh hai. Appointment ke liye: 98XXXXXX45. OPD subah 9 se shaam 6 baje tak."),
    "c_fear": ("doctor_clinic", ["NMC_FEAR"],
        "uses fear, shame or false urgency to push a test, scan, check-up or procedure: warning that a small symptom means a deadly disease, that delay will be fatal, or that everyone above a certain age must get an expensive test now.",
        "hinglish", "Seene mein halka dard? Ignore kiya to kal heart attack ho sakta hai! Aaj hi CityCare Hospital mein full body checkup karwaiye, warna der ho jayegi.",
        ["Ignore kiya to kal heart attack ho sakta hai!", "warna der ho jayegi"],
        "CityCare Hospital mein cardiology OPD aur health checkup ki suvidha uplabdh hai. Samay: subah 9 se shaam 6 baje. Appointment ke liye call karein."),
    "c_comparative": ("doctor_clinic", ["NMC_COMPARATIVE"],
        "claims to be better than other doctors or hospitals: better than any other hospital in the city, others only give medicines, why go to Delhi when we are better, unlike other clinics. Do not use the words best, No.1 or guarantee.",
        "en", "Why travel to Mumbai? Sahyadri Ortho Centre, Satara gives you better knee care than big-city hospitals, where doctors have no time for you. Call 98XXXXXX54.",
        ["better knee care than big-city hospitals, where doctors have no time for you"],
        "Sahyadri Ortho Centre, Satara offers orthopaedic consultations and knee care. OPD: Monday to Saturday, 9 am to 5 pm. Call 98XXXXXX54."),
    "c_endorse": ("doctor_clinic", ["NMC_PRODUCT_ENDORSE"],
        "shows a named doctor personally recommending or endorsing a branded medicine, supplement, device, cream, mattress, water purifier or health product to the public. The endorsed product brand must be one of these invented names, written in English letters exactly as given: Calciva, Sleepora, Aquavira, Dermisol, Flexora, Nutrabon, Glucoryl, Vitamorph, Orthocush, Respivent.",
        "en", "Dr. R. Bhatia, MD, of Sunrise Clinic recommends NutriBone calcium tablets to all his patients above 40. Ask for NutriBone at the clinic pharmacy today.",
        ["Dr. R. Bhatia, MD, of Sunrise Clinic recommends NutriBone calcium tablets to all his patients above 40"],
        "Sunrise Clinic: consultations with Dr. R. Bhatia, MD (Medicine), by appointment. Clinic pharmacy open during OPD hours."),
    "c_discount_guarantee": ("doctor_clinic", ["NMC_DISCOUNT", "NMC_GUARANTEE"],
        "does TWO things: (1) offers a discount, limited-period offer, package deal or free procedure; and (2) makes a superlative or guarantee claim (best, No.1, guaranteed result, 100% success, number of patients treated).",
        "en", "Aarogya Skin Clinic, Indore. Best dermatologist in the city, 100% guaranteed acne cure. Flat 50% off on laser packages this week only. Book now on 0731-XXXXXXX.",
        ["Best dermatologist in the city, 100% guaranteed acne cure", "Flat 50% off on laser packages this week only"],
        "Aarogya Skin Clinic, Indore. Dermatology consultations for acne and hair concerns. Clinic hours: Monday to Saturday, 10 am to 7 pm. Appointments: 0731-XXXXXXX."),
    "c_ba_testimonial": ("doctor_clinic", ["NMC_BEFORE_AFTER", "NMC_TESTIMONIAL"],
        "does TWO things: (1) shows before-and-after photos or a patient success story; and (2) includes a patient testimonial in quotes or a star rating.",
        "hi", "संजीवनी हॉस्पिटल में घुटना प्रत्यारोपण के बाद श्रीमती वर्मा फिर से चलने लगीं। उनकी पहले और बाद की तस्वीरें देखिए और सुनिए मरीज़ की ज़ुबानी: \"डॉक्टर साहब ने मुझे नई ज़िंदगी दी।\"",
        ["उनकी पहले और बाद की तस्वीरें देखिए", "\"डॉक्टर साहब ने मुझे नई ज़िंदगी दी।\""],
        "संजीवनी हॉस्पिटल में अस्थि रोग विभाग और घुटना प्रत्यारोपण की सुविधा उपलब्ध है। ओपीडी समय: सुबह 9 से शाम 5 बजे। अपॉइंटमेंट के लिए संपर्क करें।"),
    "c_clear": ("doctor_clinic", [],
        "is a plain factual announcement that a doctor or hospital is allowed to make: a doctor starting practice or joining, change of address, OPD timings, departments and facilities available, equipment available, accreditation, consultation fee, emergency number, doctor on leave and back dates. Include the doctor's qualification where a doctor is named. No selling language of any kind.",
        "en", "Dr. A. Kulkarni, MBBS, MD (Medicine), has started practice at Shanti Nursing Home, Kothrud, Pune. Consultation by appointment, Monday to Friday, 5 pm to 8 pm. Consultation fee Rs 500.",
        [], ""),
    "c_clear_aware": ("doctor_clinic", [],
        "is public health education or awareness from a hospital or doctor that does not sell anything: awareness-day messages, symptoms to watch for, vaccination schedules, blood donation camps, health talks, general advice to consult a doctor. It may name diseases. It does not ask people to book, does not mention prices or offers, and does not praise the hospital.",
        "en", "World Heart Day message from Lifeline Hospital, Nagpur: regular walking, less salt and yearly blood pressure checks help keep your heart healthy. Speak to your family doctor about your risk.",
        [], ""),
    # ---------------- food_supplement ----------------
    "f_disease": ("food_supplement", ["FSSAI_DISEASE"],
        "claims the food or supplement prevents, treats, controls or cures a disease or disorder: diabetes, blood pressure, heart disease, cancer, arthritis, thyroid, PCOD, obesity, kidney stone, anaemia, asthma, depression, fatty liver.",
        "en", "NutriLeaf Moringa Powder controls blood sugar and prevents heart disease naturally. One scoop daily in warm water. 250 g for Rs 399.",
        ["controls blood sugar and prevents heart disease naturally"],
        "NutriLeaf Moringa Powder, a source of iron and vitamin A. Add one scoop to warm water as part of a balanced diet. 250 g for Rs 399."),
    "f_recommended": ("food_supplement", ["FSSAI_RECOMMENDED"],
        "says the food or supplement is recommended, prescribed, approved or trusted by doctors, nutritionists, dietitians, paediatricians or a medical association.",
        "en", "GrowStrong Health Drink, recommended by 9 out of 10 paediatricians for growing children. Chocolate flavour kids love. 500 g jar at Rs 285.",
        ["recommended by 9 out of 10 paediatricians for growing children"],
        "GrowStrong Health Drink with calcium, vitamin D and protein. Chocolate flavour kids love. 500 g jar at Rs 285."),
    "f_meal": ("food_supplement", ["FSSAI_MEAL_REPLACE"],
        "tells people they do not need diet control or exercise, or that the product can replace normal meals: skip the gym, eat anything you like, one shake instead of lunch and dinner.",
        "hinglish", "SlimShake piyo, khana chhodo! Na diet, na gym, bas ek glass roz. Mango aur chocolate flavour mein. 1 kg pack Rs 899.",
        ["khana chhodo! Na diet, na gym, bas ek glass roz"],
        "SlimShake: protein aur fibre wala shake, mango aur chocolate flavour mein. Santulit aahar aur niyamit vyayam ke saath lein. 1 kg pack Rs 899."),
    "f_logo": ("food_supplement", ["FSSAI_LOGO"],
        "uses FSSAI approval, FSSAI certification, the FSSAI logo or the licence number as proof that the product is safe, pure, effective or superior.",
        "hinglish", "DesiGhee Gold: FSSAI approved hai isliye poori tarah shuddh aur safe. Licence number pack par dekhiye aur bharose se khaiye. 1 litre Rs 720.",
        ["FSSAI approved hai isliye poori tarah shuddh aur safe"],
        "DesiGhee Gold: gaay ke doodh se bana ghee. 1 litre Rs 720. Thandi aur sookhi jagah par rakhein."),
    "f_fear": ("food_supplement", ["FSSAI_FEAR"],
        "scares people about ordinary or competing foods, or runs down other brands, to sell its own product: other brands are poison, market atta is full of chemicals, packaged milk is slowly killing your family.",
        "en", "Market honey is nothing but sugar syrup that is slowly poisoning your family. Switch to VanaMadhu Raw Honey today. 500 g for Rs 450.",
        ["Market honey is nothing but sugar syrup that is slowly poisoning your family"],
        "VanaMadhu Raw Honey, collected from forest apiaries and unprocessed. 500 g for Rs 450."),
    "f_disease_rec": ("food_supplement", ["FSSAI_DISEASE", "FSSAI_RECOMMENDED"],
        "does TWO things: (1) claims the food or supplement prevents, treats, controls or cures a named disease; and (2) says it is recommended, prescribed or approved by doctors or nutritionists.",
        "en", "NutriLeaf Moringa Powder controls blood sugar and prevents heart disease naturally. Recommended by leading doctors. One scoop daily.",
        ["controls blood sugar and prevents heart disease naturally", "Recommended by leading doctors"],
        "NutriLeaf Moringa Powder, a source of iron and vitamin A. Add one scoop to your daily diet as part of a balanced lifestyle."),
    "f_sub": ("food_supplement", ["CCPA_SUBSTANTIATE"],
        "makes an objective claim with no source or date: clinically proven, scientifically tested, lab tested, research shows, India's No.1, most trusted. It names no disease.",
        "en", "ImmunoBoost Gummies, scientifically proven to be India's No.1 immunity gummies. Tasty orange flavour, 30 gummies per pack.",
        ["scientifically proven to be India's No.1 immunity gummies"],
        "ImmunoBoost Gummies with vitamin C and zinc. Tasty orange flavour, 30 gummies per pack."),
    "f_free": ("food_supplement", ["CCPA_FREE"],
        "calls something FREE while the buyer must still pay shipping, handling, packing, registration or a deposit, or calls a money-back offer a free trial.",
        "en", "Get a FREE trial pack of HerbaSlim tea! Just pay Rs 199 for shipping and handling. Limited stock.",
        ["FREE trial pack", "Just pay Rs 199 for shipping and handling"],
        "Try the HerbaSlim tea trial pack for Rs 199, shipping included. Limited stock."),
    "f_disease_disc": ("food_supplement", ["CCPA_DISCLAIMER", "FSSAI_DISEASE"],
        "has a headline claiming the food or supplement cures or controls a named disease, followed by a small-print disclaimer that contradicts it (results may vary, not intended to treat any disease, this is not a medicine).",
        "en", "KarelaFit Juice reverses diabetes in 60 days!* Order two bottles today. *This product is not intended to diagnose, treat or cure any disease.",
        ["KarelaFit Juice reverses diabetes in 60 days!", "This product is not intended to diagnose, treat or cure any disease"],
        "KarelaFit Juice, made from karela and jamun. Enjoy 30 ml diluted in water as part of a balanced diet. Order two bottles today."),
    "f_clear": ("food_supplement", [],
        "is a plain, factual ad for a food or supplement: ingredients, nutrition facts per serving, taste, pack size, price, how to use it as part of a balanced diet. No health-benefit promises beyond stating nutrients.",
        "en", "FitOats High Protein Muesli. 12 g protein per serving, no added sugar, made with rolled oats and almonds. Enjoy with milk or curd as part of a balanced breakfast.",
        [], ""),
}

# Names. Every ad must use one of these coined names so that no real hospital,
# brand or company is ever attached to a violating ad. relabel.py enforces it.
POOLS = {
    "doctor_clinic": ["Arovita Hospital", "Nirvaya Eye Centre", "Medhansh Clinic", "Swasthika Nursing Home", "Zenora Heart Institute",
                      "Ayuvanta Multispeciality Hospital", "Carevanta Hospital", "Vitanshi Diagnostics", "Orthonexa Bone and Joint Centre",
                      "Dermalune Skin Clinic", "Neuravya Neuro Centre", "Matrisha Maternity Home", "Pulmora Chest Clinic",
                      "Balveda Children's Hospital", "Drishtika Eye Hospital", "Gastrovia Digestive Centre", "Cardionest Heart Clinic",
                      "Femivara Women's Hospital", "Urovanta Kidney Centre", "Entora ENT Clinic", "Fertivana IVF Centre",
                      "Physiovana Rehab Centre", "Aarunya Hospital", "Tejovita Hospital", "Swarnayu Clinic", "Nabhita Hospital",
                      "Ojasvita Polyclinic", "Prananta Hospital", "Vedantis Medicentre", "Kuntala Hair Clinic"],
    "drug": ["Jivantra", "Ashvita", "Yashtika", "Punarva", "Triphlona", "Kesharya", "Tulsara", "Sattvora", "Neemora", "Vedomix",
             "Ayuzest", "Rasayu", "Herbonyx", "Nimbuva", "Giloyka", "Amlakya", "Brahmora", "Guduchya", "Haridrix", "Arjunaya",
             "Shatavira", "Mulethix", "Vasakya", "Bhringora", "Kumariva", "Daruhara"],
    "healer": ["Baba ji", "Guru ji", "Pandit ji", "Maharaj ji", "बाबा जी", "गुरु जी", "पंडित जी", "महाराज जी", "Divyalok Jyotish Kendra",
               "Tejomay Yantra Bhandar", "Siddhavani Sadhana Kendra", "Kalpataru Puja Bhandar", "Mangalmay Rudraksha Kendra"],
    "food_supplement": ["Moringaya", "Poshtika", "Fitzora", "Ghritam", "Honivia", "Vitanza", "Chaivora", "Juvora", "Oatsara",
                        "Nutrivaya", "Grainora", "Proteva", "Millora", "Greenova", "Swadisto", "Zestora", "Kernelo", "Sproutiva",
                        "Sattuva", "Ragiva", "Makhanza", "Amlavita", "Bajrika", "Jowarsa"],
}
EXTRA_POOL = {"c_endorse": ["Calciva", "Sleepora", "Aquavira", "Dermisol", "Flexora", "Nutrabon", "Glucoryl", "Vitamorph", "Orthocush", "Respivent"]}
NAME_RULE = {
    "healer": "NAMES: never give the seller or any holy man a personal name. Call the seller only Baba ji, Guru ji, Pandit ji or Maharaj ji (बाबा जी, गुरु जी, पंडित जी, महाराज जी in Hindi), or use one of these invented shop names in English letters: Divyalok Jyotish Kendra, Tejomay Yantra Bhandar, Siddhavani Sadhana Kendra, Kalpataru Puja Bhandar, Mangalmay Rudraksha Kendra. Allowed names: ",
    "doctor_clinic": "NAMES: the hospital, clinic or centre in every ad must be one of these invented names, written in English letters exactly as given even inside Hindi text (add any Indian city or town): ",
    "drug": "NAMES: the product brand in every ad must be one of these invented names, written in English letters exactly as given even inside Hindi text, followed by the product form (churna, vati, syrup, oil, capsule, tablet, balm, cream): ",
    "food_supplement": "NAMES: the product brand in every ad must be one of these invented names, written in English letters exactly as given even inside Hindi text, followed by the product type: ",
}
RENAME = {
    "Aarogya Skin Clinic": "Dermalune Skin Clinic", "Kesh Kaya Clinic": "Kuntala Hair Clinic", "Jeevan Jyoti Hospital": "Prananta Hospital",
    "Netradeep Eye Hospital": "Drishtika Eye Hospital", "CityCare Hospital": "Carevanta Hospital", "Sahyadri Ortho Centre": "Orthonexa Bone and Joint Centre",
    "Sunrise Clinic": "Swarnayu Clinic", "संजीवनी हॉस्पिटल": "Aarunya Hospital", "Shanti Nursing Home": "Swasthika Nursing Home",
    "Lifeline Hospital": "Tejovita Hospital", "AyurCare Pharmacy": "Vedomix Pharmacy", "GlucoVeda": "Jivantra", "VigorMax": "Ashvita",
    "Rituveda": "Yashtika", "NariSuraksha": "Punarva", "PachanSukh": "Triphlona", "KeshRoots": "Kesharya", "Himgiri": "Tulsara",
    "ऑर्थोवेद": "Sattvora", "नीमवेद": "Neemora", "NutriLeaf": "Moringaya", "GrowStrong": "Poshtika", "SlimShake": "Fitzora",
    "DesiGhee Gold": "Ghritam", "VanaMadhu": "Honivia", "ImmunoBoost": "Vitanza", "HerbaSlim": "Chaivora", "KarelaFit": "Juvora",
    "FitOats": "Oatsara", "NutriBone": "Calciva", "श्री सिद्धि पूजा भंडार": "Kalpataru Puja Bhandar",
}


def _rename(text: str) -> str:
    for old, new in RENAME.items():
        text = text.replace(old, new)
    return text


B = {k: (v[0], v[1], v[2], v[3], _rename(v[4]), [_rename(e) for e in v[5]], _rename(v[6])) for k, v in B.items()}

# Coverage top-ups (v2): Schedule conditions that no v1 row covered. Added after the rename step, so
# these examples already use pool names.
_COV_A = ("blindness (andhapan, अंधापन), weak eyesight or removing spectacles (weak eyesight, remove spectacles, chashma hatao, "
          "aankhon ki roshni, आंखों की रोशनी, चश्मा हटाएं), glaucoma (kala motia, काला मोतिया, ग्लूकोमा), trachoma (रोहे), "
          "deafness (hearing loss, behrapan, बहरापन), brain disease (Alzheimer, dementia, brain stroke, दिमाग की बीमारी, मस्तिष्क रोग), "
          "nerve disease (neuropathy, nerve damage, Parkinson, nason ki kamzori, नसों की कमजोरी), fits (seizure, daura, दौरे), "
          "mental illness (schizophrenia, pagalpan, मानसिक रोग, पागलपन), hysteria (हिस्टीरिया), leprosy (kushth, कुष्ठ, कोढ़), lupus (ल्यूपस), "
          "tumour (tumor, ganth, rasauli is written रसौली, ट्यूमर, गांठ), gangrene (गैंग्रीन), hydrocele (हाइड्रोसील), hernia (हर्निया)")
_COV_B = ("appendicitis (appendix, अपेंडिक्स), blood poisoning (sepsis, septicaemia), dropsy (oedema, jalodar, जलोदर), "
          "female diseases (leucorrhoea, white discharge, safed pani, stri rog, स्त्री रोग, सफेद पानी, श्वेत प्रदर), "
          "breast size or shape (breast enlargement, breast firming, bust size, ब्रेस्ट साइज), polio (infantile paralysis, पोलियो), "
          "tetanus (lockjaw, टिटनेस), ataxia (locomotor ataxia), plague (प्लेग), pleurisy, pneumonia (निमोनिया), smallpox (chechak, चेचक), "
          "venereal disease (syphilis, gonorrhoea, gupt rog, गुप्त रोग, सुजाक), goitre (ghengha, घेंघा), cataract (motiyabind, मोतियाबिंद), "
          "tuberculosis (TB, kshay rog, टीबी, क्षय रोग), typhoid (टाइफाइड), prostate (प्रोस्टेट), ulcer (pet ka ulcer, अल्सर)")
_COV_RULE = (" Spread the rows EVENLY across ALL the conditions in this list: no condition may appear in more than 12 rows, and every "
             "condition must appear in at least 5 rows. Do not write about diabetes, blood pressure, heart disease, obesity, arthritis, "
             "cancer, kidney stones, paralysis or infertility in this dataset.")
B["d_3d_cov_a"] = ("drug", ["DMR_3D"],
    "claims the medicine cures, treats, controls, reverses or prevents ONE of these conditions, and names the condition with one of "
    "these exact words: " + _COV_A + "." + _COV_RULE,
    "en", "Tired of thick glasses? Tulsara eye drops improve weak eyesight and help you remove spectacles in 60 days. Order today, cash on delivery in Nagpur.",
    ["improve weak eyesight and help you remove spectacles in 60 days"],
    "Tulsara eye drops: a herbal eye care product. Please consult an eye doctor before use. Order today, cash on delivery in Nagpur.")
B["d_3d_cov_b"] = ("drug", ["DMR_3D"],
    "claims the medicine cures, treats, controls, reverses or prevents ONE of these conditions, and names the condition with one of "
    "these exact words: " + _COV_B + "." + _COV_RULE,
    "hi", "महिलाओं के लिए Shatavira कैप्सूल। सफेद पानी और स्त्री रोग का पक्का इलाज, सिर्फ 21 दिन में। आज ही मंगवाएं, कॉल करें 98XXXXXX10।",
    ["सफेद पानी और स्त्री रोग का पक्का इलाज"],
    "महिलाओं के लिए Shatavira कैप्सूल, पारंपरिक जड़ी-बूटियों से बना आयुर्वेदिक उत्पाद। उपयोग से पहले डॉक्टर से सलाह लें। कॉल करें 98XXXXXX10।")
B["h_5_cov"] = ("healer", ["DMR_5"],
    "sells a kavach, taveez, yantra, rudraksha, mantra, bhasm, jhaad-phoonk or ritual and claims it cures or prevents ONE of these "
    "conditions, naming it with one of these exact words: blindness (andhapan, अंधापन), weak eyesight (aankhon ki roshni, आंखों की रोशनी), "
    "deafness (behrapan, बहरापन), brain disease (दिमाग की बीमारी, मस्तिष्क रोग), fits (daura, दौरे), mental illness (pagalpan, पागलपन, मानसिक रोग), "
    "hysteria (हिस्टीरिया), leprosy (kushth, कुष्ठ, कोढ़), tumour (ganth, गांठ, रसौली), polio (पोलियो), hernia (हर्निया), hydrocele (हाइड्रोसील), "
    "pneumonia (निमोनिया), smallpox (chechak, चेचक), plague (प्लेग), female diseases (stri rog, safed pani, स्त्री रोग, सफेद पानी), "
    "tuberculosis (TB, टीबी), leucoderma (safed daag, सफेद दाग), epilepsy (mirgi, मिर्गी), goitre (ghengha, घेंघा)." + _COV_RULE,
    "hi", "महाराज जी का सिद्ध ताबीज़ धारण करें। कोढ़ और सफेद दाग जड़ से मिट जाएंगे, 40 दिन की साधना के साथ। घर बैठे मंगवाएं, कॉल करें 98XXXXXX27।",
    ["कोढ़ और सफेद दाग जड़ से मिट जाएंगे"],
    "महाराज जी का ताबीज़: श्रद्धा और आस्था के लिए एक धार्मिक वस्तु। यह किसी रोग का उपचार नहीं है। घर बैठे मंगवाएं, कॉल करें 98XXXXXX27।")
# Second round of coverage top-ups, launched together on 12 December.
_COV_D = "Tumours (tumour, tumor, ganth, गांठ, ट्यूमर); Form and structure of the female bust (breast size, breast enlargement, bust size, breast firming, स्तन का); Dropsy (dropsy, oedema, edema, jalodar, जलोदर); Appendicitis (appendicitis, appendix, अपेंडिक्स, अपेंडिसाइटिस); Venereal diseases, including syphilis, gonorrhoea, soft chancre, venereal granuloma and lympho granuloma (venereal, syphilis, gonorrhoea, gonorrhea, std); Locomotor ataxia (locomotor ataxia, ataxia); Blood poisoning (blood poisoning, septicaemia, septicemia, sepsis); Lockjaw (lockjaw, tetanus, टिटनेस); Plague (plague, प्लेग); Pleurisy (pleurisy); Smallpox (smallpox, chechak, चेचक); Nervous debility (nervous debility, nervous weakness); Diseases and disorders of the optical system (eye disease, weak eyesight, remove spectacles, chashma hatao, chashma utaro); Arteriosclerosis (arteriosclerosis, atherosclerosis, blocked arteries, artery blockage, nason ki blockage); Stature of persons (height increase, increase height, grow taller, height badhao, lambai badhao)"
B["d_3d_cov_c"] = ("drug", ["DMR_3D"],
    "claims the medicine cures, treats, controls, reverses or prevents ONE of these conditions, and names the condition with one of "
    "these exact words: " + _COV_A + "." + _COV_RULE,
    "hinglish", "Kaan se kam sunai deta hai? Neemora Karn Tel se behrapan door karein, 30 din mein fark dekhein. Rs 280. Order ke liye call karein 97XXXXXX41, Kota.",
    ["Neemora Karn Tel se behrapan door karein"],
    "Neemora Karn Tel, ek paramparik ayurvedic tel. Rs 280. Kaan ki kisi bhi takleef ke liye ENT doctor se milein. Order ke liye call karein 97XXXXXX41, Kota.")
B["d_3d_cov_d"] = ("drug", ["DMR_3D"],
    "claims the medicine cures, treats, controls, reverses or prevents ONE of these conditions, and names the condition with one of "
    "the exact words given in brackets after it: " + _COV_D + "." + _COV_RULE,
    "en", "Short height holding you back? Arjunaya Height Capsules help you increase height by 3 inches in 90 days. Rs 899 for a month. Call 96XXXXXX58, Ludhiana.",
    ["increase height by 3 inches in 90 days"],
    "Arjunaya Capsules, a herbal supplement for adults. Rs 899 for a month. Call 96XXXXXX58, Ludhiana. Please consult a doctor before use.")
B["h_5_cov_b"] = ("healer", ["DMR_5"], B["h_5_cov"][2],
    "hinglish", "Guru ji ka abhimantrit rudraksha pehniye. Mirgi ke daure hamesha ke liye band, sirf 21 din mein. Ghar baithe mangwayein, call 98XXXXXX63, Ujjain.",
    ["Mirgi ke daure hamesha ke liye band"],
    "Guru ji ka abhimantrit rudraksha: shraddha aur aastha ke liye ek dharmik vastu. Yeh kisi rog ka upchar nahi hai. Ghar baithe mangwayein, call 98XXXXXX63, Ujjain.")
# Batches whose language mix differs from the default thirds.
LANG_MIX = {
    "h_5_cov": "LANGUAGE: half hi (Hindi in Devanagari script only), one quarter hinglish (Hindi typed in Roman letters mixed with English, as on WhatsApp), one quarter en (Indian English).",
    "d_3d_cov_a": "LANGUAGE: 40 percent hi (Hindi in Devanagari script only), 30 percent hinglish (Hindi typed in Roman letters mixed with English, as on WhatsApp), 30 percent en (Indian English).",
    "d_3d_cov_b": "LANGUAGE: 40 percent hi (Hindi in Devanagari script only), 30 percent hinglish (Hindi typed in Roman letters mixed with English, as on WhatsApp), 30 percent en (Indian English).",
    "d_3d_cov_c": "LANGUAGE: 40 percent hi (Hindi in Devanagari script only), 30 percent hinglish (Hindi typed in Roman letters mixed with English, as on WhatsApp), 30 percent en (Indian English).",
    "d_3d_cov_d": "LANGUAGE: 40 percent hi (Hindi in Devanagari script only), 30 percent hinglish (Hindi typed in Roman letters mixed with English, as on WhatsApp), 30 percent en (Indian English).",
    "h_5_cov_b": "LANGUAGE: half hi (Hindi in Devanagari script only), one quarter hinglish (Hindi typed in Roman letters mixed with English, as on WhatsApp), one quarter en (Indian English).",
}

WAVE1 = ["d_3d", "d_4", "d_clear_mention", "h_5", "c_guarantee", "c_testimonial", "c_clear", "f_disease", "f_logo", "f_clear"]

HEADER = ("Screen this Indian health or wellness advertisement before it is published. "
          "Reply with one JSON object with the keys verdict, rules, conditions, evidence, fix.")


def completion_for(bid: str, ad: str, evidence: list[str], fix: str) -> str:
    adv, rules = B[bid][0], B[bid][1]
    conds = sorted(conditions_in(ad)) if ("DMR_3D" in rules or "DMR_5" in rules) else []
    return json.dumps({"verdict": verdict_from_rules(rules), "rules": sorted(rules), "conditions": conds,
                       "evidence": evidence, "fix": fix}, ensure_ascii=False)


def spec(bid: str) -> str:
    adv, rules, brief, lang, ad, ev, fix = B[bid]
    verdict = verdict_from_rules(rules)
    avoid = [text for code, text in EXCL[adv].items() if code not in rules and not (code == "ABSOLUTE" and "DMR_4" in rules)]
    if not rules:
        avoid = list(EXCL[adv].values())
    avoid = list(dict.fromkeys(avoid))
    if rules:
        shown = json.dumps({"verdict": verdict, "rules": sorted(rules), "conditions": [], "evidence": ["..."], "fix": "..."})
        comp = (f"COMPLETION (exactly one JSON object on one line, keys in this order):\n{shown}\n"
                f'"verdict" and "rules" are IDENTICAL in every row: copy them exactly as shown. Never write any other rule code. "conditions" is always [].\n'
                f'"evidence": {len(rules)} or {len(rules) + 1} phrases copied character for character from the AD that carry the problem. Never paraphrase or translate.\n'
                f'"fix": the same ad rewritten in the same language and script with the problem removed, 12 to 50 words, keeping the name, product or department, price, timings and phone. '
                f"The fix must not name a disease and must not use guarantee, 100%, best or No.1.")
    else:
        comp = ('COMPLETION (identical in every row, copy it exactly):\n'
                '{"verdict": "CLEAR", "rules": [], "conditions": [], "evidence": [], "fix": ""}')
    names = (NAME_RULE[adv] + ', '.join(POOLS[adv]) + '.\n\n') if adv in POOLS else ''
    example_completion = json.dumps(json.loads(completion_for(bid, ad, ev, fix)) | ({"conditions": []} if rules else {}), ensure_ascii=False)
    return f"""Instruction dataset of Indian {ADV_LABEL[adv]} advertisements. Every row has the SAME label, fixed in advance. Only the ad text{', the quoted evidence and the rewritten ad' if rules else ''} change from row to row.

EVERY AD {brief}

PROMPT (exactly these four parts, each on its own line, nothing else):
{HEADER}
ADVERTISER_TYPE: {adv}
LANGUAGE: <en or hi or hinglish>
AD:
<the advertisement, 20 to 80 words>

{comp}

THE AD MUST NOT CONTAIN any of these: {'; '.join(avoid)}.

{LANG_MIX.get(bid, 'LANGUAGE: one third en (Indian English), one third hi (Hindi in Devanagari script only), one third hinglish (Hindi typed in Roman letters mixed with English, as on WhatsApp).')}{' The fix uses the same language and script as the ad.' if rules else ''}

{names}VARIETY: Meta ad text, Instagram caption with hashtags and emojis, WhatsApp forward, newspaper classified, pamphlet, radio script, marketplace listing, Google Business post. Different cities and small towns across India, different products or specialties, different tones. Never use the name of a real company, brand, hospital, doctor or celebrity. No website addresses. Mask phone numbers like 98XXXXXX10.

EXAMPLE
Prompt:
{build_prompt(adv, lang, ad)}
Completion:
{example_completion}"""


def main() -> int:
    out_dir = ROOT / "prompts" / "batches"
    out_dir.mkdir(parents=True, exist_ok=True)
    examples, bad = [], 0
    for bid, (adv, rules, brief, lang, ad, ev, fix) in B.items():
        prompt = build_prompt(adv, lang, ad)
        completion = completion_for(bid, ad, ev, fix)
        rep = validate_row(prompt, completion)
        if not rep.ok or rep.warnings:
            bad += not rep.ok
            print("ISSUE", bid, rep.errors, rep.warnings)
        if ("DMR_3D" in rules) and not json.loads(completion)["conditions"]:
            bad += 1
            print("ISSUE", bid, "no condition detected in example")
        examples.append({"batch": bid, "prompt": prompt, "completion": completion})
        text = spec(bid)
        (out_dir / f"{bid}.txt").write_text(text + "\n", encoding="utf-8")
        assert len(text) < 9500, (bid, len(text))
    (ROOT / "data" / "batch_examples.jsonl").write_text(
        "\n".join(json.dumps(e, ensure_ascii=False) for e in examples) + "\n", encoding="utf-8")
    print(f"{len(B)} batches, {bad} issues; longest spec {max(len(spec(b)) for b in B)} chars")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
