import datetime
import json
import re
import requests
from bs4 import BeautifulSoup

HEADERS = {"User-Agent": "Shivraj-PhD-Tracker-Bot/2.0 (Personal Academic Search)"}

# --- STRICT RESEARCH & BAN FILTERS ---
POSITIVE_KW = {
    "chern-simons": 2.2, "3d gravity": 2.2, "three-dimensional gravity": 2.2,
    "asymptotic symmetr": 2.2, "bms": 2.0, "carroll": 2.0, "wilson line": 2.2,
    "entanglement": 1.8, "holograph": 1.6, "ads/cft": 1.6, "ads3": 1.9,
    "edge mode": 2.0, "corner symmetr": 2.0, "flat-space": 1.6, "celestial": 1.5,
    "quantum gravity": 1.5, "scattering amplitude": 1.5, "generalized symmetr": 1.7,
    "symmetry defect": 2.0, "virasoro": 1.8, "tqft": 1.6, "island": 1.2,
    "black hole": 1.1, "gravitational": 0.9, "conformal field": 1.2, "non-perturbative": 1.1
}

EXCLUDE_TITLE = [
    "experimental", "atlas", "cms", "lhcb", "alice", "detector hardware",
    "biophysics", "medical physics", "condensed matter experiment",
    "swampland", "calabi-yau", "exoplanet", "solar physics", "plasma", "materials science"
]

BANNED_US_UK = [
    # USA Banned
    "united states", ", usa", "(usa)", "u.s.a.", "princeton", "stanford", "harvard",
    "massachusetts institute", "caltech", "syracuse", "university of maryland",
    "university of chicago", "columbia university", "cornell", "yale", "uc davis",
    "uc santa barbara", "penn state", "california", "new york", "texas", "illinois",
    # United Kingdom Banned (Strict Student Visa Self-Employment Prohibition)
    "united kingdom", ", uk", "(uk)", "u.k.", "england", "scotland", "wales",
    "university of cambridge", "damtp", "university of oxford", "durham university",
    "university of southampton", "imperial college", "queen mary", "university of edinburgh",
    "university of nottingham", "university of birmingham", "king's college london",
    "university college london", "university of manchester", "university of warwick", "sussex"
]

PHD_OK = ["phd", "ph.d", "doctoral", "doctorate", "praedoc", "doktorand", "studentship"]
NON_PHD = ["postdoc", "post-doc", "postdoctoral", "assistant professor", "associate professor", "tenure-track", "tenure track", "lecturer", "faculty position"]

COUNTRY_META = {
    "Netherlands": ("Batch 1", "Tier 1", "Green", "No", "Allowed (Statutory KVK self-employment on Directive 2016/801)", "38h/wk; free off-hours business"),
    "Denmark":     ("Batch 1", "Tier 1", "Green", "No", "Allowed (90 hrs/mo statutory permit + sideline self-employment)", "90h/mo in term; full-time summer"),
    "Sweden":      ("Batch 6", "Tier 1", "Green", "No", "Allowed (F-skatt sole trader legal on doctoral permit)", "Full-time PhD; free side business"),
    "Finland":     ("Batch 6", "Tier 1", "Green", "Yes (Central School)", "Allowed (Toiminimi business ID legal on Directive 2016/801)", "Full-time; side business legal"),
    "Poland":      ("Batch 6", "Tier 1", "Green", "No", "Allowed (Work permit waived; invoice via AIP/copyright)", "No hourly cap for doctoral school"),
    "Australia":   ("Batch 4", "Tier 1", "Green", "Yes (IELTS/TOEFL)", "100% Unrestricted (Zero hourly cap on Subclass 500 PhD)", "UNLIMITED work hours (Cond. 8105)"),
    "Canada":      ("Batch 4", "Tier 1", "Green", "Verify (MOI / IELTS)", "Allowed (Up to 24 hrs/week off-campus self-employment)", "24h/wk off-campus in term"),
    "Germany":     ("Batch 3", "Tier 1", "Yellow", "No", "Allowed with Ausländerbehörde (§ 21 Abs. 6) & HR approval", "26–30h/wk contract; side approval"),
    "Belgium":     ("Batch 2", "Tier 2", "Yellow", "No", "Requires Regional Professional Card (Beroepskaart/Carte Pro)", "Full-time research"),
    "France":      ("Batch 5", "Tier 1", "Yellow", "No", "Requires University HR approval (Cumul d'activités)", "35h/wk public contract"),
    "Spain":       ("Batch 6", "Tier 2", "Yellow", "No (Direct)", "Requires Spanish Law 53/1984 incompatibility clearance", "37.5h/wk contract"),
    "Portugal":    ("Batch 6", "Tier 2", "Yellow", "No", "VERIFY — FCT grants enforce Exclusivity Dedication Regime", "Verify contract type"),
    "Austria":     ("Batch 2", "Tier 2", "Red", "No", "Prohibited on initial 2-yr Forscher permit; unlocks Year 3", "Unlocks Yr 3 via Rot-Weiß-Rot Plus"),
    "Switzerland": ("Batch 5", "Tier 2", "Red", "No", "Strictly Prohibited on non-EU Permit B (FNIA Art. 26)", "100% research; prize money OK"),
    "Italy":       ("Batch 6", "Tier 3", "Red", "No", "DM 226/2021 caps outside income at ~€16k/yr or revokes grant", "Strict income ceiling"),
    "Ireland":     ("Batch 2", "Tier 2", "Red", "No (Verify)", "Stamp 2 prohibits self-employment; verify Hosting Agreement", "20h/wk salaried; no self-employment")
}

