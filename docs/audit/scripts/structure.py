"""Read-only facts about routes, error shapes, schema and migrations."""
import collections, inspect, re, sys, tempfile
sys.path.insert(0, ".")
from app import create_app
d = tempfile.mkdtemp(); app = create_app(db_path=d + "/a.db", env="testing")
R = [r for r in app.url_map.iter_rules()]
v1 = [r for r in R if str(r).startswith("/api/v1")]; old = [r for r in R if str(r).startswith("/api/") and r not in v1]
print("routes", len(R), "v1", len(v1), "original", len(old), "pages", len(R) - len(v1) - len(old))
src = {r.endpoint: inspect.getsource(inspect.unwrap(app.view_functions[r.endpoint])) for r in v1}
files = collections.Counter(app.view_functions[r.endpoint].__module__ for r in v1); print(files.most_common())
print("v1 without a rate limit in the handler or its module:", collections.Counter(app.view_functions[r.endpoint].__module__ for r in v1 if "rate_limit" not in src[r.endpoint] and "_user()" not in src[r.endpoint]))
print("list endpoints with paging args:", [str(r) for r in v1 if re.search(r"limit|offset|cursor|page", src[r.endpoint]) and "GET" in r.methods][:40])
c = app.test_client()
for m, p, j in [("GET","/api/v1/nope",None),("GET","/api/nope",None),("GET","/api/v1/me",None),("POST","/api/chat",{}),("POST","/api/v1/auth/login",{}),("GET","/api/v1/auth/login",None),("GET","/account/reset-password",None),("GET","/body",None)]:
    r = c.open(p, method=m, json=j); print(m, p, r.status_code, r.content_type, r.data[:130])
from sqlalchemy import inspect as si
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from preventvital.models import Base
ext = app.extensions["preventvital"]; I = si(ext.db.engine)
with ext.db.engine.connect() as cn:
    diff = compare_metadata(MigrationContext.configure(cn), Base.metadata)
print("tables", len(Base.metadata.tables), "schema drift", [str(x)[:140] for x in diff][:12], len(diff))
noidx = []
for t in Base.metadata.sorted_tables:
    idx = {i.columns.keys()[0] for i in t.indexes} | {list(c.columns.keys())[0] for c in t.constraints if c.columns and c.__class__.__name__ in ("UniqueConstraint", "PrimaryKeyConstraint")}
    noidx += [f"{t.name}.{c.name}" for c in t.columns if c.foreign_keys and c.name not in idx]
print("foreign keys without an index", len(noidx), noidx)
