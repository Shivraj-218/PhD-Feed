import datetime
import json
import re
import time
import xml.etree.ElementTree as ET
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; ShivrajPhDTrackerBot/2.0; +https://github.com/Shivraj-218/phd-feed)"
}
TODAY = datetime.date.today()

# =============================================================================
# 1. STRICT ROLE, RESEARCH & COUNTRY FILTERS
# =============================================================================

# Strict word boundaries: "doctoral" will NEVER match "postdoctoral"!
PHD_RE = re.compile(
    r"(?:\bph\.?\s?d\b\.?|\bdoctoral\b|\bdoctorate\b|\bpraedoc\b|\bpre-?doc(?:toral)?\b|"
    r"\bdoktorand(?:en|in)?\b|\bstudentship\b|\bd\.?\s?phil\b\.?|\baspirant\b|"
    r"\bfirst[- ]stage researcher\b|\br1\s+researcher\b)",
    re.I,
)
NON_PHD_RE = re.compile(
    r"\b(?:post-?doc(?:toral)?|pdra|research associate|research fellow|"
    r"senior researcher|staff scientist|assistant professor|associate professor|"
    r"full professor|tenure[- ]track|lecturer|faculty position|chair\s+in|"
    r"head of|group leader|director|sabbatical|visiting professor|"
    r"thesis prize|phd prize|best thesis|annual prize|summer school|winter school|"
    r"workshop|conference|symposium|colloquium|seminar|master'?s?\s+only|"
    r"bachelor|undergraduate internship)\b",
    re.I,
)
PRIZE_OR_EVENT_RE = re.compile(
    r"\b(?:thesis prize|best thesis|annual prize|summer school|winter school|"
    r"workshop|conference|symposium|award ceremony)\b",
    re.I,
)

# Weighted pure Quantum Gravity / hep-th keywords (fixed: no bare "3d"!)
POSITIVE_KW = {
    "chern-simons": 2.4, "chern simons": 2.4,
    "3d gravity": 2.4, "three-dimensional gravity": 2.4, "3-dimensional gravity": 2.4,
    "ads3": 2.2, "ads_3": 2.2, "cft2": 1.8, "mink3": 2.2, "bms": 2.2, "bms3": 2.4,
    "asymptotic symmetr": 2.4, "carroll": 2.2, "wilson line": 2.4, "ishibashi": 2.5,
    "edge mode": 2.2, "corner symmetr": 2.3, "corner charge": 2.3,
    "symmetry-resolved": 2.4, "symmetry defect": 2.2, "generalized symmetr": 2.0,
    "categorical symmetr": 2.0, "higher-form symmetr": 2.0, "entanglement": 1.8,
    "holograph": 1.8, "ads/cft": 1.8, "flat-space holograph": 2.3, "flat holograph": 2.3,
    "celestial": 1.8, "quantum gravity": 1.9, "jt gravity": 2.0, "virasoro": 2.0,
    "scattering amplitude": 1.8, "double copy": 1.8, "twistor": 1.6,
    "higher-spin": 1.8, "higher spin": 1.8, "black hole entropy": 1.9,
    "quantum black hole": 1.9, "asymptotic safety": 1.7, "group field theory": 1.7,
    "loop quantum gravity": 1.7, "spin foam": 1.8, "causal dynamical triangulation": 1.8,
    "non-perturbative gravity": 1.9, "covariant phase space": 2.0,
    "tqft": 1.8, "topological quantum field": 1.8, "conformal bootstrap": 1.7,
    "s-matrix bootstrap": 1.8, "conformal field": 1.4, "black hole": 1.1,
    "quantum field theory": 0.9, "theoretical physics": 0.5, "gravitational": 0.7,
    "quantum spacetime": 1.8, "quantum complexity": 1.7, "island": 1.2,
    "operator algebra": 1.6, "qnec": 2.0, "ttbar": 1.8, "causal set": 1.6,
}

