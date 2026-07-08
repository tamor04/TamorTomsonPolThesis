"""
Prover Node Logic for Decentralized Proof-of-Location (PoL) System

This script acts as the Prover's off-chain aggregator.
It connects to a Witness GoQuorum node, listens for distance claims bridging from UWB,
assembles the final Proof of Location: π = (b_i, σ_1, σ_2, σ_3, σ_4)
and emits 'pol_proof.json' for the independent verifier.
"""

import time
import json
import numpy as np
from scipy.optimize import least_squares
from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware
from eth_account import Account
from eth_account.messages import encode_defunct
import os
import math
from shapely.geometry import Point, MultiPoint
from experiment_logger import init_log, log_trial

# Update this IP to one of the Witness Node's Wi-Fi IP address
RPC_URL = "http://192.168.99.4:8545"
CONTRACT_ADDRESS = "0x1DAddD1cC2A230B426C7F7ef23c720084dF8411f"

ABI = json.loads('[{"inputs":[{"internalType":"address","name":"prover","type":"address"},{"internalType":"uint256","name":"t_roundB","type":"uint256"},{"internalType":"uint256","name":"t_replyB","type":"uint256"},{"internalType":"uint256","name":"dist_cm_x100","type":"uint256"}],"name":"recordDistanceClaim","outputs":[],"stateMutability":"nonpayable","type":"function"}]')

# UWB positions (in meters, 2D) 
ANCHOR_POSITIONS = np.array([[1.1, 1.35], [6.8, 6.75], [6.15, 0.9], [3.7, 4.1]]) #  [[1.30, 0.95], [1.30, 0.0], [0.0, 0.0], [0.0, 0.95]]

# Define the allowed zone as a polygon using the witness positions
ALLOWED_ZONE = MultiPoint(ANCHOR_POSITIONS).convex_hull

# Ground truth for the current test point (set via command-line or config)
GROUND_TRUTH = None  # Set to (x, y) tuple when running experiments
TEST_POINT_LABEL = "unknown"

init_log()

# Verification parameters 
REQUIRED_WITNESSES = 3       # Number of unique witness claims needed for a valid proof
CLAIM_WINDOW_BLOCKS = 20     # Scan this many recent blocks for claims
CLAIM_WINDOW_SECONDS = 60    # Also expire claims older than this many seconds
R_MAX = 20.0                 # Maximum valid distance in meters

# State
detected_anchors = {}        # Maps witness address -> anchor index (0-3)
collected_claims = {}        # Maps witness address -> {idx, coords, dist, sig, block, time}

prover_account = Account.create()

print(f"[Prover] Booting Decentralized Verifier...")
print(f"Generated new Prover Identity: {prover_account.address}")
print(f"Connecting to Witness GoQuorum Node at {RPC_URL}")
print(f"Verification: {REQUIRED_WITNESSES} unique claims within {CLAIM_WINDOW_BLOCKS} blocks / {CLAIM_WINDOW_SECONDS}s window")
w3 = Web3(Web3.HTTPProvider(RPC_URL))
w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)

if not w3.is_connected():
    print("Cannot connect to blockchain!")
    exit()

contract = w3.eth.contract(address=CONTRACT_ADDRESS, abi=ABI)

def trilaterate(coords, dists):
    def equations(guess):
        return [np.linalg.norm(guess - coords[i]) - dists[i] for i in range(len(coords))]
    return least_squares(equations, [0.65, 0.475]).x

def expire_old_claims(current_block_num):
    """Remove claims that are outside the time or block window."""
    now = time.time()
    expired = [
        idx for idx, claim in collected_claims.items()
        if (current_block_num - claim["block"] > CLAIM_WINDOW_BLOCKS)
        or (now - claim["time"] > CLAIM_WINDOW_SECONDS)
    ]
    for idx in expired:
        print(f"  [Expired] Anchor {idx+1} claim dropped (outside window)")
        del collected_claims[idx]

last_block = w3.eth.block_number
print(f"Synced. Listening for UWB records from Block #{last_block}...")
print("=" * 60)

