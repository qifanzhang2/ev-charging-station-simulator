from ev_sim.data_loader import load_acn_sessions
from ev_sim.manager import ChargingStationManager
from ev_sim.policies import EDFPolicy,LLFPolicy,ProportionalSharePolicy,FeasibleFirstLLFPolicy
from ev_sim.simulator import Simulator
import time
import csv
import os
def add_ports_to_manager(total_capacity_grid,policy,port_ids):
    manager = ChargingStationManager(total_capacity_grid,policy = policy)
    for port_id in port_ids:
        manager.add_port(port_id,"STANDARD")
    return manager

def run_one_experiment(capacity, port_ids, policy, sessions):
    manager = add_ports_to_manager(total_capacity_grid=capacity,policy= policy, port_ids = port_ids)
    sim = Simulator(manager, sessions)
    records = sim.run()
    total_delivered_kWh = sum(record.delivered_kwh for record in records)
    total_requested_kWh = sum(record.requested_kwh for record in records)
    energy_satisfied_rate = (total_delivered_kWh/total_requested_kWh) * 100
    time_sensitive_satisfied_ratio = sum(1 for record in records if record.satisfied)/len(records) * 100
    return (energy_satisfied_rate,time_sensitive_satisfied_ratio)
    
    
if __name__ == "__main__":
    start_entire_experiment = time.perf_counter()

    MONTHS = [
        (2018, 9), (2018, 10), (2018, 11), (2018, 12),
        (2019, 1), (2019, 2), (2019, 3), (2019, 4), (2019, 5), (2019, 6),
        (2019, 7), (2019, 8), (2019, 9), (2019, 10),
    ]
    capacity_list = range(10, 101, 5)
    policy_list = {
        "EDF": EDFPolicy(),
        "LLF": LLFPolicy(),
        "LLF-Feasible": FeasibleFirstLLFPolicy(),
        "Proportional": ProportionalSharePolicy(),
    }
    output_path = "results/acn_caltech_monthly.csv"

    final_result_list = []
    simulation_times = []

    for year, month in MONTHS:
        month_label = f"{year}-{month:02d}"
        file_path = f"data/caltech_{year}{month:02d}.json"
        data, skipped = load_acn_sessions(file_path, year, month)
        port_ids = {session.port_id for session in data}

        for policy_name, policy in policy_list.items():
            for capacity in capacity_list:
                start_single_sim = time.perf_counter()
                energy_satisfied_rate, user_satisfied_ratio = run_one_experiment(
                    capacity=capacity, port_ids=port_ids, policy=policy, sessions=data)
                simulation_times.append(time.perf_counter() - start_single_sim)
                final_result_list.append(
                    (month_label, capacity, policy_name, energy_satisfied_rate, user_satisfied_ratio))

        print(f"{month_label}: {len(data)} sessions, {len(port_ids)} ports, "
              f"skipped {sum(skipped.values())}")

    os.makedirs("results", exist_ok=True)
    with open(output_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["month", "capacity_kw", "policy", "energy_delivered_pct", "drivers_satisfied_pct"])
        writer.writerows(final_result_list)
    print(f"Wrote {len(final_result_list)} rows to {output_path}")

    avg_elapsed_time_single_sim = sum(simulation_times) / len(simulation_times)
    elapsed_entire_experiment = time.perf_counter() - start_entire_experiment
    print(f"Average time per simulation: {avg_elapsed_time_single_sim:.2f} s")
    print(f"Time for the entire experiment: {elapsed_entire_experiment:.2f} s")