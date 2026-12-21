"""Dependency-free consistency checks; these do not substitute for runtime/integration tests."""
import ast
import csv
from collections import Counter
import json
import math
from pathlib import Path
import re
import tomllib

ROOT = Path(__file__).resolve().parents[1]


def main():
    files = [p for folder in ["backend", "ml", "scripts"] for p in (ROOT / folder).rglob("*.py")]
    for file in files:
        ast.parse(file.read_text(encoding="utf-8"), filename=str(file))
    json_files = [ROOT / "frontend/package.json", ROOT / "backend/risk_policy.json", ROOT / ".vscode/tasks.json"]
    for file in json_files:
        json.loads(file.read_text(encoding="utf-8"))
    tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    model_tree = ast.parse((ROOT / "backend/app/models/entities.py").read_text(encoding="utf-8"))
    tables = {}
    for node in model_tree.body:
        if not isinstance(node, ast.ClassDef):
            continue
        table = next((item.value.value for item in node.body if isinstance(item, ast.Assign)
                      and any(isinstance(t, ast.Name) and t.id == "__tablename__" for t in item.targets)), None)
        if table:
            tables[table] = {item.target.id for item in node.body if isinstance(item, ast.AnnAssign)
                             and item.target.id != "roles"}
    sql = (ROOT / "backend/alembic/versions/0001_schema.sql").read_text(encoding="utf-8")
    ddl_tables = dict(re.findall(r"CREATE TABLE (\w+)\s*\((.*?)\);", sql, re.DOTALL))
    assert set(tables) == set(ddl_tables), "ORM/migration table mismatch"
    for table, columns in tables.items():
        ddl_columns = set(re.findall(r"\b(\w+)\s+(?:UUID|VARCHAR\(|TEXT|BOOLEAN|TIMESTAMPTZ|DOUBLE PRECISION|BIGINT|INTEGER|JSONB|INET)\b", ddl_tables[table]))
        # VARCHAR's '(' is a nonword boundary; handle it separately.
        ddl_columns |= set(re.findall(r"\b(\w+)\s+VARCHAR\(", ddl_tables[table]))
        ddl_columns.update({"model_registry": {"source_module"}, "security_alerts": {"behaviour_prediction_id"}}.get(table, set()))
        assert columns == ddl_columns, f"Column mismatch in {table}: {columns ^ ddl_columns}"
    links = 0
    for file in [ROOT / "README.md", *(ROOT / "docs").glob("*.md")]:
        for link in re.findall(r"\]\(([^)]+)\)", file.read_text(encoding="utf-8")):
            if "://" in link or link.startswith("#"):
                continue
            target = (file.parent / link.split("#")[0]).resolve()
            assert target.exists(), f"Broken documentation link in {file.name}: {link}"
            links += 1
    routes = []
    for file in (ROOT / "backend/app/routers").glob("*.py"):
        tree = ast.parse(file.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for decorator in node.decorator_list:
                    if isinstance(decorator, ast.Call) and isinstance(decorator.func, ast.Attribute) and decorator.func.attr in {"get", "post", "patch"}:
                        routes.append((file.stem, decorator.func.attr, ast.literal_eval(decorator.args[0])))
    required_routes = {
        "auth": {("post", "/login"), ("post", "/logout"), ("get", "/me"), ("post", "/change-password")},
        "dashboard": {("get", "/summary"), ("get", "/attack-distribution"), ("get", "/network-trends"), ("get", "/recent-alerts")},
        "network": {("get", "/datasets"), ("get", "/features"), ("post", "/predict"), ("post", "/predict-batch"), ("get", "/events"), ("get", "/events/{event_id}"), ("get", "/predictions"), ("get", "/predictions/{prediction_id}")},
        "models": {("get", ""), ("get", "/{model_id}"), ("get", "/{model_id}/metrics"), ("get", "/{model_id}/features"), ("patch", "/{model_id}/status")},
        "alerts": {("get", ""), ("get", "/{alert_id}"), ("patch", "/{alert_id}/status")},
        "admin": {("get", "/users"), ("post", "/users"), ("patch", "/users/{user_id}"), ("get", "/roles"), ("patch", "/roles/{role_id}"), ("get", "/audit-logs")},
    }
    for module, endpoints in required_routes.items():
        actual = {(method, path) for owner, method, path in routes if owner == module}
        assert endpoints <= actual, f"Missing routes in {module}: {endpoints - actual}"
    fixture_path = ROOT / "datasets/samples/synthetic_demo.csv"
    fixture = None
    if fixture_path.exists():
        with fixture_path.open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        assert rows, "Synthetic fixture is empty"
        counts = Counter(row["label"] for row in rows)
        assert set(counts) == {"Normal", "DoS", "Reconnaissance"}
        for row in rows:
            assert set(row) == {"flow_duration", "total_fwd_packets", "total_bwd_packets", "flow_packets_per_second", "protocol", "label"}
            for field in ("flow_duration", "total_fwd_packets", "total_bwd_packets", "flow_packets_per_second"):
                assert math.isfinite(float(row[field])) and float(row[field]) >= 0
        fixture = {"rows": len(rows), "class_counts": dict(counts), "provenance": "synthetic demonstration only"}
    print(json.dumps({"python_files_parsed": len(files), "json_files_parsed": len(json_files),
                      "orm_migration_tables_matched": len(tables), "local_documentation_links_checked": links,
                      "application_routes_declared": len(routes),
                      "synthetic_csv_fixture": fixture,
                      "scope": "static checks only; no dependency imports, database, training or browser verification"}, indent=2))


if __name__ == "__main__":
    main()