ALIASES = {
    "netherlands":"Netherlands","amsterdam":"Netherlands","utrecht":"Netherlands","nijmegen":"Netherlands","groningen":"Netherlands","leiden":"Netherlands","delft":"Netherlands",
    "denmark":"Denmark","copenhagen":"Denmark","aarhus":"Denmark","lyngby":"Denmark","dtu":"Denmark",
    "germany":"Germany","potsdam":"Germany","berlin":"Germany","munich":"Germany","cologne":"Germany","erlangen":"Germany","leipzig":"Germany","jena":"Germany","heidelberg":"Germany","hamburg":"Germany","bonn":"Germany","hannover":"Germany","göttingen":"Germany","max planck":"Germany",
    "austria":"Austria","vienna":"Austria","wien":"Austria","graz":"Austria","innsbruck":"Austria",
    "belgium":"Belgium","brussels":"Belgium","leuven":"Belgium","ghent":"Belgium","mons":"Belgium","ulb":"Belgium","vub":"Belgium",
    "france":"France","paris":"France","lyon":"France","marseille":"France","saclay":"France","annecy":"France","cnrs":"France",
    "switzerland":"Switzerland","zurich":"Switzerland","zürich":"Switzerland","geneva":"Switzerland","lausanne":"Switzerland","epfl":"Switzerland","eth ":"Switzerland","bern":"Switzerland",
    "sweden":"Sweden","stockholm":"Sweden","uppsala":"Sweden","nordita":"Sweden","gothenburg":"Sweden",
    "finland":"Finland","helsinki":"Finland","aalto":"Finland",
    "poland":"Poland","warsaw":"Poland","wroclaw":"Poland","wrocław":"Poland","krakow":"Poland","ncbj":"Poland",
    "spain":"Spain","barcelona":"Spain","madrid":"Spain","valencia":"Spain","iccub":"Spain","ift ":"Spain",
    "portugal":"Portugal","lisbon":"Portugal","lisboa":"Portugal","ist ":"Portugal","centra":"Portugal",
    "italy":"Italy","trieste":"Italy","sissa":"Italy","bologna":"Italy","rome":"Italy","milan":"Italy","padova":"Italy","infn":"Italy",
    "ireland":"Ireland","dublin":"Ireland","trinity college dublin":"Ireland",
    "canada":"Canada","waterloo":"Canada","perimeter":"Canada","montreal":"Canada","mcgill":"Canada","vancouver":"Canada","ubc":"Canada","toronto":"Canada",
    "australia":"Australia","brisbane":"Australia","queensland":"Australia","canberra":"Australia","anu":"Australia","sydney":"Australia","melbourne":"Australia"
}

def detect_country(text):
    low = " " + text.lower() + " "
    for k, v in ALIASES.items():
        if k in low:
            return v
    return "Europe / Verify"