# Hard title exclusions (GW, sensing, ML, experimental, swampland, non-physics)
EXCLUDE_TITLE_RE = re.compile(
    r"\b(?:experimental|atlas|cms|lhcb|alice|belle|dune|detector|accelerator|collider|"
    r"biophysics|medical physics|cardiac|atrial|sepsis|immunometabolism|battery|"
    r"electrodeposition|photonics|optics lab|soft matter|fluid dynamics|materials science|"
    r"exoplanet|solar physics|plasma|stellar|galaxy|condensed matter experiment|"
    r"swampland|calabi-yau|gravitational[- ]wave|ligo|virgo|kagra|lisa|"
    r"einstein telescope|pulsar timing|waveform|numerical relativity|compact binar|"
    r"ringdown|self-force|emri|binary inspiral|multi-messenger|astroparticle|"
    r"dark matter search|neutrino experiment|deep learning|machine learning|"
    r"quantum sensing|optical clock|interferometer|hadron|heavy[- ]ion|laser|"
    r"superconducting qubit|trapped ion|cold atom|ultracold|quantum computer)\b",
    re.I,
)

# Banned regions checked ONLY on institution + regions + title (NOT body collaboration lists!)
BANNED_LOC_RE = re.compile(
    r"\b(?:united states|u\.s\.a\.?|usa|princeton|stanford|harvard|caltech|syracuse|"
    r"mit\b|massachusetts|maryland|chicago|columbia univ|cornell|yale|penn state|"
    r"uc davis|ucsb|ucla|berkeley|stony brook|michigan|north carolina|chapel hill|"
    r"new york univ|nyu|rutgers|johns hopkins|arizona state|boston univ|boston college|"
    r"united kingdom|u\.k\.?|uk|england|scotland|wales|northern ireland|london|"
    r"cambridge|damtp|oxford|durham|southampton|imperial college|queen mary|qmul|"
    r"edinburgh|nottingham|birmingham|manchester|warwick|sussex|bristol|glasgow|"
    r"liverpool|ucl|king'?s college|iop,\s*london|stfc|"
    r"switzerland|swiss|zurich|zürich|geneva|genève|lausanne|epfl|eth\s*z|"
    r"ethz|bern|basel|cern|"
    r"austria|österreich|vienna|wien|graz|innsbruck|ista\s+austria|salzburg|linz|"
    r"italy|italia|trieste|sissa|ictp|bologna|rome|roma|milan|milano|padova|padua|"
    r"infn|naples|napoli|pisa|turin|torino|florence|firenze|genoa|trento|perugia|"
    r"portugal|lisbon|lisboa|porto|coimbra|técnico|tecnico\.ulisboa|centra|"
    r"ireland|dublin|trinity college dublin|tcd|dias|maynooth|galway|cork|ucd|"
    r"czechia|czech|prague|praha|brno|charles univ|fzu|matfyz|"
    r"norway|oslo|trondheim|bergen|stavanger|tromsø|ntnu|"
    r"india|iit\s|indian inst|iiser|tifr|icts|imsc|hri\b|iisc|mumbai|bombay|delhi|"
    r"bengaluru|bangalore|kolkata|chennai|madras|pune|hyderabad|kanpur|ahmedabad|"
    r"russia|russian|moscow|lomonosov|st\.?\s*petersburg|novosibirsk)\b",
    re.I,
)

# Allowed / preferred countries & side-income rules
COUNTRY_META = {
    "Netherlands": ("Batch 1", "Tier 1", "Green", "No", "Allowed (Full KVK self-employment on Directive 2016/801)", "38h/wk; free off-hours business"),
    "Denmark":     ("Batch 1", "Tier 1", "Green", "No", "Allowed (90 hrs/mo statutory permit + sideline)", "90h/mo in term; full-time summer"),
    "Sweden":      ("Batch 6", "Tier 1", "Green", "No", "Allowed (F-skatt sole trader legal on doctoral permit)", "Full-time PhD; free side business"),
    "Finland":     ("Batch 6", "Tier 1", "Green", "Yes (Central School)", "Allowed (Toiminimi business ID legal on Directive 2016/801)", "Full-time; side business legal"),
    "Poland":      ("Batch 6", "Tier 1", "Green", "No", "Allowed (Work permit waived; AIP/copyright invoicing)", "No hourly cap for doctoral school"),
    "Canada":      ("Batch 4", "Tier 1", "Green", "Verify (MOI / IELTS)", "Allowed (Up to 24 hrs/wk off-campus self-employment)", "24h/wk off-campus in term"),
    "Australia":   ("Batch 4", "Tier 1", "Green", "Yes (IELTS/TOEFL)", "100% Unrestricted (Zero hourly cap on Subclass 500 PhD)", "UNLIMITED work hours (Cond. 8105)"),
    "Germany":     ("Batch 3", "Tier 1", "Yellow", "No", "Allowed w/ Ausländerbehörde (§ 21 Abs. 6) & HR approval", "26–30h/wk contract; side approval"),
    "Belgium":     ("Batch 2", "Tier 2", "Yellow", "No", "Requires Regional Professional Card (Beroepskaart/Carte Pro)", "Full-time research"),
    "France":      ("Batch 5", "Tier 1", "Yellow", "No", "Requires University HR approval (Cumul d'activités)", "35h/wk public contract"),
    "Spain":       ("Batch 6", "Tier 2", "Yellow", "No (Direct FPI)", "Requires Spanish Law 53/1984 incompatibility clearance", "37.5h/wk contract"),
}

