from collections import Counter


def compute_analytics(jobs: list[dict]) -> dict:
    """Generate market intelligence insights from the enriched job list."""

    if not jobs:
        return {
            "total_jobs": 0,
            "top_companies": [],
            "category_distribution": {},
            "location_distribution": {},
            "experience_distribution": {},
            "source_distribution": {},
        }

    companies = [j["company"] for j in jobs if j.get("company") and j["company"] != "N/A"]
    categories = [j["category"] for j in jobs if j.get("category")]
    locations = [j["location"] for j in jobs if j.get("location") and j["location"] != "N/A"]
    experiences = [j["experience"] for j in jobs if j.get("experience") and j["experience"] != "Not specified"]
    sources = [j["source"] for j in jobs if j.get("source")]

    top_companies = [
        {"company": name, "count": count}
        for name, count in Counter(companies).most_common(10)
    ]

    return {
        "total_jobs": len(jobs),
        "top_companies": top_companies,
        "category_distribution": dict(Counter(categories).most_common()),
        "location_distribution": dict(Counter(locations).most_common(8)),
        "experience_distribution": dict(Counter(experiences).most_common()),
        "source_distribution": dict(Counter(sources).most_common()),
    }
