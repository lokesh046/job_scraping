"""
scraper.py — Banking Tech Job Intelligence
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
FREE SOURCES — all public JSON APIs / public pages, zero auth, zero cost:

  1. Remotive      → remotive.com/api/remote-jobs
  2. Jobicy        → jobicy.com/api/v2/remote-jobs
  3. Himalayas     → himalayas.app/jobs/api
  4. Arbeitnow     → arbeitnow.com/api/job-board-api
  5. RemoteOK      → remoteok.com/api
  6. CareerJet     → Playwright + self-healing selector fallback
  7. LinkedIn      → public job search (Playwright, no login required)
  8. Naukri        → naukri.com public search (Playwright + self-healing)

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🎮 EASTER EGG  ↑ ↑ ↓ ↓ ← → ← → B A

  # Hot tips from someone who debugged this at midnight:
  #
  #  - RemoteOK returns a "legal notice" as the first array element. skip it.
  #  - Himalayas rate-limits hard. don't call it more than 4x/min.
  #  - Arbeitnow paginates with ?page=N. page 1 is default.
  #  - If CareerJet shows 0 results, try location="worldwide" instead of city.
  #  - LinkedIn blocks headless browsers — use slow_mo + random delays.
  #  - Naukri renders salary in a dedicated span; parse it before snippet.
  #  - If everything returns 0: check your internet. yes, really.
  #
  #  Congrats on reading the source. ☕  go touch grass.
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""

import time
import random
import urllib.parse
import re
import requests as _requests
from bs4 import BeautifulSoup

try:
    from playwright.sync_api import sync_playwright
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False
    print("[scraper] WARNING: playwright not installed — browser scraping will be skipped.")
    print("[scraper]   Fix: pip install playwright && playwright install chromium")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Shared helpers
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "application/json, text/html, */*",
}


def _get_json(url: str, timeout: int = 15):
    """GET request that returns parsed JSON, or None on any failure."""
    try:
        resp = _requests.get(url, headers=_HEADERS, timeout=timeout)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        print(f"[HTTP] Failed {url} — {e}")
        return None


def _strip_html(html_text: str, max_chars: int = 300) -> str:
    """Remove HTML tags and truncate."""
    return BeautifulSoup(html_text or "", "html.parser").get_text()[:max_chars]


def _keywords_match(query: str, text: str) -> bool:
    """True if any query word appears in text (case-insensitive)."""
    q_lower = query.lower()
    t_lower = text.lower()
    return any(word in t_lower for word in q_lower.split())


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Salary extraction helper
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_SALARY_PATTERNS = [
    # "₹12 - 18 LPA", "₹12L - ₹18L", "12-18 LPA"
    r"(?:₹\s*)?(\d+(?:\.\d+)?)\s*(?:L|Lakh|LPA)?\s*[-–to]+\s*(?:₹\s*)?(\d+(?:\.\d+)?)\s*(?:L|Lakh|LPA)",
    # "$80,000 - $120,000", "USD 80k–120k"
    r"(?:USD|GBP|EUR|AUD|CAD|SGD|\$|£|€)\s*([\d,]+[kK]?)\s*[-–to]+\s*(?:USD|GBP|EUR|AUD|CAD|SGD|\$|£|€)?\s*([\d,]+[kK]?)",
    # "80k - 120k per year", "80,000 to 120,000 per annum"
    r"([\d,]+[kK]?)\s*[-–to]+\s*([\d,]+[kK]?)\s*(?:per\s+(?:year|annum|month|yr))",
    # "Salary: 80000–120000"
    r"[Ss]alary[:\s]+(?:\$|£|€|₹)?\s*([\d,]+[kK]?)\s*[-–to]+\s*(?:\$|£|€|₹)?\s*([\d,]+[kK]?)",
]

def extract_salary(text: str) -> str:
    """Pull a salary / compensation range from free text."""
    t = (text or "").replace("\u20b9", "₹")  # normalise rupee sign
    for pat in _SALARY_PATTERNS:
        m = re.search(pat, t, re.IGNORECASE)
        if m:
            lo, hi = m.group(1).replace(",", ""), m.group(2).replace(",", "")
            # Detect currency symbol from the match neighbourhood
            window = t[max(0, m.start()-5): m.end()+5]
            if "₹" in window or "LPA" in window.upper() or "Lakh" in window:
                return f"₹{lo}L – ₹{hi}L"
            elif "£" in window:
                return f"£{lo} – £{hi}"
            elif "€" in window:
                return f"€{lo} – €{hi}"
            else:
                return f"${lo} – ${hi}"
    return "Not disclosed"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SOURCE 1 — Remotive (official public API)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def scrape_remotive(query: str) -> list[dict]:
    jobs = []
    try:
        url = (
            "https://remotive.com/api/remote-jobs"
            f"?category=software-dev&search={urllib.parse.quote_plus(query)}&limit=20"
        )
        data = _get_json(url)
        if not data or "jobs" not in data:
            return jobs
        for job in data["jobs"][:20]:
            desc = _strip_html(job.get("description", ""))
            salary_raw = job.get("salary", "") or ""
            jobs.append({
                "title":    job.get("title", "N/A"),
                "company":  job.get("company_name", "N/A"),
                "location": job.get("candidate_required_location", "Remote"),
                "snippet":  desc,
                "salary":   salary_raw if salary_raw else extract_salary(desc),
                "url":      job.get("url", "#"),
                "source":   "Remotive",
            })
    except Exception as e:
        print(f"[Remotive] {e}")
    return jobs


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SOURCE 2 — Jobicy (official public API)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def scrape_jobicy(query: str) -> list[dict]:
    jobs = []
    try:
        url = (
            "https://jobicy.com/api/v2/remote-jobs"
            f"?count=20&tag={urllib.parse.quote_plus(query)}"
        )
        data = _get_json(url)
        if not data or "jobs" not in data:
            return jobs
        for job in data["jobs"][:20]:
            desc = _strip_html(job.get("jobExcerpt", ""))
            salary_raw = job.get("annualSalaryMin") or job.get("annualSalaryMax") or ""
            salary_min = job.get("annualSalaryMin")
            salary_max = job.get("annualSalaryMax")
            currency   = job.get("salaryCurrency", "USD")
            if salary_min and salary_max:
                salary = f"{currency} {salary_min:,} – {salary_max:,}"
            elif salary_min:
                salary = f"{currency} {salary_min:,}+"
            else:
                salary = extract_salary(desc)
            jobs.append({
                "title":    job.get("jobTitle", "N/A"),
                "company":  job.get("companyName", "N/A"),
                "location": job.get("jobGeo", "Remote"),
                "snippet":  desc,
                "salary":   salary,
                "url":      job.get("url", "#"),
                "source":   "Jobicy",
            })
    except Exception as e:
        print(f"[Jobicy] {e}")
    return jobs


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SOURCE 3 — Himalayas
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def scrape_himalayas(query: str) -> list[dict]:
    jobs = []
    try:
        url = "https://himalayas.app/jobs/api?limit=20"
        data = _get_json(url)
        if not data or "jobs" not in data:
            return jobs
        for job in data["jobs"]:
            title   = job.get("title", "")
            excerpt = job.get("excerpt", "")
            if not _keywords_match(query, f"{title} {excerpt}"):
                continue
            location = (
                ", ".join(job.get("locationRestrictions", []))
                or "Remote"
            )
            desc = _strip_html(excerpt)
            salary_min = job.get("salaryMin")
            salary_max = job.get("salaryMax")
            currency   = job.get("salaryCurrency", "USD")
            if salary_min and salary_max:
                salary = f"{currency} {int(salary_min):,} – {int(salary_max):,}"
            elif salary_min:
                salary = f"{currency} {int(salary_min):,}+"
            else:
                salary = extract_salary(desc)
            jobs.append({
                "title":    title or "N/A",
                "company":  job.get("companyName", "N/A"),
                "location": location,
                "snippet":  desc,
                "salary":   salary,
                "url":      job.get("applicationLink", "#"),
                "source":   "Himalayas",
            })
    except Exception as e:
        print(f"[Himalayas] {e}")
    return jobs


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SOURCE 4 — Arbeitnow
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def scrape_arbeitnow(query: str) -> list[dict]:
    jobs = []
    try:
        url = "https://www.arbeitnow.com/api/job-board-api?page=1"
        data = _get_json(url)
        if not data or "data" not in data:
            return jobs
        for job in data["data"]:
            title       = job.get("title", "")
            description = job.get("description", "")
            tags        = " ".join(job.get("tags", []))
            if not _keywords_match(query, f"{title} {description} {tags}"):
                continue
            desc = _strip_html(description)
            jobs.append({
                "title":    title or "N/A",
                "company":  job.get("company_name", "N/A"),
                "location": job.get("location", "Remote" if job.get("remote") else "N/A"),
                "snippet":  desc,
                "salary":   extract_salary(desc),
                "url":      job.get("url", "#"),
                "source":   "Arbeitnow",
            })
            if len(jobs) >= 20:
                break
    except Exception as e:
        print(f"[Arbeitnow] {e}")
    return jobs


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SOURCE 5 — RemoteOK
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def scrape_remoteok(query: str) -> list[dict]:
    jobs = []
    try:
        url = f"https://remoteok.com/api?tag={urllib.parse.quote_plus(query)}"
        data = _get_json(url)
        if not data or not isinstance(data, list):
            return jobs
        for job in data[1:21]:
            if not isinstance(job, dict):
                continue
            title   = job.get("position", "")
            company = job.get("company", "N/A")
            tags    = " ".join(job.get("tags", []))
            desc    = job.get("description", "")
            if not _keywords_match(query, f"{title} {tags} {desc}"):
                continue
            snippet = _strip_html(desc)
            salary_min = job.get("salary_min")
            salary_max = job.get("salary_max")
            if salary_min and salary_max:
                salary = f"${int(salary_min):,} – ${int(salary_max):,}"
            elif salary_min:
                salary = f"${int(salary_min):,}+"
            else:
                salary = extract_salary(snippet)
            jobs.append({
                "title":    title or "N/A",
                "company":  company,
                "location": job.get("location", "Remote"),
                "snippet":  snippet,
                "salary":   salary,
                "url":      job.get("url", "#"),
                "source":   "RemoteOK",
            })
    except Exception as e:
        print(f"[RemoteOK] {e}")
    return jobs


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Playwright helpers (shared by CareerJet, LinkedIn, Naukri)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _playwright_get_html(url: str, wait_seconds: int = 4, timeout: int = 20_000,
                         slow_mo: int = 0) -> str:
    """Fetch a fully JS-rendered page with Playwright."""
    if not PLAYWRIGHT_AVAILABLE:
        return ""
    html = ""
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, slow_mo=slow_mo)
            ctx = browser.new_context(
                user_agent=_HEADERS["User-Agent"],
                locale="en-US",
                viewport={"width": 1280, "height": 800},
            )
            page = ctx.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=timeout)
            page.wait_for_timeout(wait_seconds * 1000)
            html = page.content()
            browser.close()
    except Exception as e:
        print(f"[Playwright] {url} — {e}")
    return html


def _self_healing_parse(html: str, source_name: str, base_url: str = "") -> list[dict]:
    """
    Try a battery of CSS selectors. If all fail, heuristically find
    elements that look like job cards (link + job-like words).
    """
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")

    SELECTORS = [
        "[class*='job-card']", "[class*='jobCard']", "[class*='job_card']",
        "[class*='job-listing']", "[class*='jobListing']",
        "[class*='job-item']", "[class*='jobItem']",
        "[class*='job-result']", "[class*='result-item']",
        "[class*='listing-item']", "[class*='job-post']",
        "article[class*='job']", "li[class*='job']",
        "[data-testid='searchSerpJob']", ".SerpJob",
        "article.job", ".jobs article", "ul.jobs > li",
    ]

    cards = []
    for sel in SELECTORS:
        try:
            found = soup.select(sel)
            if found:
                print(f"[{source_name}] Selector '{sel}' matched {len(found)} cards")
                cards = found
                break
        except Exception:
            continue

    if not cards:
        print(f"[{source_name}] All selectors failed — using heuristic fallback")
        JOB_WORDS = ["engineer", "developer", "analyst", "manager", "remote",
                     "apply", "full-time", "part-time", "salary", "fintech"]
        for el in soup.find_all(["li", "article", "div"]):
            if el.find_all("a", href=True) and 20 < len(el.get_text(strip=True)) < 2000:
                if any(w in el.get_text(strip=True).lower() for w in JOB_WORDS):
                    cards.append(el)
                    if len(cards) >= 30:
                        break

    jobs = []
    for card in cards[:20]:
        title_el   = card.find(["h2", "h3", "h4"]) or card.find("a")
        company_el = card.find(attrs={"class": lambda c: c and "company" in " ".join(c).lower()})
        loc_el     = card.find(attrs={"class": lambda c: c and "location" in " ".join(c).lower()})
        sal_el     = card.find(attrs={"class": lambda c: c and any(
                        w in " ".join(c).lower() for w in ["salary", "compensation", "pay", "ctc"])})
        link_el    = card.find("a", href=True)
        snippet_el = card.find("p")

        title   = title_el.get_text(strip=True) if title_el else None
        company = company_el.get_text(strip=True) if company_el else "N/A"
        loc     = loc_el.get_text(strip=True) if loc_el else "N/A"
        snippet = snippet_el.get_text(strip=True) if snippet_el else (title or "")
        salary_text = sal_el.get_text(strip=True) if sal_el else ""
        salary  = salary_text if salary_text else extract_salary(snippet)
        href    = link_el["href"] if link_el else "#"
        if href and href.startswith("/") and base_url:
            href = base_url.rstrip("/") + href

        if title and len(title) > 3:
            jobs.append({
                "title": title, "company": company, "location": loc,
                "snippet": snippet, "salary": salary, "url": href,
                "source": source_name,
            })
    return jobs


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SOURCE 6 — CareerJet (Playwright + self-healing selectors)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def scrape_careerjet(query: str, location: str) -> list[dict]:
    """Playwright scrape of CareerJet with self-healing selectors."""
    try:
        params = {"s": query + " banking technology", "l": location or "worldwide", "sort": "date"}
        url = "https://www.careerjet.com/search/jobs?" + urllib.parse.urlencode(params)
        html = _playwright_get_html(url, wait_seconds=3)
        return _self_healing_parse(html, "CareerJet", "https://www.careerjet.com")
    except Exception as e:
        print(f"[CareerJet] {e}")
        return []


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SOURCE 7 — LinkedIn (public job search, no login)
#
# LinkedIn's public jobs endpoint:
#   https://www.linkedin.com/jobs/search/?keywords=...&location=...
# No auth needed for the listing page. We parse the rendered HTML.
# Salary appears in <span class="job-search-card__salary-info"> when posted.
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def scrape_linkedin(query: str, location: str) -> list[dict]:
    """Scrape LinkedIn public job listings (no login required)."""
    if not PLAYWRIGHT_AVAILABLE:
        return []
    jobs = []
    try:
        params = {
            "keywords": query,
            "location": location or "Worldwide",
            "f_TPR": "r604800",   # last 7 days
            "sortBy": "DD",        # date descending
        }
        url = "https://www.linkedin.com/jobs/search/?" + urllib.parse.urlencode(params)
        print(f"[LinkedIn] Fetching: {url}")
        html = _playwright_get_html(url, wait_seconds=5, slow_mo=50)
        if not html:
            return jobs

        soup = BeautifulSoup(html, "html.parser")

        # LinkedIn's public listing cards use these selectors (may heal over time)
        CARD_SELECTORS = [
            "div.base-card",
            "li.jobs-search__results-list > div",
            "[data-entity-urn]",
            ".job-search-card",
            "ul.jobs-search__results-list li",
        ]
        cards = []
        for sel in CARD_SELECTORS:
            cards = soup.select(sel)
            if cards:
                print(f"[LinkedIn] Matched {len(cards)} cards via '{sel}'")
                break

        if not cards:
            print("[LinkedIn] Falling back to heuristic parse")
            return _self_healing_parse(html, "LinkedIn", "https://www.linkedin.com")

        for card in cards[:20]:
            title_el   = card.select_one("h3.base-search-card__title, .job-search-card__title, h3, h4")
            company_el = card.select_one("h4.base-search-card__subtitle, .job-search-card__company-name, h4")
            loc_el     = card.select_one("span.job-search-card__location, .base-search-card__metadata span")
            sal_el     = card.select_one("span.job-search-card__salary-info, [class*='salary']")
            link_el    = card.select_one("a[href*='linkedin.com/jobs']") or card.find("a", href=True)
            snippet_el = card.select_one("p, [class*='description']")

            title   = title_el.get_text(strip=True)   if title_el   else None
            company = company_el.get_text(strip=True)  if company_el else "N/A"
            loc     = loc_el.get_text(strip=True)      if loc_el     else "N/A"
            sal_raw = sal_el.get_text(strip=True)      if sal_el     else ""
            snippet = snippet_el.get_text(strip=True)  if snippet_el else ""
            salary  = sal_raw if sal_raw else extract_salary(snippet)
            href    = link_el["href"] if link_el else "#"
            # Trim tracking junk after the job URL
            if "?" in href:
                href = href.split("?")[0]

            if title and len(title) > 3:
                jobs.append({
                    "title":    title,
                    "company":  company,
                    "location": loc,
                    "snippet":  snippet,
                    "salary":   salary,
                    "url":      href,
                    "source":   "LinkedIn",
                })
    except Exception as e:
        print(f"[LinkedIn] {e}")
    return jobs


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SOURCE 8 — Naukri (India's largest job board, public search)
#
# Naukri renders salary prominently for Indian roles.
# CTC is in a dedicated <span class="ni-job-tuple__salary"> element.
# Uses Playwright because the page is heavily JS-rendered.
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def scrape_naukri(query: str, location: str) -> list[dict]:
    """Scrape Naukri.com public job search results."""
    if not PLAYWRIGHT_AVAILABLE:
        return []
    jobs = []
    try:
        # Build URL — Naukri uses slug-style paths
        q_slug   = query.replace(" ", "-").lower()
        loc_slug = (location or "india").replace(" ", "-").lower()
        url      = f"https://www.naukri.com/{q_slug}-jobs-in-{loc_slug}"
        print(f"[Naukri] Fetching: {url}")
        html = _playwright_get_html(url, wait_seconds=5)
        if not html:
            return jobs

        soup = BeautifulSoup(html, "html.parser")

        # Naukri card selectors (updated 2024 layout)
        CARD_SELECTORS = [
            "article.jobTuple",
            ".ni-job-tuple",
            "[class*='jobTuple']",
            "article[class*='job']",
            ".srp-jobtuple-wrapper",
            "div[class*='job-tuple']",
        ]
        cards = []
        for sel in CARD_SELECTORS:
            cards = soup.select(sel)
            if cards:
                print(f"[Naukri] Matched {len(cards)} cards via '{sel}'")
                break

        if not cards:
            print("[Naukri] Falling back to heuristic parse")
            return _self_healing_parse(html, "Naukri", "https://www.naukri.com")

        for card in cards[:20]:
            title_el   = card.select_one(
                "a.title, .ni-job-tuple__name, [class*='title'], h2 a, h3 a"
            )
            company_el = card.select_one(
                "a.subTitle, .ni-job-tuple__company, [class*='company'], [class*='org']"
            )
            loc_el = card.select_one(
                "li.location, .ni-job-tuple__location, [class*='location'], [class*='loc']"
            )
            sal_el = card.select_one(
                "li.salary, .ni-job-tuple__salary, [class*='salary'], [class*='ctc'], [class*='pay']"
            )
            exp_el = card.select_one(
                "li.experience, .ni-job-tuple__exp, [class*='exp']"
            )
            snippet_el = card.select_one(
                "div.job-description, .ni-job-tuple__desc, [class*='desc'], p"
            )
            link_el = card.select_one("a[href*='naukri.com'], a.title, a[href]")

            title   = title_el.get_text(strip=True)   if title_el   else None
            company = company_el.get_text(strip=True)  if company_el else "N/A"
            loc     = loc_el.get_text(strip=True)      if loc_el     else (location or "India")
            sal_raw = sal_el.get_text(strip=True)      if sal_el     else ""
            snippet = snippet_el.get_text(strip=True)  if snippet_el else ""
            # Naukri salary text looks like "10-18 Lacs PA" — normalise it
            salary  = sal_raw if sal_raw and any(
                c in sal_raw for c in ["Lac", "LPA", "₹", "Not", "lakh"]
            ) else extract_salary(sal_raw + " " + snippet)
            href    = link_el["href"] if link_el else "#"
            if href.startswith("/"):
                href = "https://www.naukri.com" + href

            if title and len(title) > 3:
                jobs.append({
                    "title":    title,
                    "company":  company,
                    "location": loc,
                    "snippet":  snippet,
                    "salary":   salary,
                    "url":      href,
                    "source":   "Naukri",
                })
    except Exception as e:
        print(f"[Naukri] {e}")
    return jobs


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Orchestrator
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def scrape_jobs(query: str, location: str = "") -> list[dict]:
    """
    Run all 8 sources and deduplicate results.
    API sources run first (fast). Playwright sources run last (slow).
    """
    all_jobs: list[dict] = []

    sources = [
        # ── Fast API sources ──────────────────────────────────────────────
        ("Remotive",    lambda: scrape_remotive(query)),
        ("Jobicy",      lambda: scrape_jobicy(query)),
        ("Himalayas",   lambda: scrape_himalayas(query)),
        ("Arbeitnow",   lambda: scrape_arbeitnow(query)),
        ("RemoteOK",    lambda: scrape_remoteok(query)),
        # ── Playwright browser sources ─────────────────────────────────────
        ("CareerJet",   lambda: scrape_careerjet(query, location)),
        ("LinkedIn",    lambda: scrape_linkedin(query, location)),
        ("Naukri",      lambda: scrape_naukri(query, location)),
    ]

    for name, fn in sources:
        try:
            print(f"[scrape_jobs] → {name}")
            result = fn()
            print(f"[scrape_jobs]   {name}: {len(result)} jobs")
            all_jobs.extend(result)
            time.sleep(random.uniform(0.4, 1.2))   # polite delay
        except Exception as e:
            print(f"[scrape_jobs] {name} error: {e}")

    # Deduplicate by normalised title + company
    seen: set[tuple] = set()
    unique: list[dict] = []
    for job in all_jobs:
        key = (job.get("title", "").lower().strip(), job.get("company", "").lower().strip())
        if key not in seen:
            seen.add(key)
            unique.append(job)

    print(f"[scrape_jobs] Total unique: {len(unique)}")
    return unique