ALIASES = {
    "netherlands": "Netherlands", "amsterdam": "Netherlands", "uva": "Netherlands", "utrecht": "Netherlands",
    "nijmegen": "Netherlands", "radboud": "Netherlands", "groningen": "Netherlands", "leiden": "Netherlands",
    "delft": "Netherlands", "nikhef": "Netherlands",
    "denmark": "Denmark", "copenhagen": "Denmark", "ku.dk": "Denmark", "nbi": "Denmark",
    "odense": "Denmark", "sdu": "Denmark", "aarhus": "Denmark", "lyngby": "Denmark", "dtu": "Denmark",
    "sweden": "Sweden", "stockholm": "Sweden", "uppsala": "Sweden", "nordita": "Sweden",
    "chalmers": "Sweden", "gothenburg": "Sweden", "lund": "Sweden",
    "finland": "Finland", "helsinki": "Finland", "aalto": "Finland", "jyväskylä": "Finland",
    "poland": "Poland", "warsaw": "Poland", "warszawa": "Poland", "wroclaw": "Poland",
    "wrocław": "Poland", "krakow": "Poland", "kraków": "Poland", "jagiellonian": "Poland", "ncbj": "Poland",
    "canada": "Canada", "waterloo": "Canada", "perimeter": "Canada", "montreal": "Canada",
    "mcgill": "Canada", "vancouver": "Canada", "ubc": "Canada", "toronto": "Canada", "cita": "Canada",
    "australia": "Australia", "brisbane": "Australia", "queensland": "Australia",
    "canberra": "Australia", "anu": "Australia", "sydney": "Australia", "melbourne": "Australia",
    "germany": "Germany", "potsdam": "Germany", "aei": "Germany", "max planck": "Germany",
    "berlin": "Germany", "humboldt": "Germany", "munich": "Germany", "münchen": "Germany",
    "cologne": "Germany", "köln": "Germany", "erlangen": "Germany", "würzburg": "Germany",
    "wuerzburg": "Germany", "leipzig": "Germany", "jena": "Germany", "heidelberg": "Germany",
    "hamburg": "Germany", "bonn": "Germany", "hannover": "Germany", "göttingen": "Germany", "desy": "Germany",
    "belgium": "Belgium", "brussels": "Belgium", "bruxelles": "Belgium", "ulb": "Belgium",
    "vub": "Belgium", "leuven": "Belgium", "ghent": "Belgium", "ugent": "Belgium", "mons": "Belgium", "umons": "Belgium",
    "france": "France", "paris": "France", "lyon": "France", "ens-lyon": "France",
    "marseille": "France", "saclay": "France", "annecy": "France", "tours": "France", "cnrs": "France", "polytechnique": "France",
    "spain": "Spain", "barcelona": "Spain", "iccub": "Spain", "madrid": "Spain", "uam": "Spain",
    "ucm": "Spain", "csic": "Spain", "santiago": "Spain", "valencia": "Spain",
}

MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}

# =============================================================================
# 2. HELPERS
# =============================================================================

def safe_get(url, timeout=20, as_json=False):
    r = requests.get(url, headers=HEADERS, timeout=timeout)
    r.raise_for_status()
    return r.json() if as_json else r.text

def clean_html(text):
    return BeautifulSoup(text or "", "html.parser").get_text(" ", strip=True)

