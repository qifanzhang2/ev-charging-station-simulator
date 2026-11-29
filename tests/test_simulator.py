import pytest

from ev_sim import ChargingStationManager, EDFPolicy, ProportionalSharePolicy
from ev_sim.policies import FeasibleFirstLLFPolicy
from ev_sim.simulator import ChargingSession, Simulator

HOUR = 3600


def make_manager(capacity, port_ids, policy=None):
    m = ChargingStationManager(capacity, policy=policy)
    for pid in port_ids:
        m.add_port(pid, "FAST")
    return m


def test_single_session_is_served():
    m = make_manager(100, ["P1"])
    sessions = [ChargingSession(0, "P1", "V1", 50, 10, HOUR)]
    records = Simulator(m, sessions).run()
    assert len(records) == 1
    assert records[0].delivered_kwh == pytest.approx(10)
    assert records[0].satisfied


def test_power_is_released_when_a_vehicle_finishes():
    # 50 kW shared: 25 kW each. V1 needs 10 kWh -> done at 0.4 h, then V2 gets 50 kW.
    # V2 by its 2 h departure: 0.4 x 25 + 1.6 x 50 = 90 kWh.
    m = make_manager(50, ["P1", "P2"], policy=ProportionalSharePolicy())
    sessions = [
        ChargingSession(0, "P1", "V1", 50, 10, 3 * HOUR),
        ChargingSession(0, "P2", "V2", 50, 100, 2 * HOUR),
    ]
    records = {r.vehicle_id: r for r in Simulator(m, sessions).run()}
    assert records["V1"].delivered_kwh == pytest.approx(10)
    assert records["V2"].delivered_kwh == pytest.approx(90)


def test_vehicle_leaving_early_is_not_satisfied():
    m = make_manager(100, ["P1"])
    sessions = [ChargingSession(0, "P1", "V1", 50, 100, HOUR)]   # needs 2 h, stays 1 h
    records = Simulator(m, sessions).run()
    assert records[0].delivered_kwh == pytest.approx(50)
    assert records[0].requested_kwh == pytest.approx(100)
    assert not records[0].satisfied


def test_unplug_runs_before_plug_in_on_same_port_at_same_time():
    m = make_manager(100, ["P1"])
    sessions = [
        ChargingSession(0, "P1", "A", 50, 10, HOUR),
        ChargingSession(HOUR, "P1", "B", 50, 10, 2 * HOUR),   # B arrives the second A leaves
    ]
    records = Simulator(m, sessions).run()
    assert [r.vehicle_id for r in records] == ["A", "B"]
    assert all(r.satisfied for r in records)


def test_every_session_produces_exactly_one_record():
    m = make_manager(100, ["P1", "P2", "P3"])
    sessions = [
        ChargingSession(0, "P1", "A", 50, 10, HOUR),
        ChargingSession(600, "P2", "B", 50, 30, 2 * HOUR),
        ChargingSession(1200, "P3", "C", 50, 5, 3 * HOUR),
        ChargingSession(HOUR, "P1", "D", 50, 20, 4 * HOUR),
    ]
    records = Simulator(m, sessions).run()
    assert sorted(r.vehicle_id for r in records) == ["A", "B", "C", "D"]


def test_edf_serves_earlier_departure_in_full():
    # 50 kW for two cars that each want 50 kW. EDF gives everything to the earlier leaver.
    m = make_manager(50, ["P1", "P2"], policy=EDFPolicy())
    sessions = [
        ChargingSession(0, "P1", "Early", 50, 50, HOUR),       # needs exactly 1 h at 50 kW
        ChargingSession(0, "P2", "Late", 50, 50, 3 * HOUR),
    ]
    records = {r.vehicle_id: r for r in Simulator(m, sessions).run()}
    assert records["Early"].satisfied
    assert records["Late"].satisfied   # gets 50 kW after Early leaves at 1 h


def test_feasible_first_llf_runs_end_to_end():
    m = make_manager(50, ["P1", "P2"], policy=FeasibleFirstLLFPolicy())
    sessions = [
        ChargingSession(0, "P1", "Hopeless", 50, 100, HOUR),   # cannot finish even alone
        ChargingSession(0, "P2", "Feasible", 50, 50, 2 * HOUR),
    ]
    records = {r.vehicle_id: r for r in Simulator(m, sessions).run()}
    assert records["Feasible"].satisfied
    assert not records["Hopeless"].satisfied
