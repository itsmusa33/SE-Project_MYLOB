"""NFR-04 / NFR-05 guardrails that run with the standard library only.

`lint-imports` (import-linter, configured in pyproject.toml) enforces the same rules in CI;
this test makes them part of the normal test run too.
"""
import ast
import pathlib
import unittest

SRC = pathlib.Path(__file__).resolve().parents[1] / "src" / "mylob"
FRAMEWORKS = {"fastapi", "starlette", "pydantic", "sqlalchemy", "psycopg", "jwt", "uvicorn"}


def imported_modules(path: pathlib.Path) -> set[str]:
    tree = ast.parse(path.read_text())
    mods: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            mods.add(node.module)
    return mods


def layer_files(layer: str):
    return sorted((SRC / layer).rglob("*.py"))


class ArchitectureRules(unittest.TestCase):
    def test_domain_is_framework_free(self):                       # NFR-04
        for f in layer_files("domain"):
            for mod in imported_modules(f):
                root = mod.split(".")[0]
                self.assertNotIn(root, FRAMEWORKS, f"{f.relative_to(SRC)} imports {mod}")

    def test_domain_does_not_depend_on_outer_layers(self):
        for f in layer_files("domain"):
            for mod in imported_modules(f):
                for outer in ("mylob.application", "mylob.infrastructure", "mylob.api"):
                    self.assertFalse(mod.startswith(outer), f"{f.relative_to(SRC)} imports {mod}")

    def test_application_does_not_depend_on_api_or_infrastructure(self):
        for f in layer_files("application"):
            for mod in imported_modules(f):
                self.assertFalse(mod.startswith(("mylob.api", "mylob.infrastructure")),
                                 f"{f.relative_to(SRC)} imports {mod}")
                self.assertNotIn(mod.split(".")[0], FRAMEWORKS, f"{f.relative_to(SRC)} imports {mod}")

    def test_infrastructure_does_not_depend_on_api(self):
        for f in layer_files("infrastructure"):
            for mod in imported_modules(f):
                self.assertFalse(mod.startswith("mylob.api"), f"{f.relative_to(SRC)} imports {mod}")

    def test_only_infrastructure_touches_sqlalchemy(self):
        for layer in ("domain", "application", "api"):
            for f in layer_files(layer):
                self.assertNotIn("sqlalchemy", {m.split(".")[0] for m in imported_modules(f)},
                                 f"{f.relative_to(SRC)} imports sqlalchemy")


if __name__ == "__main__":
    unittest.main()
