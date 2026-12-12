import json
import threading

from app import db
from app.models import Submission

NEW_PERSON = {
    "name": "Ayesha Test Qureshi",
    "institution": "Example State University",
    "country": "US",
    "region": "TX",
    "title": "Assistant Professor",
    "field": "Computer science",
    "research": "Quantum xylophonology networks",
    "link_type": "educated",
    "connection": "Studied at LUMS",
    "studied_at": ["LUMS, Lahore"],
    "evidence_url": "https://example.org/bio",
}


# ---------- public reading ----------

def test_list_matches_import(client):
    r = client.get("/api/people", params={"per_page": 5})
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 2869 and len(body["items"]) == 5
    assert r.headers["cache-control"].startswith("public")


def test_search_and_filters(client):
    r = client.get("/api/people", params={"q": "atif mian"}).json()
    assert [p["name"] for p in r["items"]] == ["Atif Mian"]
    r = client.get("/api/people", params={"country": "GB", "field": "Engineering"}).json()
    assert r["total"] > 0 and all(p["institution"]["country"] == "GB" and p["field"] == "Engineering" for p in r["items"])
    assert client.get("/api/people", params={"q": "()\"*"}).json()["total"] == 0


def test_facets_ignore_their_own_filter(client):
    f = client.get("/api/people/facets", params={"country": "US"}).json()
    assert f["country"]["GB"] > 0          # other countries still counted
    assert f["total"] == f["country"]["US"]


def test_profile_alias_and_missing(client):
    r = client.get("/api/people/atif-mian-princeton-university")
    assert r.status_code == 200 and r.json()["institution"]["name"] == "Princeton University"
    r = client.get("/api/people/bilal-mansoor-texas-a-m-university", follow_redirects=False)
    assert r.status_code == 301 and r.headers["location"].endswith("/bilal-mansoor-texas-a-m-university-college-station")
    assert client.get("/api/people/no-such-person").status_code == 404


def test_widget_school(client):
    r = client.get("/api/pakistan-institutions/aga-khan-university").json()
    assert r["total"] == 255 and r["countries"]["US"] > 0


# ---------- sign-in ----------

