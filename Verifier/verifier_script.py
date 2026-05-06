"""
Independent Verifier Logic for the Proof-of-Location System.

This script allows any third party to cryptographically verify a collected PoL JSON.
It checks the Prover's ECDSA signature and runs Verification Triangles
to validate geometric consistency, ensuring distances are physically possible.
"""

import json
import itertools
import numpy as np
from scipy.optimize import least_squares
from web3.auto import w3
from eth_account.messages import encode_defunct

# Threshold for geometric consistency (in meters)
VAR_THRESHOLD = 2.0

def trilaterate(coords, dists):
    """Basic trilateration using least squares."""
    def equations(guess):
        return [np.linalg.norm(guess - np.array(coords[i])) - dists[i] for i in range(len(coords))]
    return least_squares(equations, [0.65, 0.475]).x

def verify_geometric_consistency(coords, dists):
    """
    Verification Triangles
    Selects combinations of 3 witnesses, computes position for each set,
    and checks if the maximum pairwise distance between estimates exceeds a threshold.
    """
    estimates = []
    
    # Generate all combinations of 3 anchors
    for subset in itertools.combinations(range(len(coords)), 3):
        sub_coords = [coords[i] for i in subset]
        sub_dists = [dists[i] for i in subset]
        
        xy = trilaterate(sub_coords, sub_dists)
        estimates.append(xy)
        
    print(f"Geometric subset estimates (triangles):")
    for i, est in enumerate(estimates):
        print(f"  Triangle {i+1}: X={est[0]:.3f}m, Y={est[1]:.3f}m")
        
    # Calculate maximum pairwise distance between independent geometric estimates
    max_diff = 0.0
    for p1, p2 in itertools.combinations(estimates, 2):
        diff = np.linalg.norm(p1 - p2)
        if diff > max_diff:
            max_diff = diff
            
    print(f"Maximum geometric variation: {max_diff:.3f}m (Threshold: {VAR_THRESHOLD:.1f}m)")
    # If the maximum shift distance between independent sub-triangles is tight/concentrated it implies the measurement set is valid and robust internally.
    return max_diff <= VAR_THRESHOLD

def verify_proof(filepath="../pol_proof.json"):
    try:
        # Load the assembled PoL JSON dumped by the prover aggregator
        with open(filepath, "r") as f:
            proof = json.load(f)
    except FileNotFoundError:
        print("[REJECTED: No Proof Found]")
        return

    print("=== START VERIFICATION ===")
    
    # Recover and Verify Prover Signature
    # We must format the dictionary exactly as it was stringified on the Prover to rebuild the hash
    pol_payload = {
        "prover_address": proof["prover_address"],
        "b_i": proof["b_i"],
        "signatures": proof["signatures"],
        "distances": proof["distances"],
        "coords": proof["coords"],
        "x": proof["x"],
        "y": proof["y"]
    }
    
    pol_json = json.dumps(pol_payload)
    message = encode_defunct(text=pol_json)
    
    try:
        # ecrecover the Ethereum public address attached to the cryptographic payload
        recovered_address = w3.eth.account.recover_message(message, signature=proof["prover_signature"])
    except Exception as e:
        print(f"[REJECTED: Invalid Signature Format] {e}")
        return
        
    # Standard identity check: ensure the signature key explicitly matches the user that claimed it explicitly.
    if recovered_address.lower() != proof["prover_address"].lower():
        print(f"[REJECTED: Invalid Signature] Recovered {recovered_address}, expected {proof['prover_address']}")
        return
        
    print(f"[VALID] Prover Signature authenticated for {recovered_address}")
    
    # Geometric Consistency (Verification Triangles algorithm)
    # Extracts the specific coordinates mapped directly from the payload.
    coords = proof["coords"]
    dists = proof["distances"]
    
    # Needs absolute minimum of 4 points to process sub-combinations of length 3 recursively
    if len(coords) < 4:
        print("[REJECTED: Insufficient points for verification triangles (need >= 4)]")
        return
        
    if not verify_geometric_consistency(coords, dists):
        # Triggers if someone tried to cheat distance measurements artificially
        print("[REJECTED: Geometric Inconsistency]")
        return
        
    print("[VALID] Geometric Consistency passed.")
    print(f"\nFinal Calculated Position: X={proof['x']:.3f}m, Y={proof['y']:.3f}m")
    print("\n[VALID] Proof of Location verified successfully.")
    print("==========================")

if __name__ == "__main__":
    verify_proof()
