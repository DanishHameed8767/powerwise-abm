"""Run the offline presentation with no provider client."""
from streamlit.testing.v1 import AppTest

def test_replay_without_provider(monkeypatch):
    import openai
    def denied(*args,**kwargs):
        raise AssertionError('Paid client is disabled during replay')
    monkeypatch.setattr(openai,'OpenAI',denied)
    dashboard=AppTest.from_file('../demo.py',default_timeout=30).run()
    assert not dashboard.exception
    assert len(dashboard.tabs)==2
    for label in ['Verify all 24 pairs','Replay recorded choices in CrewAI','Run resident simulation']:
        next(b for b in dashboard.button if b.label==label).click().run()
        assert not dashboard.exception
    assert not any('paid' in b.label.lower() for b in dashboard.button)
