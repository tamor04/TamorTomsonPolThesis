import csv
import os

RESULTS_FILE = "experiment_results.csv"

FIELDNAMES = [
    "trial_id", "test_point_label", "ground_truth_x", "ground_truth_y",
    "estimated_x", "estimated_y", "position_error_m",
    "num_witnesses", "quorum_met", "accepted",
    "rms_residual", "inside_zone",
    "timestamp_spread_s", "proof_latency_s",
    "rejection_reason"
]

def init_log():
    if not os.path.exists(RESULTS_FILE):
        with open(RESULTS_FILE, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()

def log_trial(data: dict):
    with open(RESULTS_FILE, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writerow(data)