def extract_date(text):
    m = re.search(r'(202[6-8]-[01]\d-[0-3]\d)', text)
    if m:
        return m.group(1)
    for fmt in ("%d %B %Y", "%d %b %Y", "%B %d, %Y", "%b %d, %Y"):
        m2 = re.search(r'(\d{1,2}\s+[A-Za-z]{3,9}\s+202[6-8]|[A-Za-z]{3,9}\s+\d{1,2},?\s+202[6-8])', text)
        if m2:
            try:
                return datetime.datetime.strptime(m2.group(1).replace(",", ""), fmt.replace(",", "")).strftime("%Y-%m-%d")
            except Exception:
                pass
    return ""

def evaluate(title, desc, loc=""):
    t_low = title.lower()
    full_low = f" {title} {loc} {desc} ".lower()

    # 1. PhD Only
    has_phd = any(p in t_low for p in PHD_OK) or ("phd" in full_low and not any(n in t_low for n in NON_PHD))
    if not has_phd:
        return None
    if any(n in t_low for n in NON_PHD) and not any(p in t_low for p in PHD_OK):
        return None

    # 2. Strict USA & UK Ban
    if any(b in f" {title} {loc} {desc[:500]} ".lower() for b in BANNED_US_UK):
        return None

    # 3. Drop off-topic noise
    if any(ex in t_low for ex in EXCLUDE_TITLE):
        return None

    # 4. Score relevance
    score, hits = 0.0, []
    for kw, w in POSITIVE_KW.items():
        if kw in full_low:
            score += w
            hits.append(kw)
    if score < 2.2:
        return None

    fit = min(5.0, round(3.0 + min(2.0, (score - 2.0) * 0.45), 1))
    return fit, hits[:6], detect_country(f"{loc} {title} {desc[:400]}")

def make_item(uid, src, title, inst, url, due, fit, hits, country, summary):
    meta = COUNTRY_META.get(country, ("Batch 1", "Tier 2", "Yellow", "Verify", "VERIFY — Check national permit rules", "Full-time PhD"))
    batch, tier, flag, exam, free, hrs = meta
    return {
        "id": uid, "source": src, "batch": batch, "tier": tier, "country": country,
        "city": "See Official Call", "institution": inst[:120], "department": f"Discovered via {src}",
        "supervisors": "See Official Call", "piEmail": "", "profileUrl": url,
        "topics": "Matched: " + ", ".join(hits), "matchScore": fit,
        "recentPapers": summary[:230] + ("..." if len(summary) > 230 else ""),
        "vacancyTitle": title[:130], "appUrl": url, "deadlineDate": due,
        "deadlineText": f"Deadline: {due}" if due else "Open Call — Verify deadline in link",
        "startDate": "2027", "cycleStatus": "CURRENTLY OPEN", "positionType": "Funded PhD (Verify Contract)",
        "duration": "3–4 yrs", "salary": "Funded (See listing)", "financialSummary": "Verify salary scale",
        "examRequired": exam, "examDetails": "Auto-tagged by country; verify in portal.",
        "incomeFlag": flag, "youtubeStatus": free, "bodybuildingStatus": free, "freelanceStatus": free,
        "workHourRule": hrs, "immigrationUrl": url,
        "immigrationEvidence": f"Auto-tagged for {country}. VERIFY exact offer & permit.",
        "myStatus": "Not Started", "myNotes": f"Auto-discovered from {src} on {datetime.date.today().isoformat()}."
    }

def scan_inspire():
    out = []
    try:
        r = requests.get("https://inspirehep.net/api/jobs?status=open&ranks=PHD&field_of_interest=hep-th&field_of_interest=gr-qc&size=60&sort=mostrecent", headers=HEADERS, timeout=25)
        for h in r.json().get("hits", {}).get("hits", []):
            m = h.get("metadata", {})
            title = m.get("position", "PhD Position")
            inst = ", ".join(i.get("value", "") for i in m.get("institutions", [])) or "Research Institute"
            reg = ", ".join(m.get("regions", []))
            desc = BeautifulSoup(m.get("description", ""), "html.parser").get_text(" ", strip=True)
            ev = evaluate(title, desc, f"{inst} {reg}")
            if ev:
                out.append(make_item(f"auto-inspire-{h['id']}", "INSPIRE-HEP", title, inst, f"https://inspirehep.net/jobs/{h['id']}", m.get("deadline_date", ""), *ev, desc))
    except Exception as e:
        print("INSPIRE err:", e)
    return out

