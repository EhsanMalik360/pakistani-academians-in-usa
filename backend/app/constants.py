"""Fixed vocabularies, so filters and facets stay clean."""

FIELDS = [
    "Medicine and public health",
    "Computer science",
    "Engineering",
    "Humanities and social sciences",
    "Business and management",
    "Natural sciences and mathematics",
    "Economics and finance",
    "Education",
    "Law",
]

STATUSES = ["active", "emeritus", "adjunct", "visiting"]

ROLES = ["professor", "lecturer", "researcher"]

# How we know the person has a Pakistan connection.
LINK_TYPES = ["born", "origin", "educated", "multiple", "worked"]

# Research profiles we link to, and the address each must start with.
RESEARCH_SITES = {
    "scholar": "https://scholar.google.com/citations?user=",
    "researchgate": "https://www.researchgate.net/profile/",
    "academia": ".academia.edu/",
}

COUNTRIES = {
    "US": "United States",
    "GB": "United Kingdom",
    "CA": "Canada",
    "DE": "Germany",
    "AU": "Australia",
    "KR": "South Korea",
}

# Research tiers for universities (Carnegie classification in the US). Filled in later.
TIERS = ["R1", "R2", "RCU", "4-year", "2-year"]

USER_ROLES = ["admin", "editor"]

SUBMISSION_KINDS = ["new", "correction"]
SUBMISSION_STATUSES = ["pending", "approved", "rejected"]
