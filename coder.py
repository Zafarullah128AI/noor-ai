"""Noor coding agent: code likho, chalao, error aaye to khud theek karo.
Safety: sirf safe Python (math/random/datetime/json/re/statistics), file/network/system access nahi.
"""
import ast
import io
import contextlib

ALLOWED_IMPORTS = {"math", "random", "datetime", "json", "re", "statistics", "itertools", "collections"}
BLOCKED = {"os", "sys", "subprocess", "socket", "requests", "open", "eval", "exec",
           "__import__", "input", "compile", "globals", "locals", "getattr", "setattr"}


def run_python(code: str) -> tuple[bool, str]:
    """Safe Python chalao. Wapas: (success, output_or_error)."""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return False, f"SyntaxError: {e}"
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] not in ALLOWED_IMPORTS:
                    return False, f"Import allowed nahi: {alias.name} (sirf {', '.join(sorted(ALLOWED_IMPORTS))})"
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".")[0] not in ALLOWED_IMPORTS:
                return False, f"Import allowed nahi: {node.module}"
        elif isinstance(node, ast.Name) and node.id in BLOCKED:
            return False, f"Ye allowed nahi: {node.id}"
        elif isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            return False, "Dunder access allowed nahi"
    safe_builtins = {k: __builtins__[k] if isinstance(__builtins__, dict) else getattr(__builtins__, k)
                     for k in ("print", "len", "range", "str", "int", "float", "list", "dict",
                               "set", "tuple", "bool", "abs", "min", "max", "sum", "sorted",
                               "enumerate", "zip", "round", "type", "isinstance", "map", "filter")}
    def _import(name, *a, **k):
        if name.split(".")[0] not in ALLOWED_IMPORTS:
            raise ImportError(name)
        return __import__(name, *a, **k)
    safe_builtins["__import__"] = _import
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            exec(compile(tree, "<noor-code>", "exec"), {"__builtins__": safe_builtins}, {})
        result = out.getvalue().strip()
        return True, result[:4000] if result else "(code chal gaya, koi output print nahi hua)"
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"
