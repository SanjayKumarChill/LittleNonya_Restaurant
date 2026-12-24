import ast
from pathlib import Path


MIGRATION = Path(__file__).parents[1] / "migrations" / "versions" / "0252bc9d375c_add_admin_password_reset_tokens.py"


def _function_calls(tree: ast.AST, function_name: str) -> list[ast.Call]:
    calls: list[ast.Call] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == function_name:
            calls.append(node)
    return calls


def test_reset_token_migration_revision_and_scope() -> None:
    source = MIGRATION.read_text(encoding="utf-8")
    tree = ast.parse(source)
    assignments = {}
    for node in tree.body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id in {"revision", "down_revision"}:
            assignments[node.target.id] = ast.literal_eval(node.value)
    assert assignments == {"revision": "0252bc9d375c", "down_revision": "b30aeb0313c5"}
    assert "neon_auth" not in source
    assert source.count("admin_password_reset_tokens") >= 10


def test_reset_token_migration_has_only_expected_upgrade_and_downgrade_operations() -> None:
    tree = ast.parse(MIGRATION.read_text(encoding="utf-8"))
    upgrade = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "upgrade")
    downgrade = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "downgrade")

    upgrade_names = [call.func.attr for call in _function_calls(upgrade, "create_table") + _function_calls(upgrade, "create_index")]
    assert upgrade_names == ["create_table", "create_index", "create_index", "create_index"]
    assert not _function_calls(upgrade, "drop_table")
    assert not _function_calls(upgrade, "drop_index")

    downgrade_names = [call.func.attr for call in _function_calls(downgrade, "drop_table") + _function_calls(downgrade, "drop_index")]
    assert downgrade_names == ["drop_table", "drop_index", "drop_index", "drop_index"]
    assert not _function_calls(downgrade, "create_table")
    assert not _function_calls(downgrade, "create_index")
