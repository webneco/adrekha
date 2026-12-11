"""Keep real people out of the dataset.

The generator invents doctor and patient names, and now and then it writes a
name that belongs to a real, well-known person. Two measures, both
deterministic:

1. neutralise(text): a titled full name loses its given name, so
   "Dr. Anjali Mehta" becomes "Dr. Mehta" and "डॉ. अमित वर्मा" becomes
   "डॉ. वर्मा". A title with a bare surname does not identify anyone.
2. names_a_public_figure(ad): True when the ad names a celebrity or public
   figure (a known name, or a word such as actor or cricketer followed by a
   name). Such rows are dropped.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_batches import EXTRA_POOL, POOLS  # noqa: E402

TITLES = r"(?:Dr|Doctor|Prof|Vaidya|Hakim|Mr|Mrs|Ms|Shri|Smt)"
# Capitalised words that can follow a title but are not part of a person's name.
NOT_NAME = {w for names in list(POOLS.values()) + list(EXTRA_POOL.values()) for n in names for w in n.replace("'s", "").split()}
NOT_NAME |= set("""Hospital Hospitals Clinic Centre Center Institute Nursing Home Diagnostics Polyclinic Medicentre MD MBBS MS DM MCh DNB
Senior Consultant Chief Surgeon Orthopaedic Cardiologist Physician Specialist Director Head Department Team Staff The Our Your Call Visit Book
Contact Today Now Ayurveda Ayurvedic Kendra Bhandar Says Recommends Recommended Approved Trusted India Indian Mumbai Delhi Pune Jaipur Chennai
Kolkata Lucknow Bhopal Indore Nagpur Patna Kochi Hyderabad Bengaluru Bangalore Ahmedabad Surat Kanpur Agra Varanasi Chandigarh Guwahati
Ranchi Raipur Nashik Mysuru Dehradun Jodhpur Meerut Gorakhpur Bhubaneswar Coimbatore Thane Noida Gurugram Ludhiana Amritsar""".split())

LATIN = re.compile(rf"\b({TITLES})(\.?)\s+((?:[A-Z]\.\s*)*)((?:[A-Z][a-z]+)(?:\s+[A-Z][a-z]+){{1,2}})\b")

DEV_TITLES = r"(?:डॉक्टर|डॉ|डा|श्रीमती|श्री|सुश्री|वैद्य|हकीम)"
# Devanagari has no capital letters, so a given name is recognised from a list of names seen in the data.
DEV_GIVEN = set("""अमित अजय अंजलि अंजली अनिल अनीता अनिता अनुराग अरुण अरविंद अशोक आलोक आशा आशीष कविता किरण कृष्णा गीता गरिमा चेतन चिरंजीव दिव्या दीप्ति नीलम नीलेश फैजान बिप्लब मनन मीनू मीरा रंजन रमन लक्ष्मी विशाल संतोष ओमर दीपक नीता नेहा पूजा प्रिया प्रकाश
मनीष माया मीना मोहन रमेश रवि राकेश राजेश रीता रेखा रोहित विकास विजय विनोद विक्रम विवेक संजय संदीप सचिन समीर सरिता सीमा सुनीता
सुनील सुमन सुरेश सुषमा स्नेहा हरीश नीरज पंकज मुकेश महेश दिनेश राहुल रोहन सोनिया कविता ममता शालिनी श्वेता स्वाति निधि रश्मि ज्योति
अनन्या आरती वंदना मनोज नरेश नवीन सतीश सुधीर प्रदीप प्रवीण प्रमोद ललित योगेश उमेश गौरव सौरभ वरुण कुणाल करण अर्जुन आदित्य अभिषेक""".split())
DEV = re.compile(rf"({DEV_TITLES})(\.?)\s+([ऀ-ॣ॰-ॿ]+)\s+([ऀ-ॣ॰-ॿ]+)")


def _latin(m: re.Match) -> str:
    title, dot, initials, words = m.group(1), m.group(2), m.group(3), m.group(4).split()
    keep: list[str] = []
    for w in words:
        if w in NOT_NAME:
            break
        keep.append(w)
    rest = words[len(keep):]
    if len(keep) + (1 if initials.strip() else 0) < 2:
        return m.group(0)
    return " ".join([f"{title}{dot}", keep[-1]] + rest)


DEV_NOT_SURNAME = set("हॉस्पिटल अस्पताल क्लिनिक सेंटर केंद्र नर्सिंग मेडिकल ने से की के का को और या जी".split())


def _dev(m: re.Match) -> str:
    title, dot, first, second = m.groups()
    if first in DEV_GIVEN and second not in DEV_NOT_SURNAME:
        return f"{title}{dot} {second}"
    return m.group(0)


def neutralise(text: str) -> str:
    return DEV.sub(_dev, LATIN.sub(_latin, text))


FAMOUS = re.compile(
    r"shah ?rukh|salman khan|amitabh|bachchan|virat kohli|kohli|dhoni|tendulkar|akshay kumar|deepika padukone|alia bhatt|kareena|"
    r"priyanka chopra|ranveer singh|ranbir|hrithik|katrina|anushka sharma|sania mirza|narendra modi|\bmodi ji\b|kejriwal|rahul gandhi|"
    r"pooja hegde|amit shah|kapil dev|saina nehwal|p\.? ?v\.? sindhu|mary kom|neeraj chopra|rohit sharma|hardik pandya|ganguly|"
    r"rahul dravid|yuvraj singh|madhuri dixit|aishwarya rai|kajol|shilpa shetty|malaika|sonu sood|ajay devgn|aamir khan|saif ali|"
    r"kangana|vidya balan|rajinikanth|kamal haasan|mahesh babu|allu arjun|prabhas|ram charan|samantha ruth|rashmika|nayanthara|"
    r"manan vora|naresh trehan|devi shetty|"
    r"शाहरुख|सलमान खान|अमिताभ|विराट|धोनी|तेंदुलकर|अक्षय कुमार|दीपिका|आलिया|करीना|प्रियंका चोपड़ा|ऋतिक|कैटरीना|अनुष्का शर्मा|"
    r"नरेंद्र मोदी|माधुरी|ऐश्वर्या|कपिल देव|सानिया|सामंथा|रजनीकांत|अमित शाह|पूजा हेगड़े", re.I)
CELEB_LATIN = re.compile(
    r"\b(?:actor|actress|celebrity|bollywood|tollywood|cricketer|film ?star|superstar|influencer|singer|youtuber|anchor)\b"
    r"[^.!?]{0,40}?(?:\b(?:Mr|Ms|Mrs|Shri|Smt)\b\.?\s*[A-Z]|[A-Z][a-z]+\s+[A-Z][a-z]+)")
CELEB_DEV = re.compile(
    r"(?:अभिनेता|अभिनेत्री|सेलिब्रिटी|क्रिकेटर|फिल्म स्टार|सुपरस्टार|गायक|गायिका|इन्फ्लुएंसर)\s+"
    r"(?!ने\b|की\b|के\b|का\b|को\b|से\b|भी\b|और\b|या\b|हो\b|हैं\b|है\b|ने\s)[ऀ-ॿ]{2,}\s+[ऀ-ॿ]{2,}")
CELEB_DEV_STOP = {"ने", "की", "के", "का", "को", "से", "भी", "और", "या", "हो", "हैं", "है", "ने", "द्वारा", "यहां", "यहाँ", "हमारे", "इलाज"}


def names_a_public_figure(ad: str) -> bool:
    if FAMOUS.search(ad) or CELEB_LATIN.search(ad):
        return True
    for m in CELEB_DEV.finditer(ad):
        toks = m.group(0).split()
        if toks[1] not in CELEB_DEV_STOP:
            return True
    return False