def scan_hyperspace():
    out = []
    try:
        r = requests.get("https://hyperspace.uni-frankfurt.de/wp-json/wp/v2/posts?per_page=40&_fields=id,link,title,content", headers=HEADERS, timeout=25)
        for p in r.json():
            title = BeautifulSoup(p["title"]["rendered"], "html.parser").get_text(" ", strip=True)
            desc = BeautifulSoup(p["content"]["rendered"], "html.parser").get_text(" ", strip=True)
            ev = evaluate(title, desc, title)
            if ev:
                out.append(make_item(f"auto-hyper-{p['id']}", "Hyperspace-ISGRG", title, title, p["link"], extract_date(desc), *ev, desc))
    except Exception as e:
        print("Hyperspace err:", e)
    return out

def scan_ajo():
    out = []
    try:
        r = requests.get("https://academicjobsonline.org/ajo/Physics", headers=HEADERS, timeout=25)
        soup = BeautifulSoup(r.text, "html.parser")
        for a in soup.find_all("a", href=re.compile(r"/ajo/jobs/\d+")):
            title = a.get_text(" ", strip=True)
            parent_txt = a.parent.get_text(" ", strip=True) if a.parent else title
            jid = re.search(r"/ajo/jobs/(\d+)", a["href"]).group(1)
            ev = evaluate(title, parent_txt, parent_txt)
            if ev:
                out.append(make_item(f"auto-ajo-{jid}", "AcademicJobsOnline", title, parent_txt[:90], f"https://academicjobsonline.org/ajo/jobs/{jid}", extract_date(parent_txt), *ev, parent_txt))
    except Exception as e:
        print("AJO err:", e)
    return out

def scan_aei():
    out = []
    try:
        r = requests.get("https://www.aei.mpg.de/open-positions", headers=HEADERS, timeout=25)
        soup = BeautifulSoup(r.text, "html.parser")
        for a in soup.find_all("a", href=True):
            title = a.get_text(" ", strip=True)
            if len(title) < 12:
                continue
            url = a["href"] if a["href"].startswith("http") else "https://www.aei.mpg.de" + a["href"]
            ev = evaluate(title, title, "Max Planck AEI Potsdam Germany")
            if ev:
                uid = "auto-aei-" + re.sub(r'\W+', '', url)[-16:]
                out.append(make_item(uid, "Max-Planck-AEI", title, "Max Planck Institute for Gravitational Physics (AEI)", url, extract_date(title), *ev, title))
    except Exception as e:
        print("AEI err:", e)
    return out

def scan_academictransfer_nl():
    out = []
    try:
        r = requests.get("https://www.academictransfer.com/en/jobs/?q=theoretical+physics+gravity+phd&vacancy_type=scientific", headers=HEADERS, timeout=25)
        soup = BeautifulSoup(r.text, "html.parser")
        for a in soup.find_all("a", href=re.compile(r"/en/jobs/\d+")):
            title = a.get_text(" ", strip=True)
            if len(title) < 12:
                continue
            jid = re.search(r"/en/jobs/(\d+)", a["href"]).group(1)
            url = "https://www.academictransfer.com" + a["href"]
            ev = evaluate(title, title, "Netherlands")
            if ev:
                out.append(make_item(f"auto-nl-{jid}", "AcademicTransfer-NL", title, "Dutch University (Netherlands)", url, extract_date(title), *ev, title))
    except Exception as e:
        print("AcademicTransfer err:", e)
    return out

if __name__ == "__main__":
    all_items = scan_inspire() + scan_hyperspace() + scan_ajo() + scan_aei() + scan_academictransfer_nl()
    # Deduplicate by URL and drop expired deadlines (> 3 days past)
    today = datetime.date.today()
    seen_urls, clean = set(), []
    for it in all_items:
        if it["appUrl"] in seen_urls:
            continue
        if it["deadlineDate"]:
            try:
                if (datetime.date.fromisoformat(it["deadlineDate"]) - today).days < -3:
                    continue
            except Exception:
                pass
        seen_urls.add(it["appUrl"])
        clean.append(it)

    clean.sort(key=lambda x: (x["deadlineDate"] or "9999-99-99", -x["matchScore"]))
    payload = {
        "updated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "count": len(clean),
        "items": clean
    }
    with open("discovery_inbox.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    print(f"Saved {len(clean)} filtered non-US/non-UK PhD calls to discovery_inbox.json")