def detect_country(text):
    low = " " + (text or "").lower() + " "
    for k, v in ALIASES.items():
        if re.search(r"\b" + re.escape(k) + r"\b", low):
            return v
    return "Verify Country"

def parse_single_date(chunk):
    # YYYY-MM-DD or YYYY/MM/DD
    m = re.search(r"\b(202[6-8])[-/](0?[1-9]|1[0-2])[-/](0?[1-9]|[12]\d|3[01])\b", chunk)
    if m:
        try:
            return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()
        except ValueError:
            pass
    # DD.MM.YYYY
    m = re.search(r"\b(0?[1-9]|[12]\d|3[01])\.(0?[1-9]|1[0-2])\.(202[6-8])\b", chunk)
    if m:
        try:
            return datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1))).isoformat()
        except ValueError:
            pass
    # 15 Feb 2027
    m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?,?\s+(202[6-8])\b", chunk, re.I)
    if m:
        try:
            return datetime.date(int(m.group(3)), MONTHS[m.group(2)[:3].lower()], int(m.group(1))).isoformat()
        except ValueError:
            pass
    # Feb 15, 2027
    m = re.search(r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(202[6-8])\b", chunk, re.I)
    if m:
        try:
            return datetime.date(int(m.group(3)), MONTHS[m.group(1)[:3].lower()], int(m.group(2))).isoformat()
        except ValueError:
            pass
    return ""

def extract_deadline(text):
    if not text:
        return ""
    # Priority 1: Look right after explicit deadline keywords
    for m in re.finditer(r"(?:application\s+)?(?:deadline|closing\s+date|apply\s+by|due\s+date|applications?\s+close|open\s+until|valid\s+until|last\s+day\s+to\s+apply|review\s+begins)\b.{0,65}", text, re.I):
        d = parse_single_date(m.group(0))
        if d:
            return d
    # Priority 2: Any future date (avoids grabbing posting dates in the past)
    for m in re.finditer(r"\b(?:202[6-8][-/]\d{1,2}[-/]\d{1,2}|\d{1,2}\.\d{1,2}\.202[6-8]|\d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]{3,9}\.?,?\s+202[6-8]|[A-Za-z]{3,9}\.?\s+\d{1,2}(?:st|nd|rd|th)?,?\s+202[6-8])\b", text):
        d = parse_single_date(m.group(0))
        if d:
            try:
                if datetime.date.fromisoformat(d) >= TODAY:
                    return d
            except ValueError:
                pass
    return ""

def evaluate_job(title, desc, loc_header="", ranks=None, trusted_theory_source=False):
    t = (title or "").strip()
    d = (desc or "").strip()
    loc = (loc_header or "").strip()

    if len(t) < 6:
        return None

    # 1. Explicit INSPIRE ranks gate (most reliable filter!)
    if ranks:
        ranks_up = [str(x).upper() for x in ranks]
        if "PHD" not in ranks_up:
            return None

    # 2. Hard event/prize block
    if PRIZE_OR_EVENT_RE.search(t) and not re.search(r"\bph\.?\s?d\b.*\b(?:position|opening|fellowship|studentship)\b", t, re.I):
        return None

    # 3. Strict PhD-only role gate (NO postdoc substring leak!)
    title_has_phd = bool(PHD_RE.search(t))
    title_has_non_phd = bool(NON_PHD_RE.search(t))
    if title_has_non_phd and not title_has_phd:
        return None
    if not title_has_phd:
        # Allow body-level PhD match ONLY if title doesn't look senior/postdoc and body clearly calls for PhD candidate/position
        lead_has_phd = bool(re.search(r"\b(?:ph\.?\s?d\.?\s+(?:position|student|candidate|fellowship|opening|vacancy|project|studentship)|doctoral\s+(?:position|candidate|student|fellowship|researcher)|praedoc)\b", d[:700], re.I))
        if not lead_has_phd:
            return None

    # 4. Strict banned country/city filter (checks header/location/title ONLY — never collaboration text in body!)
    if BANNED_LOC_RE.search(f" {loc} | {t} "):
        return None

    # 5. Drop GW / sensing / ML / collider / swampland / experimental noise
    if EXCLUDE_TITLE_RE.search(t):
        return None

    # 6. Score pure quantum gravity / hep-th relevance
    full_low = f" {t} {d[:3500]} ".lower()
    score, hits = 0.0, []
    for kw, w in POSITIVE_KW.items():
        if kw in full_low:
            # Double-weight hits appearing in title
            score += w * (1.4 if kw in t.lower() else 1.0)
            hits.append(kw)

    min_score = 1.1 if trusted_theory_source else 1.6
    if score < min_score or not hits:
        return None

    # Reject if only generic "theoretical physics" matched with no real QG/hep-th term
    if hits == ["theoretical physics"]:
        return None

    fit = min(5.0, round(3.0 + min(2.0, (score - 1.5) * 0.42), 1))
    country = detect_country(f"{loc} {t}")
    if country == "Verify Country":
        country = detect_country(d[:500])
    return fit, hits[:6], country

def make_record(uid, src, title, inst, url, due, fit, hits, country, summary):
    meta = COUNTRY_META.get(country, ("Batch 1", "Tier 2", "Yellow", "Verify", "VERIFY — Check national permit rules", "Full-time PhD"))
    batch, tier, flag, exam, free, hrs = meta
    clean_sum = re.sub(r"\s+", " ", summary or "").strip()
    return {
        "id": uid,
        "source": src,
        "batch": batch,
        "tier": tier,
        "country": country,
        "city": "See Official Call",
        "institution": re.sub(r"\s+", " ", inst or "Research Institute").strip()[:120],
        "department": f"Discovered via {src}",
        "supervisors": "See Official Call",
        "piEmail": "",
        "profileUrl": url,
        "topics": "Matched: " + ", ".join(hits),
        "matchScore": fit,
        "recentPapers": clean_sum[:240] + ("..." if len(clean_sum) > 240 else ""),
        "vacancyTitle": re.sub(r"\s+", " ", title).strip()[:140],
        "appUrl": url,
        "deadlineDate": due,
        "deadlineText": f"Deadline: {due}" if due else "Open Call — Verify deadline in link",
        "startDate": "2027",
        "cycleStatus": "CURRENTLY OPEN",
        "positionType": "Funded PhD (Verify Contract)",
        "duration": "3–4 yrs",
        "salary": "Funded (See official listing)",
        "financialSummary": "Verify salary scale",
        "examRequired": exam,
        "examDetails": "Auto-tagged by country; verify in official call.",
        "incomeFlag": flag,
        "youtubeStatus": free,
        "bodybuildingStatus": free,
        "freelanceStatus": free,
        "workHourRule": hrs,
        "immigrationUrl": url,
        "immigrationEvidence": f"Auto-tagged for {country}. VERIFY exact offer & permit wording.",
        "myStatus": "Not Started",
        "myNotes": f"Auto-discovered by scraper v2 from {src} on {TODAY.isoformat()}.",
    }

# =============================================================================
# 3. MULTI-SITE SCRAPERS (7 SOURCES)
# =============================================================================

def scan_inspire():
    out = []
    seen = set()
    queries = [
        "https://inspirehep.net/api/jobs?q=ranks%3APHD%20and%20status%3Aopen&size=100&sort=mostrecent",
        "https://inspirehep.net/api/jobs?status=open&ranks=PHD&field_of_interest=hep-th&field_of_interest=gr-qc&size=80&sort=mostrecent",
    ]
    for q_url in queries:
        try:
            data = safe_get(q_url, as_json=True)
            for h in data.get("hits", {}).get("hits", []):
                hid = str(h.get("id"))
                if hid in seen:
                    continue
                seen.add(hid)
                m = h.get("metadata", {}) or {}
                ranks = m.get("ranks") or []
                title = m.get("position") or "PhD Position"
                inst = ", ".join(i.get("value", "") for i in (m.get("institutions") or [])) or "Research Institute"
                reg = ", ".join(m.get("regions") or [])
                fields = " ".join(m.get("arxiv_categories") or [])
                desc = clean_html(m.get("description") or "")
                due = (m.get("deadline_date") or "").strip()
                if not due:
                    due = extract_deadline(desc)
                # Explicit header-only location check avoids banning ads that mention Oxford/India in body!
                ev = evaluate_job(title, f"{fields} {desc}", loc_header=f"{inst} {reg}", ranks=ranks)
                if ev:
                    out.append(make_record(f"auto-inspire-{hid}", "INSPIRE-HEP", title, inst, f"https://inspirehep.net/jobs/{hid}", due, *ev, desc))
        except Exception as e:
            print(f"[INSPIRE error] {e}")
    return out

def scan_hyperspace():
    out = []
    try:
        posts = safe_get("https://hyperspace.uni-frankfurt.de/wp-json/wp/v2/posts?per_page=50&_fields=id,date,link,title,content", as_json=True)
        for p in posts:
            title = clean_html(p.get("title", {}).get("rendered", ""))
            desc = clean_html(p.get("content", {}).get("rendered", ""))
            # Pass title + first 180 chars of desc as header for country detection
            ev = evaluate_job(title, desc, loc_header=f"{title} {desc[:180]}")
            if ev:
                out.append(make_record(f"auto-hyper-{p['id']}", "Hyperspace-ISGRG", title, title, p["link"], extract_deadline(desc), *ev, desc))
    except Exception as e:
        print(f"[Hyperspace error] {e}")
    return out

def scan_ajo():
    out = []
    seen_ids = set()
    inner_fetches = 0
    MAX_INNER = 25

    for board, label in [
        ("https://academicjobsonline.org/ajo/Physics", "AJO-Physics"),
        ("https://academicjobsonline.org/ajo/Math", "AJO-Math"),
    ]:
        try:
            html = safe_get(board)
            soup = BeautifulSoup(html, "html.parser")
            for a in soup.find_all("a", href=re.compile(r"/ajo/jobs/(\d+)")):
                m_id = re.search(r"/ajo/jobs/(\d+)", a["href"])
                if not m_id:
                    continue
                jid = m_id.group(1)
                if jid in seen_ids:
                    continue
                seen_ids.add(jid)

                title = a.get_text(" ", strip=True)
                row_txt = a.parent.get_text(" ", strip=True) if a.parent else title
                # Grab nearest employer header above this link
                emp_tag = a.find_previous(["h3", "h4", "b"])
                emp = emp_tag.get_text(" ", strip=True) if emp_tag else ""
                if len(emp) > 110:
                    emp = emp[:110]

                # Quick pre-filter before hitting the inner ad page
                if NON_PHD_RE.search(title) and not PHD_RE.search(title):
                    continue
                if EXCLUDE_TITLE_RE.search(title):
                    continue
                if BANNED_LOC_RE.search(f" {emp} | {title} "):
                    continue
                if not (PHD_RE.search(title) or PHD_RE.search(row_txt) or re.search(r"\b(?:holograph|gravity|symmetr|entangle|chern|field theory|conformal|amplitude|theoretical)\b", f"{title} {emp}", re.I)):
                    continue

                full_url = f"https://academicjobsonline.org/ajo/jobs/{jid}"
                desc = row_txt
                loc_header = f"{emp} {row_txt}"
                due = extract_deadline(row_txt)

                # Fetch inner AJO job page for accurate PhD check, location, deadline & description
                if inner_fetches < MAX_INNER:
                    try:
                        time.sleep(0.35)
                        inner_html = safe_get(full_url, timeout=15)
                        inner_fetches += 1
                        isoup = BeautifulSoup(inner_html, "html.parser")
                        inner_txt = isoup.get_text(" ", strip=True)
                        # Extract AJO structured fields
                        m_loc = re.search(r"Position Location:\s*([^\n]{3,120}?)(?:Subject Area:|Appl Deadline:|Position Description:)", inner_txt)
                        m_type = re.search(r"Position Type:\s*([^\n]{3,60}?)(?:Position Location:|Subject Area:)", inner_txt)
                        m_dl = re.search(r"Appl Deadline:\s*([^\n]{4,60}?)(?:\(|Position Description:)", inner_txt)
                        m_desc = re.search(r"Position Description:\s*(.+)", inner_txt)
                        pos_type = m_type.group(1).strip() if m_type else ""
                        if pos_type and re.search(r"postdoc|faculty|tenure|professor|visitor", pos_type, re.I) and not PHD_RE.search(pos_type):
                            continue
                        if m_loc:
                            loc_header = f"{emp} {m_loc.group(1).strip()}"
                        if m_dl:
                            due = parse_single_date(m_dl.group(1)) or due
                        if m_desc:
                            desc = m_desc.group(1)[:3000]
                        else:
                            desc = inner_txt[:3000]
                    except Exception:
                        pass

                ev = evaluate_job(title, desc, loc_header=loc_header, trusted_theory_source=True)
                if ev:
                    out.append(make_record(f"auto-ajo-{jid}", label, title, emp or "See AJO Listing", full_url, due, *ev, desc))
        except Exception as e:
            print(f"[{label} error] {e}")
    return out

def scan_aei():
    out = []
    seen = set()
    fetches = 0
    for list_url in ["https://www.aei.mpg.de/open-positions", "https://jobs.aei.mpg.de/"]:
        try:
            html = safe_get(list_url)
            soup = BeautifulSoup(html, "html.parser")
            for a in soup.find_all("a", href=True):
                title = a.get_text(" ", strip=True)
                href = urljoin(list_url, a["href"])
                if len(title) < 12 or href in seen or ("aei.mpg.de" not in href):
                    continue
                if not PHD_RE.search(title):
                    continue
                if NON_PHD_RE.search(title) or EXCLUDE_TITLE_RE.search(title):
                    continue
                seen.add(href)
                desc, due = title, extract_deadline(title)
                if fetches < 10:
                    try:
                        time.sleep(0.35)
                        itxt = clean_html(safe_get(href, timeout=15))
                        fetches += 1
                        desc = itxt[:3000]
                        due = extract_deadline(itxt) or due
                    except Exception:
                        pass
                ev = evaluate_job(title, desc, loc_header="Max Planck AEI Potsdam Germany", trusted_theory_source=True)
                if ev:
                    uid = "auto-aei-" + re.sub(r"\W+", "", href)[-18:]
                    out.append(make_record(uid, "Max-Planck-AEI", title, "Max Planck Institute for Gravitational Physics (AEI)", href, due, *ev, desc))
        except Exception as e:
            print(f"[AEI error] {e}")
    return out

def scan_academictransfer_nl():
    out = []
    seen = set()
    fetches = 0
    urls = [
        "https://www.academictransfer.com/en/jobs/?q=theoretical+physics+phd",
        "https://www.academictransfer.com/en/jobs/?q=quantum+gravity+phd",
        "https://www.academictransfer.com/en/jobs/?q=holography+phd",
    ]
    for u in urls:
        try:
            soup = BeautifulSoup(safe_get(u), "html.parser")
            for a in soup.find_all("a", href=re.compile(r"/en/jobs/\d+")):
                m_id = re.search(r"/en/jobs/(\d+)", a["href"])
                if not m_id:
                    continue
                jid = m_id.group(1)
                if jid in seen:
                    continue
                title = a.get_text(" ", strip=True)
                if len(title) < 12 or not PHD_RE.search(title) or NON_PHD_RE.search(title) or EXCLUDE_TITLE_RE.search(title):
                    continue
                seen.add(jid)
                full_url = urljoin("https://www.academictransfer.com", a["href"])
                card = a.find_parent(["article", "li", "div"])
                desc = card.get_text(" ", strip=True) if card else title
                due = extract_deadline(desc)
                if fetches < 12:
                    try:
                        time.sleep(0.35)
                        itxt = clean_html(safe_get(full_url, timeout=15))
                        fetches += 1
                        desc = itxt[:3000]
                        due = extract_deadline(itxt) or due
                    except Exception:
                        pass
                ev = evaluate_job(title, desc, loc_header=f"Netherlands {desc[:250]}")
                if ev:
                    out.append(make_record(f"auto-nl-{jid}", "AcademicTransfer-NL", title, "Dutch University (Netherlands)", full_url, due, *ev, desc))
        except Exception as e:
            print(f"[AcademicTransfer error] {e}")
    return out

def scan_priority_univ_pages():
    out = []
    targets = [
        ("UvA-ITFA", "https://iop.uva.nl/research/itfa/open-positions/open-positions.html", "University of Amsterdam (ITFA), Netherlands", True),
        ("Uppsala", "https://www.uu.se/en/about-uu/join-us/jobs-and-vacancies", "Uppsala University, Sweden", False),
        ("Stockholm-U", "https://www.su.se/english/about-the-university/work-at-su/available-jobs", "Stockholm University, Sweden", False),
    ]
    seen = set()
    for src, page_url, loc, is_theory_only in targets:
        try:
            soup = BeautifulSoup(safe_get(page_url), "html.parser")
            for a in soup.find_all("a", href=True):
                title = a.get_text(" ", strip=True)
                href = urljoin(page_url, a["href"])
                if len(title) < 12 or href in seen:
                    continue
                if not PHD_RE.search(title) or NON_PHD_RE.search(title) or EXCLUDE_TITLE_RE.search(title):
                    continue
                if not is_theory_only and not re.search(r"physics|gravity|holograph|quantum field|amplitude|symmetr|black hole|string", title, re.I):
                    continue
                seen.add(href)
                ev = evaluate_job(title, title, loc_header=loc, trusted_theory_source=is_theory_only)
                if ev:
                    uid = f"auto-{src.lower()}-" + re.sub(r"\W+", "", href)[-16:]
                    out.append(make_record(uid, src, title, loc, href, extract_deadline(title), *ev, title))
        except Exception as e:
            print(f"[{src} error] {e}")
    return out

def scan_euraxess_rss():
    out = []
    try:
        xml_txt = safe_get("https://euraxess.ec.europa.eu/job-feed", timeout=25)
        root = ET.fromstring(xml_txt)
        for item in root.findall(".//item")[:200]:
            title = clean_html(item.findtext("title") or "")
            link = (item.findtext("link") or "").strip()
            desc = clean_html(item.findtext("description") or "")
            if not link or not title:
                continue
            ev = evaluate_job(title, desc, loc_header=f"{title} {desc[:250]}")
            if ev:
                uid = "auto-euraxess-" + re.sub(r"\W+", "", link)[-14:]
                out.append(make_record(uid, "EURAXESS-RSS", title, title, link, extract_deadline(desc), *ev, desc))
    except Exception as e:
        print(f"[EURAXESS RSS skipped] {e}")
    return out

# =============================================================================
# 4. MAIN PIPELINE & SMART DEDUPLICATION
# =============================================================================

if __name__ == "__main__":
    source_runners = [
        ("INSPIRE-HEP", scan_inspire),
        ("Hyperspace-ISGRG", scan_hyperspace),
        ("AcademicJobsOnline", scan_ajo),
        ("Max-Planck-AEI", scan_aei),
        ("AcademicTransfer-NL", scan_academictransfer_nl),
        ("Priority-Univ-Pages", scan_priority_univ_pages),
        ("EURAXESS-RSS", scan_euraxess_rss),
    ]

    raw_all, stats = [], {}
    for name, fn in source_runners:
        res = fn()
        stats[name] = len(res)
        print(f"[{name}] kept {len(res)} clean pure-QG PhD call(s)")
        raw_all.extend(res)

    # Deduplicate by URL and keep richest copy if same (inst, title) appears across 2 boards
    seen_urls, seen_keys, clean = set(), {}, []
    for it in raw_all:
        # Drop deadlines > 3 days in the past
        if it["deadlineDate"]:
            try:
                if (datetime.date.fromisoformat(it["deadlineDate"]) - TODAY).days < -3:
                    continue
            except ValueError:
                pass
        u = it["appUrl"].rstrip("/").lower()
        if u in seen_urls:
            continue
        norm_key = re.sub(r"\W+", "", it["vacancyTitle"].lower())[:40]
        if norm_key in seen_keys:
            # Prefer record that has a deadline & longer summary
            prev_idx = seen_keys[norm_key]
            prev = clean[prev_idx]
            if (it["deadlineDate"] and not prev["deadlineDate"]) or len(it["recentPapers"]) > len(prev["recentPapers"]) + 40:
                clean[prev_idx] = it
            continue
        seen_urls.add(u)
        seen_keys[norm_key] = len(clean)
        clean.append(it)

    # Sort: closest deadline first, then highest match score, then Green income first
    clean.sort(key=lambda x: (
        x["deadlineDate"] or "9999-99-99",
        -x["matchScore"],
        0 if x["incomeFlag"] == "Green" else 1,
    ))

    payload = {
        "updated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "scraper_version": "2.0",
        "count": len(clean),
        "sources_stats": stats,
        "items": clean,
    }
    with open("discovery_inbox.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    print(f"DONE: Saved {len(clean)} clean non-barred pure-QG PhD calls to discovery_inbox.json")
