import json

import pytest

from ev_sim.data_loader import load_acn_sessions

HOUR = 3600


def make_record(session_id, station, connect, disconnect, kwh):
    return {
        "sessionID": session_id,
        "stationID": station,
        "connectionTime": connect,
        "disconnectTime": disconnect,
        "kWhDelivered": kwh,
        "timezone": "America/Los_Angeles",
    }


def write_records(tmp_path, records):
    path = tmp_path / "sessions.json"
    path.write_text(json.dumps(records))
    return path


def test_times_are_seconds_from_local_midnight(tmp_path):
    # 14:23:05 GMT = 07:23:05 in Los Angeles (PDT, UTC-7) -> 26585 s after local midnight
    path = write_records(tmp_path, [
        make_record("s1", "EVSE-1", "Sat, 1 Sep 2018 14:23:05 GMT", "Sat, 1 Sep 2018 16:23:05 GMT", 7.5),
    ])
    sessions, skipped = load_acn_sessions(path)
    assert len(sessions) == 1
    assert sessions[0].arrival_time == pytest.approx(26585)
    assert sessions[0].departure_time == pytest.approx(26585 + 2 * HOUR)


def test_fields_are_mapped(tmp_path):
    path = write_records(tmp_path, [
        make_record("s1", "EVSE-1", "Sat, 1 Sep 2018 14:00:00 GMT", "Sat, 1 Sep 2018 18:00:00 GMT", 7.5),
    ])
    session = load_acn_sessions(path)[0][0]
    assert session.vehicle_id == "s1"
    assert session.port_id == "EVSE-1"
    assert session.energy_requested_kwh == pytest.approx(7.5)
    assert session.max_rate_kw == pytest.approx(6.656)


def test_second_day_is_offset_by_one_day(tmp_path):
    path = write_records(tmp_path, [
        make_record("s1", "EVSE-1", "Sun, 2 Sep 2018 14:23:05 GMT", "Sun, 2 Sep 2018 16:23:05 GMT", 5),
    ])
    session = load_acn_sessions(path)[0][0]
    assert session.arrival_time == pytest.approx(86400 + 26585)


def test_invalid_records_are_skipped_and_counted(tmp_path):
    path = write_records(tmp_path, [
        make_record("ok", "EVSE-1", "Sat, 1 Sep 2018 14:00:00 GMT", "Sat, 1 Sep 2018 18:00:00 GMT", 7.5),
        make_record("no_disconnect", "EVSE-2", "Sat, 1 Sep 2018 14:00:00 GMT", None, 7.5),
        make_record("zero_energy", "EVSE-3", "Sat, 1 Sep 2018 14:00:00 GMT", "Sat, 1 Sep 2018 18:00:00 GMT", 0),
        make_record("no_energy", "EVSE-4", "Sat, 1 Sep 2018 14:00:00 GMT", "Sat, 1 Sep 2018 18:00:00 GMT", None),
        make_record("bad_time", "EVSE-5", "Sat, 1 Sep 2018 18:00:00 GMT", "Sat, 1 Sep 2018 14:00:00 GMT", 7.5),
        make_record("zero_stay", "EVSE-6", "Sat, 1 Sep 2018 14:00:00 GMT", "Sat, 1 Sep 2018 14:00:00 GMT", 7.5),
    ])
    sessions, skipped = load_acn_sessions(path)
    assert [s.vehicle_id for s in sessions] == ["ok"]
    assert skipped["absence of disconnectTime"] == 1
    assert skipped["invalid energy"] == 2
    assert skipped["invalid time"] == 2
    assert len(sessions) + sum(skipped.values()) == 6
