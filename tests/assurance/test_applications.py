"""PreventVital and MediBot are two applications (governance/applications.json): every file, address, table and result has an
owner, the crossings between the code trees do not grow unnoticed, and the plan of PreventVital 2.0 is about PreventVital only."""
import ast
import json
import re
import subprocess
from fnmatch import fnmatch
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
REG = json.loads((ROOT / "governance/applications.json").read_text(encoding="utf-8"))
PLAN = (ROOT / "docs/product/PREVENTVITAL_2_MASTER_PLAN.md").read_text(encoding="utf-8")
STUDY = (ROOT / "docs/architecture/PREVENTVITAL_MEDIBOT_SEPARATION.md").read_text(encoding="utf-8")


def owner(rules, name):
    return next((who for pattern, who in rules if fnmatch(name, pattern)), None)


def files():
    try:
        out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
    except (OSError, subprocess.CalledProcessError):
        out = []
    return [x for x in out if x] or [p.relative_to(ROOT).as_posix() for d in ("chatbot", "preventvital", "templates") for p in (ROOT / d).rglob("*.py")]


def test_every_rule_for_files_is_used_and_names_a_known_owner():
    names = files()
    for i, (pattern, who) in enumerate(REG["files"]):
        assert who in REG["owners"], pattern
        assert any(fnmatch(n, pattern) and not any(fnmatch(n, p) for p, _ in REG["files"][:i]) for n in names) or pattern == "*", f"{pattern} matches nothing new"
    assert owner(REG["files"], "chatbot/engine.py") == "medibot" and owner(REG["files"], "preventvital/vita/service.py") == "preventvital"
    assert owner(REG["files"], "medical_safety/emergency_rules.py") == "shared"


def using(folder, name):
    """Files below `folder` that import the package `name`, wherever in the file."""
    out = []
    for p in (ROOT / folder).rglob("*.py"):
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            names = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""] if isinstance(n, ast.ImportFrom) and not n.level else []
            if any(x.split(".")[0] == name for x in names):
                out.append(p.relative_to(ROOT).as_posix())
    return sorted(set(out))


def test_the_crossings_between_the_code_trees_do_not_grow():
    assert using("preventvital", "chatbot") == sorted(REG["crossings"]["preventvital to chatbot"])
    assert using("chatbot", "preventvital") == REG["crossings"]["chatbot to preventvital"]


def test_the_shared_safety_part_uses_no_application_and_no_application_code_of_preventvital_uses_medibot():
    """SEP-2: applications use the shared part; the shared part uses none of them; the two applications never use each other."""
    assert using("medical_safety", "chatbot") == using("medical_safety", "preventvital") == using("medical_safety", "app") == []
    assert {owner(REG["files"], p) for p in using("preventvital", "chatbot")} == {"medibot"}


def test_every_address_has_an_owner_and_medibot_has_none_under_v1(tmp_path):
    from app import create_app
    app = create_app(db_path=str(tmp_path / "a.db"), env="testing", overrides={"KNOWLEDGE_DIR": str(tmp_path / "k")})
    routes = {r.rule for r in app.url_map.iter_rules()}
    own = {r for r in routes if owner(REG["routes"], r) == "medibot"}
    assert {"/", "/api/chat"} <= own and not any(r.startswith("/api/v1/") for r in own)
    assert all(owner(REG["routes"], r) in REG["owners"] for r in routes)
    assert not {r for r in routes if r.startswith("/api/") and not r.startswith("/api/v1/")} - own - {"/api/health", "/api/ready"}


def test_the_tables_of_medibot_hang_on_no_other_table():
    from preventvital import models  # noqa: F401
    from preventvital.core.models import Base
    tables, bot = Base.metadata.tables, set(REG["tables"]["medibot"])
    assert bot | set(REG["tables"]["shared"]) <= set(tables)
    for name, table in tables.items():
        for key in table.foreign_keys:
            assert (name in bot) == (key.column.table.name in bot), f"{name} -> {key.column.table.name}"


def test_every_result_says_which_application_it_is_about():
    rules = REG["evaluations"]["files"]
    assert not [p.name for p in (ROOT / "docs/evaluation").iterdir() if owner(rules, p.name) is None]


def test_the_plan_of_preventvital_leaves_medibot_out():
    scope = PLAN.split("### Scope")[1].split("\n## ")[0]
    assert "MediBot is a separate application" in scope and "PREVENTVITAL_MEDIBOT_SEPARATION.md" in scope
    assert "medibot" not in PLAN.replace(scope, "").lower().replace("preventvital_medibot_separation", "")
    prototype = (ROOT / "docs/product/preventvital2/prototype.html").read_text(encoding="utf-8")
    assert "medibot" not in prototype.lower()


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    from app import create_app
    folder = tmp_path_factory.mktemp("apps")
    return create_app(db_path=str(folder / "a.db"), env="testing", overrides={"KNOWLEDGE_DIR": str(folder / "k")}).test_client()


def test_the_page_of_medibot_leads_to_no_other_application(client):
    page = client.get("/").get_data(as_text=True)
    assert "MediBot" in page and not re.search(r"preventvital|\bvita\b", page, re.I)
    assert not re.findall(r'<a[^>]+href="/[^"]+"', page)


def test_the_source_of_the_pages_of_preventvital_does_not_name_medibot():
    found = [p.relative_to(ROOT).as_posix() for p in [*(ROOT / "frontend/src").rglob("*.ts*"), ROOT / "templates/spa.html"]
             if "medibot" in p.read_text(encoding="utf-8").lower() and p.name != "api.generated.ts"]      # made from the API's own descriptions
    assert found == []
    assert not re.search(r'href="/"', "".join(p.read_text(encoding="utf-8") for p in (ROOT / "frontend/src").rglob("*.tsx")))


@pytest.mark.parametrize("path,name", [("/no-such-page", None), ("/labs/nothing", "PreventVital"), ("/account/nothing", "PreventVital")])
def test_an_unknown_address_shows_no_application_by_mistake_and_keeps_the_help(client, path, name):
    r = client.get(path)
    page = r.get_data(as_text=True)
    assert r.status_code == 404 and "Page not found" in page and "MediBot" not in page
    assert ("PreventVital" in page) is bool(name)
    assert 'href="tel:112"' in page and 'href="tel:14416"' in page


def test_answers_of_preventvital_carry_its_own_name():
    from chatbot.response_generator import DISCLAIMER as BOT
    from preventvital.knowledge.answer import DISCLAIMER as OWN
    assert OWN == BOT.replace("MediBot", "PreventVital") and "MediBot" not in OWN


def test_the_study_moves_nothing_and_keeps_the_locks():
    for part in ("A proposal. Nothing was moved", "ownership matrix", "Shared dependency matrix", "Data isolation", "Independent start", "Tests and CI", "Migration roadmap",
                 "Risks", "Independent releases", "b7dc8fb", "RB-1"):
        assert part in STUDY, part
    assert not (ROOT / "apps").exists() and not (ROOT / "packages").exists()
