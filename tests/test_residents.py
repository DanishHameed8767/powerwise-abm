from powerwise.residents import POLICIES, Resident, History, negotiate
from tests.test_workflow import dashboard, click


def test_bargaining():
    team = [Resident("Sara", 2, 0, 8), Resident("Ahmed", 4, 2, 8)]
    run = lambda key: negotiate(team, [History(), History()], 150, 100, key)
    assert run("once")["lengths"] == [3, 0]
    assert run("counter")["lengths"] == (2, 4)
    assert run("counter")["starts"] == [0, 2]
    assert run("informed")["lengths"] == (2, 4)
    assert any(turn == 2 for turn, _, _ in run("counter")["messages"])


def test_remember():
    people = [Resident("A", 2), Resident("B", 2)]
    history = [History(reductions=2), History()]
    assert negotiate(people, history, 100, 200, "memory")["thresholds"] == [4, 2]
    assert negotiate(people, history, 100, 200, "counter")["thresholds"] == [2, 2]


def test_no_energy():
    for mode in POLICIES:
        assert not any(
            negotiate([Resident("A", 1)], [History()], 0, 100, mode)["lengths"]
        )


def test_replay(dashboard):
    click(dashboard, "Run resident simulation")
    assert len(dashboard.chat_message) > 5
    assert any("replay" in item.value.lower() for item in dashboard.subheader)


def test_default_memory_event():
    team = [Resident("Sara", 2, 0, 8), Resident("Ahmed", 4, 2, 8)]
    state = [History(), History()]
    records = []
    for _ in range(4):
        event = negotiate(team, state, 150, 100, "memory")
        records.append(tuple(event["lengths"]))
        state = event["next_state"]
    assert records == [(2, 4), (2, 4), (4, 0), (2, 4)]


def test_controls():
    team = [Resident("A", 4), Resident("B", 4)]
    for mode in POLICIES:
        assert (
            sum(negotiate(team, [History(), History()], 200, 200, mode)["lengths"]) == 8
        )
        assert sum(
            negotiate(team, [History(), History()], 100, 200, mode)["lengths"]
        ) == (0 if mode == "once" else 4)


def test_transcript_includes_lost_accepted_session():
    people = [Resident(str(i), n, 0, 8) for i, n in enumerate((1, 1, 1, 4))]
    event = negotiate(people, [History()] * 4, 150, 200, "counter")
    assert event["first"][2] == 1 and event["lengths"][2] == 0
    assert any("withdrawn" in text for _, _, text in event["messages"])

def test_saved_household():
    from powerwise.ui.scenario import encode,decode
    import pytest,json
    saved=('demo',[Resident('A',1,0,8),Resident('B',3,2,8,True)],'counter',2,150,100)
    record=decode(encode(saved))
    assert record['residents'][1]==dict(name='B',minimum=45,earliest=30,essential=True)
    record['residents'][0]['minimum']=19
    with pytest.raises(ValueError):
        decode(json.dumps(record))

def test_playback_change(dashboard):
    click(dashboard,'Run resident simulation')
    radio=next(r for r in dashboard.radio if r.label=='Play this outage')
    radio.set_value('Counteroffers with memory').run()
    assert not dashboard.exception
    assert any('Counteroffers with memory' in c.value for c in dashboard.caption)
