import pytest

from scripts.shared import task_state


@pytest.fixture(autouse=True)
def isolate_translation_diagnostics(monkeypatch, tmp_path_factory):
    from scripts.core import translation_diagnostics
    from functools import cache

    @cache
    def isolated_root():
        return tmp_path_factory.mktemp("translation_diagnostics")

    monkeypatch.setattr(translation_diagnostics, "_root", isolated_root)


@pytest.fixture(autouse=True)
def disable_product_task_ledger_during_tests():
    """Prevent task-oriented tests from writing into the developer AppData database."""
    previous_repository = task_state.get_repository()
    task_state.configure_repository(None)
    yield
    task_state.configure_repository(previous_repository)
