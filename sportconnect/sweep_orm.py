"""Static sweep: validate ORM lookups and ModelForm fields against real model schemas."""
import ast
import os
import sys

import django

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")
django.setup()

from django.apps import apps

ROOT = os.path.dirname(os.path.abspath(__file__))
QUERY_METHODS = {"filter", "get", "exclude", "order_by", "values", "values_list",
                 "only", "defer", "select_related", "prefetch_related"}


def resolve_model(name, app_label, imports):
    """Resolve a name used as `<Name>.objects` to a Django model class."""
    # name may be imported from <app>.models or defined locally
    mod = imports.get(name)
    if mod:
        app, model_name = mod
        try:
            return apps.get_model(app, model_name)
        except LookupError:
            return None
    # assume it's a model in the current app
    try:
        return apps.get_model(app_label, name.lower())
    except LookupError:
        return None


def iter_apps():
    for app_config in apps.get_app_configs():
        yield app_config.label, os.path.join(ROOT, app_config.path)


def check_lookup(model, lookup, where):
    """Return error string or None for a lookup like 'a__b' or '-c__d'."""
    lookup = lookup.lstrip("-")
    if not lookup or lookup == "pk":
        return None
    parts = lookup.split("__")
    # strip query operators at the end of a part
    OPERATORS = ("gt", "gte", "lt", "lte", "exact", "iexact", "contains",
                 "icontains", "startswith", "istartswith", "endswith",
                 "iendswith", "in", "isnull", "range", "date", "year", "month",
                 "day", "hour", "minute", "second", "week_day", "iso_year",
                 "regex", "iregex", "search", "unaccent", "isempty", "len",
                 "overlap", "contained_by", "bitwise_and", "bitwise_or",
                 "bitwise_xor", "bitwise_lshift", "bitwise_rshift")
    clean = []
    for p in parts:
        if p in OPERATORS:
            continue
        for op in OPERATORS:
            suffix = "__" + op
            if p.endswith(suffix):
                p = p[: -len(suffix)]
                break
        clean.append(p)
    if not clean:
        return None
    if clean[0] == "pk":
        clean[0] = "id"
    try:
        field = model._meta.get_field(clean[0])
    except Exception:
        return f"{where}: {model._meta.label}.{lookup} -> unknown field '{clean[0]}'"
    for part in clean[1:]:
        related = getattr(field, "related_model", None)
        if related is None:
            return f"{where}: {model._meta.label}.{lookup} -> '{part}' under non-relational '{clean[0]}'"
        try:
            field = related._meta.get_field(part)
        except Exception:
            return f"{where}: {model._meta.label}.{lookup} -> unknown '{part}' on {related._meta.label}"
    return None


def string_args(node):
    """Yield string literal args of a Call."""
    for a in node.args:
        if isinstance(a, ast.Constant) and isinstance(a.value, str):
            yield a.value


def kwarg_names(node):
    for kw in node.keywords:
        if kw.arg:
            yield kw.arg.split("__")[0]


def process_file(path, app_label):
    try:
        tree = ast.parse(open(path, encoding="utf-8-sig").read())
    except SyntaxError as e:
        yield f"SYNTAX {path}: {e}"
        return

    # import map: local name -> (app_label, model_name)
    imports = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            mod = node.module
            if node.level and mod == "models" or (node.level and mod.startswith("models.")):
                target_app = app_label
            elif mod.endswith("models") or ".models." in mod or mod.endswith("models."):
                parts = mod.split(".")
                if parts[-1] == "models":
                    target_app = parts[-2] if len(parts) >= 2 else app_label
                else:
                    target_app = mod.split(".")[0]
            else:
                continue
            for a in node.names:
                imports[a.asname or a.name] = (target_app, a.name.lower())
        elif isinstance(node, ast.Import):
            pass

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        # Model.objects.<method>(...)
        if (isinstance(func, ast.Attribute) and func.attr in QUERY_METHODS
                and isinstance(func.value, ast.Attribute)
                and func.value.attr == "objects"
                and isinstance(func.value.value, ast.Name)):
            model = resolve_model(func.value.value.id, app_label, imports)
            if model is None:
                continue
            where = f"{os.path.relpath(path, ROOT)}:{node.lineno}"
            for kw in node.keywords:
                if kw.arg:
                    err = check_lookup(model, kw.arg, f"{where} kwarg")
                    if err:
                        yield err
            if func.attr == "order_by":
                for s in string_args(node):
                    for piece in s.split(","):
                        piece = piece.strip()
                        if piece:
                            err = check_lookup(model, piece, f"{where} order_by")
                            if err:
                                yield err
            elif func.attr in ("values", "values_list", "only", "defer",
                               "select_related", "prefetch_related"):
                for s in string_args(node):
                    for piece in s.split(","):
                        piece = piece.strip()
                        if piece:
                            err = check_lookup(model, piece, f"{where} {func.attr}")
                            if err:
                                yield err

        # ModelForm Meta fields list
        if isinstance(func, ast.ClassDef):
            pass

    # second pass for ModelForm Meta fields
    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef):
            continue
        for item in node.body:
            if not (isinstance(item, ast.ClassDef) and item.name == "Meta"):
                continue
            meta_model = None
            meta_fields = None
            for stmt in item.body:
                if isinstance(stmt, ast.Assign):
                    for t in stmt.targets:
                        if isinstance(t, ast.Name) and t.id == "model" and isinstance(stmt.value, ast.Name):
                            meta_model = resolve_model(stmt.value.id, app_label, imports)
                        if isinstance(t, ast.Name) and t.id == "fields" and isinstance(stmt.value, (ast.List, ast.Tuple)):
                            meta_fields = [e.value for e in stmt.value.elts
                                           if isinstance(e, ast.Constant) and isinstance(e.value, str)]
            if meta_model and meta_fields and "__all__" not in meta_fields:
                where = f"{os.path.relpath(path, ROOT)}:{item.lineno} Meta.fields"
                for f in meta_fields:
                    if f == "id" or f == "pk":
                        continue
                    try:
                        meta_model._meta.get_field(f)
                    except Exception:
                        yield f"{where}: {meta_model._meta.label} has no field '{f}'"


def main():
    total = 0
    for app_label, app_path in iter_apps():
        for dirpath, _dirs, files in os.walk(app_path):
            if "migrations" in dirpath or "__pycache__" in dirpath or "tests" in dirpath.split(os.sep):
                continue
            for fn in files:
                if not fn.endswith(".py"):
                    continue
                path = os.path.join(dirpath, fn)
                for err in process_file(path, app_label):
                    print(err)
                    total += 1
    print(f"\n{total} issue(s) found")


if __name__ == "__main__":
    main()
