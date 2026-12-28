"""Exercise the local dashboard without touching a real household or model."""

import pytest
from streamlit.testing.v1 import AppTest
from powerwise import storage


@pytest.fixture
def dashboard(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB", tmp_path / "demo.db")
    app = AppTest.from_file("../app.py", default_timeout=30).run()
    assert not app.exception
    return app


def click(app, label):
    next(button for button in app.button if button.label == label).click().run()
    assert not app.exception


def test_empty_list_needs_a_request(dashboard):
    click(dashboard, "Start with an empty list")
    assert "Generate schedule" not in [button.label for button in dashboard.button]


def test_battery_change_invalidates_proposal(dashboard):
    click(dashboard, "Generate schedule")
    battery = next(
        field
        for field in dashboard.number_input
        if field.label.startswith("Usable output")
    )
    battery.set_value(300).run()
    assert not dashboard.exception
    assert not any(button.label.startswith("Approve") for button in dashboard.button)
    assert not next(
        button for button in dashboard.button if button.label == "Generate schedule"
    ).disabled


def test_local_comparison_is_separate_from_home(dashboard):
    click(dashboard, "Run comparison")
    with storage.connect() as db:
        assert db.execute("SELECT COUNT(*) FROM experiment_results").fetchone()[0] == 16
        assert storage.state(db, "Home")[0] == 0