while True:
    current_block = w3.eth.block_number
    if current_block > last_block:
        for i in range(last_block + 1, current_block + 1):
            block = w3.eth.get_block(i, full_transactions=True)
            for tx in block.transactions:
                if tx.to and tx.to.lower() == CONTRACT_ADDRESS.lower():
                    try:
                        # Decode the real distance from the transaction input data
                        decoded = contract.decode_function_input(tx.input)
                        _, params = decoded
                        dist_cm = params['dist_cm_x100'] / 100.0
                        dist_m = dist_cm / 100.0
                        
                        if dist_m < 0 or dist_m > R_MAX:
                            print(f"  [!] Claim rejected! Distance {dist_m:.2f}m exceeds R_max ({R_MAX}m).")
                            continue
                            
                        # Extract exact Anchor ID from the encoded prover address!
                        # e.g., 0x222222... -> '2' -> index 1
                        prover_addr = params['prover']
                        anchor_char = prover_addr.lower()[2]  # First character after 0x
                        try:
                            idx = int(anchor_char) - 1
                            if idx < 0 or idx > 3: continue
                        except ValueError:
                            continue
                            
                        witness = tx['from']
                        sig_str = f"(v:{tx.get('v')}, r:{w3.to_hex(tx.get('r'))[:8]}..., s:{w3.to_hex(tx.get('s'))[:8]}...)"
                        
                        # Store/overwrite claim for this PHYSICAL anchor index (latest always wins)
                        collected_claims[idx] = {
                            "idx": idx,
                            "coords": ANCHOR_POSITIONS[idx],
                            "dist": dist_m,
                            "sig": sig_str,
                            "witness_addr": witness,
                            "block": i,
                            "block_timestamp": block.timestamp,
                            "time": time.time()
                        }
                        print(f"  [Block #{i}] Anchor {idx+1} distance: {dist_m:.2f}m | Sig: {sig_str}")
                        
                    except Exception:
                        pass
            
            # After processing each block, expire old claims and check for proof
            expire_old_claims(i)
            
            if len(collected_claims) >= REQUIRED_WITNESSES:
                # We have hit the threshold! We can now generate the 'Proof Of Location' Structure (π).
                print(f"\n{'='*60}")
                print(f"  [!] {REQUIRED_WITNESSES} UNIQUE WITNESS CLAIMS COLLECTED — EXECUTING PROOF OF LOCATION")
                print(f"{'='*60}")
                
                # Sort claims by anchor index so they are always in consistent order (1, 2, 3, 4)
                sorted_claims = sorted(collected_claims.values(), key=lambda x: x["idx"])
                
                coords = [c["coords"] for c in sorted_claims]
                dists = [c["dist"] for c in sorted_claims]
                
                # Show per-anchor summary identifying which block stored each claim
                block_nums = [c["block"] for c in sorted_claims]
                min_block = min(block_nums)
                max_block = max(block_nums)
                
                for c in sorted_claims:
                    print(f"  Anchor {c['idx']+1}: {c['dist']:.2f}m (Block #{c['block']})")
                
                if min_block == max_block:
                    print(f"\n  All claims in same block (#{min_block})")
                else:
                    print(f"\n  Claims span blocks #{min_block} - #{max_block} ({max_block - min_block} block spread)")
                
                # Trilaterate position using the physical coordinates and captured distances
                xy = trilaterate(coords, dists)
                
                # Calculate metrics for logging
                residuals = [np.linalg.norm(xy - coords[i]) - dists[i] for i in range(len(coords))]
                rms_residual = np.sqrt(np.mean(np.array(residuals)**2))
                
                block_timestamps = [c["block_timestamp"] for c in sorted_claims]
                timestamp_spread = max(block_timestamps) - min(block_timestamps)
                
                # Zone containment check
                prover_point = Point(xy[0], xy[1])
                if not ALLOWED_ZONE.contains(prover_point):
                    print(f"  [REJECTED] Position ({xy[0]:.3f}, {xy[1]:.3f}) is OUTSIDE the allowed zone")
                    position_error = None
                    if GROUND_TRUTH:
                        position_error = math.sqrt((xy[0] - GROUND_TRUTH[0])**2 + (xy[1] - GROUND_TRUTH[1])**2)
                    log_trial({
                        "trial_id": os.urandom(16).hex(),
                        "test_point_label": TEST_POINT_LABEL,
                        "ground_truth_x": GROUND_TRUTH[0] if GROUND_TRUTH else "",
                        "ground_truth_y": GROUND_TRUTH[1] if GROUND_TRUTH else "",
                        "estimated_x": f"{xy[0]:.4f}",
                        "estimated_y": f"{xy[1]:.4f}",
                        "position_error_m": f"{position_error:.4f}" if position_error else "",
                        "num_witnesses": len(sorted_claims),
                        "quorum_met": len(sorted_claims) >= REQUIRED_WITNESSES,
                        "accepted": False,
                        "rms_residual": f"{rms_residual:.4f}",
                        "inside_zone": False,
                        "timestamp_spread_s": f"{timestamp_spread:.2f}",
                        "proof_latency_s": "",
                        "rejection_reason": "outside_zone"
                    })
                    collected_claims.clear()
                    continue
                
                RMS_THRESHOLD = 0.5  # meters — tune this for your environment

                if rms_residual > RMS_THRESHOLD:
                    print(f"  [REJECTED] RMS residual {rms_residual:.3f}m exceeds threshold {RMS_THRESHOLD}m")
                    position_error = None
                    if GROUND_TRUTH:
                        position_error = math.sqrt((xy[0] - GROUND_TRUTH[0])**2 + (xy[1] - GROUND_TRUTH[1])**2)
                    log_trial({
                        "trial_id": os.urandom(16).hex(),
                        "test_point_label": TEST_POINT_LABEL,
                        "ground_truth_x": GROUND_TRUTH[0] if GROUND_TRUTH else "",
                        "ground_truth_y": GROUND_TRUTH[1] if GROUND_TRUTH else "",
                        "estimated_x": f"{xy[0]:.4f}",
                        "estimated_y": f"{xy[1]:.4f}",
                        "position_error_m": f"{position_error:.4f}" if position_error else "",
                        "num_witnesses": len(sorted_claims),
                        "quorum_met": len(sorted_claims) >= REQUIRED_WITNESSES,
                        "accepted": False,
                        "rms_residual": f"{rms_residual:.4f}",
                        "inside_zone": True,
                        "timestamp_spread_s": "",
                        "proof_latency_s": "",
                        "rejection_reason": "rms_exceeded"
                    })
                    collected_claims.clear()
                    continue
                
                MAX_TIMESTAMP_SPREAD = 30  # seconds — tune per environment

                if timestamp_spread > MAX_TIMESTAMP_SPREAD:
                    print(f"  [REJECTED] Witness timestamp spread {timestamp_spread}s exceeds {MAX_TIMESTAMP_SPREAD}s limit")
                    position_error = None
                    if GROUND_TRUTH:
                        position_error = math.sqrt((xy[0] - GROUND_TRUTH[0])**2 + (xy[1] - GROUND_TRUTH[1])**2)
                    log_trial({
                        "trial_id": os.urandom(16).hex(),
                        "test_point_label": TEST_POINT_LABEL,
                        "ground_truth_x": GROUND_TRUTH[0] if GROUND_TRUTH else "",
                        "ground_truth_y": GROUND_TRUTH[1] if GROUND_TRUTH else "",
                        "estimated_x": f"{xy[0]:.4f}",
                        "estimated_y": f"{xy[1]:.4f}",
                        "position_error_m": f"{position_error:.4f}" if position_error else "",
                        "num_witnesses": len(sorted_claims),
                        "quorum_met": len(sorted_claims) >= REQUIRED_WITNESSES,
                        "accepted": False,
                        "rms_residual": f"{rms_residual:.4f}",
                        "inside_zone": True,
                        "timestamp_spread_s": f"{timestamp_spread:.2f}",
                        "proof_latency_s": "",
                        "rejection_reason": "timestamp_spread"
                    })
                    collected_claims.clear()
                    continue
                
                # Build proof output tying together the latest bounding block and signatures
                sigs = [c["sig"] for c in sorted_claims]
                latest_block_hash = w3.to_hex(w3.eth.get_block(max_block).hash)
                
                pol_payload = {
                    "prover_address": prover_account.address,
                    "proof_nonce": os.urandom(16).hex(),          # Unique session ID
                    "claimed_timestamp": time.time(),             # Prover's wall-clock claim
                    "b_i": latest_block_hash,                     # Component 1 of π
                    "signatures": sigs,                           # Component 2 of π  (σ sub-array)
                    "witness_ids": [c["witness_addr"] for c in sorted_claims],
                    "witness_timestamps": [c["block_timestamp"] for c in sorted_claims],
                    "distances": [float(d) for d in dists],
                    "coords": [c.tolist() for c in coords],
                    "x": xy[0],                                   # Generated spatial estimation X
                    "y": xy[1],                                   # Generated spatial estimation Y
                    "rms_residual": float(rms_residual),
                    "witness_timestamp_spread_s": float(timestamp_spread)
                }
                
                # Prover independently signs the compiled payload to authenticate they initiated the capture
                pol_json = json.dumps(pol_payload)
                message = encode_defunct(text=pol_json)
                signed_message = w3.eth.account.sign_message(message, private_key=prover_account.key)
                
                # Attach prover signature to final exported proof
                full_proof = pol_payload.copy()
                full_proof["prover_signature"] = signed_message.signature.hex()
                
                # Serialize to disk so that local third-party Verifier scripts can pick it up
                with open("pol_proof.json", "w") as f:
                    json.dump(full_proof, f, indent=4)
                
                # Print the final resulting Structure natively into the Terminal
                print(f"\n  PROOF OF LOCATION: π = (b_i, σ_1, σ_2, σ_3, σ_4)")
                print(f"    b_i (Latest Block Hash): {latest_block_hash}")
                for j, s in enumerate(sigs):
                    print(f"    σ_{j+1}: {s}")
                
                print(f"\n    Prover Signature: {signed_message.signature.hex()}")
                
                print(f"\n   PROVER VERIFIED AT: X={xy[0]*100:.1f}cm | Y={xy[1]*100:.1f}cm")
                print(f"     ({xy[0]:.3f}m, {xy[1]:.3f}m)")
                print("=" * 60 + "\n")
                
                position_error = None
                if GROUND_TRUTH:
                    position_error = math.sqrt((xy[0] - GROUND_TRUTH[0])**2 + (xy[1] - GROUND_TRUTH[1])**2)
                
                proof_latency_s = time.time() - min(c["time"] for c in sorted_claims)
                
                log_trial({
                    "trial_id": pol_payload.get("proof_nonce", ""),
                    "test_point_label": TEST_POINT_LABEL,
                    "ground_truth_x": GROUND_TRUTH[0] if GROUND_TRUTH else "",
                    "ground_truth_y": GROUND_TRUTH[1] if GROUND_TRUTH else "",
                    "estimated_x": f"{xy[0]:.4f}",
                    "estimated_y": f"{xy[1]:.4f}",
                    "position_error_m": f"{position_error:.4f}" if position_error else "",
                    "num_witnesses": len(sorted_claims),
                    "quorum_met": len(sorted_claims) >= REQUIRED_WITNESSES,
                    "accepted": True,
                    "rms_residual": f"{rms_residual:.4f}",
                    "inside_zone": ALLOWED_ZONE.contains(prover_point),
                    "timestamp_spread_s": f"{timestamp_spread:.2f}",
                    "proof_latency_s": f"{proof_latency_s:.3f}",
                    "rejection_reason": ""
                })
                
                # Clear claims for next proof round to prevent infinite repetitive firing
                collected_claims.clear()
        
        last_block = current_block
    time.sleep(2)