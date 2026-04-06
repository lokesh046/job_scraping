

# scraper.py
# py


# index.html
# html


# requirements.txt
# 6 lines

# txt


# main.py
# 53 lines

# py


# utils.py
# 98 lines

# py

# use this add like famous hiring website like linkedin or nakuri  and while i want the range of salary for the job  which company is hrining and opening

# 12:17 AM
# Let me read the uploaded files first to understand the full codebase.


# Viewed 2 files
# Viewed 2 files
# Now I have a full picture of the codebase. I'll make all the changes across all 5 files:

# scraper.py — Add LinkedIn Jobs (via public search URL scraping) and Naukri scrapers, and extract salary range
# utils.py — Add salary extraction helper
# main.py — Pass salary through to the enriched job output
# index.html — Display salary badge on job cards + new "Salary Range" analytics stat
# requirements.txt — No new deps needed (Playwright already there)

# Created 3 files
# Created 3 files
# Now the big update — index.html with LinkedIn/Naukri source badges, salary display on cards, salary analytics stat, and a "Companies Hiring" dedicated panel:


# Get the truncated middle of index.html
# Get the truncated middle of index.html
# Now I have everything. Let me create the fully updated index.html:


# Created 2 files, ran a command, read a file
# Created 2 files, ran a command, read a file
# Here's a full breakdown of everything that changed across all 5 files:

# scraper.py — 2 new sources + salary extraction
# LinkedIn (Source 7) — Uses Playwright to hit linkedin.com/jobs/search/ (no login needed). Tries multiple CSS selectors (div.base-card, .job-search-card__title, etc.) and falls back to _self_healing_parse if LinkedIn changes their markup. Extracts salary from the dedicated span.job-search-card__salary-info element when it's present.

# Naukri (Source 8) — Uses Playwright on naukri.com/{query}-jobs-in-{location}. Targets article.jobTuple / .ni-job-tuple cards and reads the dedicated salary span (li.salary, .ni-job-tuple__salary). Handles Naukri's Indian salary format like "10-18 Lacs PA".

# extract_salary() — New shared helper with regex patterns covering ₹ LPA, $ USD, £ GBP, € EUR, k shorthand, and "per annum/year" phrasing. All 8 scrapers call it as a fallback when no structured salary field is available.

# main.py
# Passes the salary field through the enriched output. Falls back to extract_salary(snippet) if the scraper didn't already find one.

# utils.py
# Re-exports extract_salary from scraper.py so imports stay clean.

# index.html
# Header — Shows all 8 source pills (LinkedIn in blue, Naukri in orange)
# Analytics strip — New Salary Range stat cell showing how many roles disclosed pay
# Job cards — Gold 💰 salary badge appears when salary is disclosed; coloured left-border per source
# Sidebar — New 💰 Salary Snapshot panel listing the top 6 jobs with disclosed pay; HIRING badge on companies with 2+ openings; coloured source dots everywhere
# Scraper
# PY 
# Main
# PY 
# Utils
# PY 
# Index
# Code · HTML 
# Requirements
# TXT 




# Claude is AI and can make mistakes. Please double-check responses.
# Main · PY
# Copy

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from scraper import scrape_jobs, extract_salary
from utils import filter_jobs, extract_experience, categorize_job
from analytics import compute_analytics
 
app = FastAPI(title="Banking Tech Job Intelligence API")
 
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
 
 
@app.get("/")
def root():
    return {"message": "Banking Tech Job Intelligence Scraper API is running."}
 
 
@app.get("/search")
def search_jobs(
    query: str = Query(default="banking technology", description="Skill or keyword"),
    location: str = Query(default="", description="Location (city or country)"),
):
    raw_jobs = scrape_jobs(query, location)
    filtered = filter_jobs(raw_jobs)
 
    enriched = []
    for job in filtered:
        snippet = job.get("snippet", "") or job.get("title", "")
 
        # Salary: prefer whatever the scraper already extracted, then fall back
        # to text mining the snippet, then mark as not disclosed.
        salary_raw = job.get("salary", "")
        if not salary_raw or salary_raw == "Not disclosed":
            salary_raw = extract_salary(snippet)
 
        enriched.append({
            "title":      job.get("title", "N/A"),
            "company":    job.get("company", "N/A"),
            "location":   job.get("location", "N/A"),
            "snippet":    snippet,
            "salary":     salary_raw,
            "experience": extract_experience(snippet),
            "category":   categorize_job(job.get("title", "") + " " + snippet),
            "url":        job.get("url", "#"),
            "source":     job.get("source", "Unknown"),
        })
 
    analytics = compute_analytics(enriched)
 
    return {
        "query":       query,
        "location":    location,
        "total_found": len(enriched),
        "jobs":        enriched,
        "analytics":   analytics,
    }
 