def test_admin_needs_sign_in(client):
    assert client.get("/api/admin/submissions").status_code == 401
    assert client.get("/api/admin/submissions", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_wrong_password_then_lockout(client, editor):
    for _ in range(10):
        assert client.post("/api/auth/login", json={"email": "x@example.org", "password": "wrong"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "x@example.org", "password": "wrong"}).status_code == 429


def test_logout_ends_session(client, editor):
    assert client.get("/api/auth/me", headers=editor).status_code == 200
    assert client.post("/api/auth/logout", headers=editor).status_code == 204
    assert client.get("/api/auth/me", headers=editor).status_code == 401


def test_only_admins_manage_users(client, editor, admin):
    assert client.get("/api/admin/users", headers=editor).status_code == 403
    r = client.post("/api/admin/users", headers=admin,
                    json={"email": "New.Editor@example.org", "password": "a-long-enough-password"})
    assert r.status_code == 201 and r.json()["email"] == "new.editor@example.org"


# ---------- editing ----------

def test_create_edit_hide_delete(client, editor):
    bad = dict(NEW_PERSON, country=None)
    assert client.post("/api/admin/people", headers=editor, json=bad).status_code == 422  # new institution, no country
    assert client.post("/api/admin/people", headers=editor, json=dict(NEW_PERSON, field="Astrology")).status_code == 422

    r = client.post("/api/admin/people", headers=editor, json=NEW_PERSON)
    assert r.status_code == 201, r.text
    person = r.json()
    slug = person["slug"]
    assert slug == "ayesha-test-qureshi-example-state-university"
    assert person["studied_at"][0]["name"] == "LUMS, Lahore"
    assert client.get("/api/people", params={"q": "xylophonology"}).json()["total"] == 1

    r = client.patch(f"/api/admin/people/{slug}", headers=editor,
                     json={"research": "Coral reef robotics", "studied_at": ["LUMS, Lahore", "NUST"]})
    assert r.status_code == 200 and [s["name"] for s in r.json()["studied_at"]] == ["LUMS, Lahore", "NUST"]
    assert client.get("/api/people", params={"q": "xylophonology"}).json()["total"] == 0
    assert client.get("/api/people", params={"q": "coral reef"}).json()["total"] == 1
    assert client.patch(f"/api/admin/people/{slug}", headers=editor, json={"name": None}).status_code == 422

    client.patch(f"/api/admin/people/{slug}", headers=editor, json={"published": False})
    assert client.get(f"/api/people/{slug}").status_code == 404
    assert client.get(f"/api/admin/people/{slug}", headers=editor).status_code == 200
    hidden = client.get("/api/admin/people", headers=editor, params={"published": False}).json()
    assert [p["slug"] for p in hidden["items"]] == [slug]

    assert client.delete(f"/api/admin/people/{slug}", headers=editor).status_code == 204
    assert client.get(f"/api/admin/people/{slug}", headers=editor).status_code == 404
    log = client.get("/api/admin/changes", headers=editor, params={"person": slug}).json()
    assert [c["action"] for c in log["items"]] == ["delete", "update", "update", "create"]


def test_rename_institution_and_set_tier(client, editor):
    r = client.patch("/api/admin/institutions/princeton-university", headers=editor, json={"tier": "R1"})
    assert r.status_code == 200 and r.json()["tier"] == "R1"
    assert client.get("/api/people", params={"tier": "R1"}).json()["total"] == r.json()["people"]
    r = client.patch("/api/admin/institutions/princeton-university", headers=editor,
                     json={"name": "Harvard University"})
    assert r.status_code == 409


# ---------- suggestions ----------

def test_suggest_new_person_and_approve(client, editor):
    r = client.post("/api/submissions", json={"kind": "new", "changes": NEW_PERSON, "contact_email": "Me@Example.org"})
    assert r.status_code == 201
    sid = r.json()["id"]
    assert client.get("/api/people", params={"q": "xylophonology"}).json()["total"] == 0  # nothing public yet

    queue = client.get("/api/admin/submissions", headers=editor).json()
    assert queue["items"][0]["id"] == sid and queue["items"][0]["contact_email"] == "me@example.org"

    r = client.post(f"/api/admin/submissions/{sid}/approve", headers=editor, json={"note": "checked"})
    assert r.status_code == 200 and r.json()["name"] == NEW_PERSON["name"]
    assert client.get("/api/people", params={"q": "xylophonology"}).json()["total"] == 1
    assert client.post(f"/api/admin/submissions/{sid}/approve", headers=editor, json={}).status_code == 409


def test_suggest_correction_edit_then_approve(client, editor):
    r = client.post("/api/submissions", json={"kind": "correction", "person": "atif-mian-princeton-university",
                                              "changes": {"title": "Professor of Everything"}})
    sid = r.json()["id"]
    r = client.post(f"/api/admin/submissions/{sid}/approve", headers=editor,
                    json={"changes": {"title": "John H. Laporte, Jr. Class of 1967 Professor"}})
    assert r.status_code == 200
    assert client.get("/api/people/atif-mian-princeton-university").json()["title"].startswith("John H. Laporte")


def test_bad_suggestions(client, editor):
    assert client.post("/api/submissions", json={"kind": "correction", "person": "nobody",
                                                 "message": "x"}).status_code == 404
    assert client.post("/api/submissions", json={"kind": "new", "changes": {"name": "No Institution"}}).status_code == 422
    assert client.post("/api/submissions", json={"kind": "correction", "person": "atif-mian-princeton-university",
                                                 "changes": {"evil": 1}}).status_code == 422
    r = client.post("/api/submissions", json={"kind": "new", "changes": NEW_PERSON, "website": "spam.example"})
    assert r.status_code == 201 and r.json()["id"] == 0
    with db.SessionLocal() as s:
        assert s.query(Submission).count() == 0


def test_reject_and_rate_limit(client, editor):
    sid = client.post("/api/submissions", json={"kind": "correction", "person": "atif-mian-princeton-university",
                                                "message": "wrong university"}).json()["id"]
    r = client.post(f"/api/admin/submissions/{sid}/reject", headers=editor, json={"note": "source says otherwise"})
    assert r.status_code == 200 and r.json()["status"] == "rejected"
    for _ in range(4):
        client.post("/api/submissions", json={"kind": "correction", "person": "atif-mian-princeton-university",
                                              "message": "again"})
    assert client.post("/api/submissions", json={"kind": "correction", "person": "atif-mian-princeton-university",
                                                 "message": "again"}).status_code == 429


def test_public_never_shows_contact_email(client):
    client.post("/api/submissions", json={"kind": "new", "changes": NEW_PERSON, "contact_email": "hidden@example.org"})
    for path in ("/api/people?q=atif", "/api/people/atif-mian-princeton-university", "/api/meta"):
        assert "hidden@example.org" not in client.get(path).text


def test_simultaneous_edits_queue_instead_of_failing(client, editor):
    errors, slugs = [], ["atif-mian-princeton-university", "bilal-mansoor-texas-a-m-university-college-station"]

    def edit(i):
        try:
            for n in range(5):
                r = client.patch(f"/api/admin/people/{slugs[i % 2]}", headers=editor, json={"research": f"topic {i}-{n}"})
                if r.status_code != 200:
                    errors.append(r.status_code)
        except Exception as e:  # noqa: BLE001
            errors.append(repr(e))

    threads = [threading.Thread(target=edit, args=(i,)) for i in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []


# ---------- the site's data files ----------

def test_site_files_follow_edits(client, editor):
    r = client.get("/api/site/data.js")
    assert r.status_code == 200 and "window." in r.text and "Atif Mian" in r.text
    etag = r.headers["etag"]
    assert client.get("/api/site/data.js", headers={"If-None-Match": etag}).status_code == 304
    for path in ("publications.js", "grants.js", "supervision.js", "widget/index.json", "widget/nust.json"):
        assert client.get(f"/api/site/{path}").status_code == 200, path
    assert client.get("/api/site/widget/no-such-school.json").status_code == 404

    client.patch("/api/admin/people/atif-mian-princeton-university", headers=editor,
                 json={"research": "Quantum xylophonology"})
    r = client.get("/api/site/data.js", headers={"If-None-Match": etag})
    assert r.status_code == 200 and r.headers["etag"] != etag and "Quantum xylophonology" in r.text


# ---------- the home page's search, run on the server ----------

def test_people_js_is_brief(client):
    r = client.get("/api/site/people.js")
    assert r.status_code == 200 and 'window.DIRECTORY_SEARCH = "/api/site/search"' in r.text
    rows = [line for line in r.text.splitlines() if line.startswith('{"n":')]
    assert len(rows) == 2869
    # Names, places and Pakistani universities, but no research, quotes or links: those load as they're shown.
    assert '"Atif Mian"' in r.text and '"q":' not in r.text and '"r":' not in r.text and '"p":' not in r.text


def test_site_search_works_as_the_page_did(client):
    def search(q):
        return client.get("/api/site/search", params={"q": q}).json()

    first = search("atif mian")
    assert first["ids"][0] == "atif-mian-princeton-university" and first["corrected"] == []
    typo = search("cardiolgy")
    assert typo["words"] == ["cardiology"] and typo["corrected"] == [["cardiolgy", "cardiology"]]
    assert typo["ids"] == search("cardiology")["ids"] and len(typo["ids"]) > 20
    # What students call it: its alumni, who are among everyone the full name's three words find.
    aku = set(search("aku")["ids"])
    assert len(aku) > 100 and aku <= set(search("Aga Khan University")["ids"])
    assert search("zzzzqqq")["ids"] == []
    # Short words match whole words only: "ai" finds AI researchers, not everyone named Hasnain (one of them
    # does work on AI).
    hasnains, ai = set(search("hasnain")["ids"]), set(search("ai")["ids"])
    assert len(hasnains) > 2 and len(hasnains & ai) < len(hasnains) / 2


def test_cards_and_profiles_load_on_demand(client, editor):
    pid = "atif-mian-princeton-university"
    cards = client.get("/api/site/cards", params=[("id", pid), ("id", "no-such-person")]).json()
    assert list(cards) == [pid] and set(cards[pid]) == {"t", "r", "p"}
    person = client.get(f"/api/site/person/{pid}.json").json()
    assert person["n"] == "Atif Mian" and person["region"] == "New Jersey" and person["updated"]
    assert len(person["sim"]) <= 4 and pid not in [x["id"] for x in person["sim"]]
    assert {"sv", "gr", "checked"} <= set(person) and "pb" not in person
    ids = [x["id"] for x in client.get("/api/site/sitemap.json").json()]
    assert len(ids) == 2869 and pid in ids
    assert client.get("/api/site/person/no-such-person.json").status_code == 404

    client.patch(f"/api/admin/people/{pid}", headers=editor, json={"research": "Quantum xylophonology"})
    assert client.get("/api/site/search", params={"q": "xylophonology"}).json()["ids"] == [pid]
    assert client.get("/api/site/cards", params={"id": pid}).json()[pid]["r"] == "Quantum xylophonology"


def test_research_profiles_show_only_those_found(client, tmp_path):
    from app.importer import import_research_links

    pid, other = "atif-mian-princeton-university", "adeel-razi-monash-university"
    assert client.get(f"/api/site/person/{pid}.json").json()["rp"] == {}
    f = tmp_path / "research_links.json"
    f.write_text(json.dumps({"checked": "2026-12-11", "people": {
        pid: {"scholar": "https://scholar.google.com/citations?user=AbCdEfGhIjKl"},
        other: {"researchgate": "https://www.researchgate.net/profile/Adeel-Razi",
                "academia": "javascript:alert(1)"},
        "no-such-person": {"scholar": "https://scholar.google.com/citations?user=ZzZzZzZzZzZz"}},
        "sources": {pid: {"scholar": "orcid"}}}))
    with db.write_session() as s:
        result = import_research_links(s, f)
        s.commit()
    assert result["profiles"] == {"scholar": 1, "researchgate": 1} and result["skipped_bad_address"] == 1
    assert result["skipped_not_in_database"] == ["no-such-person"]
    # The profile page sees the change straight away, with only the sites found.
    assert client.get(f"/api/site/person/{pid}.json").json()["rp"] == {
        "scholar": "https://scholar.google.com/citations?user=AbCdEfGhIjKl"}
    assert client.get(f"/api/site/person/{other}.json").json()["rp"] == {
        "researchgate": "https://www.researchgate.net/profile/Adeel-Razi"}


def test_hidden_details_show_only_name_and_profile(client, editor):
    pid = "atif-mian-princeton-university"
    r = client.patch(f"/api/admin/people/{pid}", headers=editor, json={"details_hidden": True})
    assert r.status_code == 200 and r.json()["details_hidden"] and r.json()["research"]  # editors still see it all
    person = client.get(f"/api/site/person/{pid}.json").json()
    assert person["hd"] == 1 and person["n"] == "Atif Mian" and person["p"]
    assert not any(person[k] for k in ("u", "c", "co", "st", "ro", "s", "l", "t", "d", "r", "k", "a", "q", "f", "sv",
                                       "gr", "rp", "sim"))
    assert "e" not in person
    public = client.get(f"/api/people/{pid}").json()
    assert public["details_hidden"] and public["profile_url"] and public["institution"] is None
    assert not any(public[k] for k in ("research", "studied_at", "field", "title"))
    assert pid not in client.get("/api/site/search", params={"q": "household debt"}).json()["ids"]
    assert pid in client.get("/api/site/search", params={"q": "atif mian"}).json()["ids"]
    assert pid not in client.get("/api/site/search", params={"q": "princeton"}).json()["ids"]
    unis = client.get("/api/site/universities.json").json()
    assert all(u["name"] for u in unis["abroad"])
    assert client.get("/api/site/cards", params={"id": pid}).json()[pid]["r"] == ""
    client.patch(f"/api/admin/people/{pid}", headers=editor, json={"details_hidden": False})
    assert client.get(f"/api/site/person/{pid}.json").json()["r"]


def test_universities_list_where_they_teach_and_studied(client):
    d = client.get("/api/site/universities.json").json()
    people = client.get("/api/site/sitemap.json").json()
    assert d["people"] == len(people)
    assert sum(u["n"] for u in d["abroad"]) == d["people"]  # everyone teaches somewhere
    names = [u["name"] for u in d["abroad"]]
    assert names == sorted(names, key=str.lower) and len(set(names)) == len(names)
    assert all(u["co"] and u["n"] > 0 for u in d["abroad"])
    princeton = next(u for u in d["abroad"] if u["name"] == "Princeton University")
    assert princeton["co"] == "US" and princeton["region"] == "New Jersey"
    studied = {u["name"]: u["n"] for u in d["pakistan"]}
    assert list(studied) == sorted(studied, key=str.lower) and all(n > 0 for n in studied.values())
