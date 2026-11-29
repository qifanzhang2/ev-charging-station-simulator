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
    final_result_list = []
    file_path =  "data/caltech201809.json"
    data,_ = load_acn_sessions(file_path)
    capacity_list = range(10,101,5)
    policy_list = {"EDF": EDFPolicy(), "LLF": LLFPolicy(), "Proportional":ProportionalSharePolicy(),"LLF-Feasible":FeasibleFirstLLFPolicy()}
    port_ids = set()
    simulation_times =[]
    for session in data:
        port_ids.add(session.port_id)
    for policy_name, policy in policy_list.items():
        for capacity in capacity_list:
            start_single_sim = time.perf_counter()
            energy_satisfied_rate, user_satisfied_ratio = run_one_experiment(capacity=capacity,port_ids=port_ids,policy = policy,sessions = data)
            elapsed_single_sim = time.perf_counter()-start_single_sim
            simulation_times.append(elapsed_single_sim)
            final_result_list.append((capacity, policy_name, energy_satisfied_rate,user_satisfied_ratio))
    avg_elapsed_time_single_sim = sum(simulation_times)/len(simulation_times)
    print(f"{'Capacity':<8} {'Policy':<14} {'Energy%':<9} {'User%':<9}")
    for capacity,policy,energy,user in final_result_list:
        print(f"{capacity:<8} {policy:<14} {energy:<9.1f} {user:<9.1f}")
    os.makedirs("results", exist_ok=True)
    with open("results/acn_caltech_201809.csv", "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["capacity_kw", "policy", "energy_delivered_pct", "drivers_satisfied_pct"])
        writer.writerows(final_result_list)
        print(f'Output file successfully written')
    elasped_entire_experiment = time.perf_counter()-start_entire_experiment
    print(f"Time for one sim: {avg_elapsed_time_single_sim:.2f}")
    print(f"Time for the entire experiment: {elasped_entire_experiment:.2f}")
    
    