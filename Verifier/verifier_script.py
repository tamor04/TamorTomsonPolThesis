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
from shapely.geometry import Point, Polygon, MultiPoint
from web3.auto import w3
from eth_account.messages import encode_defunct

# UWB positions (in meters, 2D) 
ANCHOR_POSITIONS = [[1.1, 1.35], [6.8, 6.75], [6.15, 0.9], [3.7, 4.1]]
GLOBAL_ALLOWED_ZONE = MultiPoint(ANCHOR_POSITIONS).convex_hull

def trilaterate(coords, dists):
    """Basic trilateration using least squares."""
    def equations(guess):
        return [np.linalg.norm(guess - np.array(coords[i])) - dists[i] for i in range(len(coords))]
    return least_squares(equations, [0.65, 0.475]).x

def verify_geometric_consistency(coords, position):
    """
    Verification Triangles
    Tests whether the single estimated position lies geometrically inside
    at least one triangle formed by a triple of witness coordinates.
    Returns True if at least one such triangle contains (or touches) the
    point; False otherwise.
    """
    prover_point = Point(position[0], position[1])
    n = len(coords)
    triangles_containing = 0
    total_triangles = 0

    for subset in itertools.combinations(range(n), 3):
        i, j, k = subset
        triangle = Polygon([coords[i], coords[j], coords[k]])
        total_triangles += 1

        # 'intersects' covers both strict containment and the boundary case,
        # matching the closed-triangle membership used in the original paper.
        if triangle.intersects(prover_point):
            triangles_containing += 1
            print(f"  Triangle (w{i+1}, w{j+1}, w{k+1}): contains position")
        else:
            print(f"  Triangle (w{i+1}, w{j+1}, w{k+1}): does NOT contain position")

    print(f"  {triangles_containing} of {total_triangles} verification triangles contain the estimated position")
    return triangles_containing > 0

def verify_proof(filepath="pol_proof.json"):
    try:
        # Load the assembled PoL JSON dumped by the prover aggregator
        with open(filepath, "r") as f:
            proof = json.load(f)
    except FileNotFoundError:
        # Fallback if running from the project root
        try:
            with open("pol_proof.json", "r") as f:
                proof = json.load(f)
        except FileNotFoundError:
            print("[REJECTED: No Proof Found]")
            return

    print("=== START VERIFICATION ===")
    
    # Recover and Verify Prover Signature
    # We must format the dictionary exactly as it was stringified on the Prover to rebuild the hash
    pol_payload = {
        "prover_address": proof["prover_address"],
        "proof_nonce": proof["proof_nonce"],
        "claimed_timestamp": proof["claimed_timestamp"],
        "b_i": proof["b_i"],
        "signatures": proof["signatures"],
        "witness_ids": proof["witness_ids"],
        "witness_timestamps": proof["witness_timestamps"],
        "distances": proof["distances"],
        "coords": proof["coords"],
        "x": proof["x"],
        "y": proof["y"],
        "rms_residual": proof["rms_residual"],
        "witness_timestamp_spread_s": proof["witness_timestamp_spread_s"]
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
    if len(coords) < 3:
        print("[REJECTED: Insufficient witness attestations (need >= 3)]")
        return
        
    position = [proof["x"], proof["y"]]
    if not verify_geometric_consistency(coords, position):
        print("[REJECTED: Geometric Inconsistency — position not in any verification triangle]")
        return
        
    # Zone check
    prover_point = Point(proof["x"], proof["y"])
    if not GLOBAL_ALLOWED_ZONE.contains(prover_point):
        print("[REJECTED: Position Outside Allowed Zone]")
        return

    # RMS residual check
    residuals = [np.linalg.norm(np.array([proof["x"], proof["y"]]) - np.array(proof["coords"][i])) - proof["distances"][i]
                 for i in range(len(proof["coords"]))]
    rms_residual = np.sqrt(np.mean(np.array(residuals)**2))
    # Post-hoc candidate reported in the CBI/EDOC 2026 evaluation. This value
    # was selected and evaluated on the same campaign and is not a held-out
    # deployment threshold.
    RMS_THRESHOLD = 0.5
    if rms_residual > RMS_THRESHOLD:
        print(f"[REJECTED: RMS Residual {rms_residual:.3f}m exceeds threshold {RMS_THRESHOLD}m]")
        return

    print(f"[VALID] RMS residual: {rms_residual:.3f}m")

    # Timestamp spread validation
    if "witness_timestamps" in proof and len(proof["witness_timestamps"]) >= 2:
        ts_spread = max(proof["witness_timestamps"]) - min(proof["witness_timestamps"])
        MAX_SPREAD = 30  # seconds
        if ts_spread > MAX_SPREAD:
            print(f"[REJECTED: Witness Timestamp Spread {ts_spread}s exceeds {MAX_SPREAD}s]")
            return
        print(f"[VALID] Witness timestamp spread: {ts_spread}s")

    print("[VALID] Geometric Consistency passed.")
    print(f"\nFinal Calculated Position: X={proof['x']:.3f}m, Y={proof['y']:.3f}m")
    print("\n[VALID] Proof of Location verified successfully.")
    print("==========================")

if __name__ == "__main__":
    verify_proof()
