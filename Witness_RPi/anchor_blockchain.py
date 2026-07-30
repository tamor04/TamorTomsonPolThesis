"""
Witness Bridge Logic for Decentralized Proof-of-Location (PoL) System

This script bridges the physical UWB hardware layer with the digital blockchain consensus layer.
It runs on each Witness Raspberry Pi and captures UWB distance bounding payloads
from the ESP32, checks replay factors, and commits valid distance bounds
into GoQuorum.
"""

import json
import serial
import time
from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware
import argparse

# --- CONFIGURATION (Runs on Witness Pi) ---
SERIAL_PORT = '/dev/ttyACM0'  # Witness ESP32 port, has to be changed to /dev/ttyACM1 if the connection between ESP32 and RPi was lost at some point
RPC_URL = "http://127.0.0.1:8545" # Local GoQuorum node
CONTRACT_ADDRESS = "0xXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX" # Update with actual contract address after deployment

ABI = json.loads('[{"inputs":[{"internalType":"address","name":"prover","type":"address"},{"internalType":"uint256","name":"t_roundB","type":"uint256"},{"internalType":"uint256","name":"t_replyB","type":"uint256"},{"internalType":"uint256","name":"dist_cm_x100","type":"uint256"}],"name":"recordDistanceClaim","outputs":[],"stateMutability":"nonpayable","type":"function"}]')

parser = argparse.ArgumentParser()
parser.add_argument("--inject-delay-ms", type=int, default=0,
                    help="Artificial delay (ms) before submitting claims to blockchain")
parser.add_argument("--reporting-deadline-ms", type=int, default=0,
                    help="Maximum time allowed for witness report submission")
parser.add_argument("--stale-timestamp", action="store_true",
                    help="Send a block hash from 10 blocks ago instead of latest")
parser.add_argument("--corrupt-range-offset", type=float, default=0.0,
                    help="Add this offset (cm) to reported range before submission")
args = parser.parse_args()

metrics = {
    "serial_reads": 0,
    "valid_json": 0,
    "claims_submitted": 0,
    "tx_failures": 0,
    "replay_rejections": 0,
    "range_rejections": 0,
}

print(f"[Witness] Connecting to Local GoQuorum node at {RPC_URL}")
w3 = Web3(Web3.HTTPProvider(RPC_URL))
w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)

if not w3.is_connected():
    print("Cannot connect to blockchain! Is GoQuorum running?")
    exit()

my_account = w3.eth.account.create()
w3.eth.default_account = my_account.address
print(f"I am Witness: {my_account.address}")
ProofOfLocation = w3.eth.contract(address=CONTRACT_ADDRESS, abi=ABI)

try:
    ser = serial.Serial(SERIAL_PORT, 115200, timeout=1)
    print(f"Listening to Witness ESP32 on {SERIAL_PORT}")
except Exception as e:
    print(f"Failed to open serial port: {e}")
    exit()

last_hash_send = 0
last_metric_print = time.time()
while True:
    try:
        # Constantly feed the latest block hash down to the Witness ESP32
        # so it has it in memory to give to the Prover over UWB when asked
        now = time.time()
        if now - last_hash_send > 1.0:
            try:
                if args.stale_timestamp:
                    latest_block = w3.eth.get_block(w3.eth.block_number - 10)
                else:
                    latest_block = w3.eth.get_block('latest')
                block_hash = w3.to_hex(latest_block.hash)
                ser.write((f'{{"cmd":"set_hash", "hash":"{block_hash}"}}\n').encode('utf-8'))
                print(f"--> Injected current hash: {block_hash}") # Added to see the serial injection
                last_hash_send = now
            except Exception:
                pass
                
        if now - last_metric_print > 10.0:
            print(f"\n--- [Witness Metrics] ---")
            for k, v in metrics.items():
                print(f"  {k}: {v}")
            print(f"-------------------------\n")
            last_metric_print = now

        if ser.in_waiting > 0:
            line = ser.readline().decode('utf-8', errors='ignore').strip()
            if not line: continue
            metrics["serial_reads"] += 1
            print(f"\n[Raw ESP32 UWB Data] {line}")
            
            try:
                data = json.loads(line)
                metrics["valid_json"] += 1
                raw_t_roundB = int(data.get("t_roundB", 0))
                raw_t_replyB = int(data.get("t_replyB", 0))
                local_ts_ms = int(data.get("local_ts_ms", 0))
                
                # Encode the real anchor_id directly into the dummy Prover address
                # This ensures prover_node.py ALWAYS matches data to the correct physical location
                anchor_id = int(data.get("anchor_id", 1))
                demo_prover_address = f"0x{str(anchor_id)*40}"
                
                # Prevent Wi-Fi mesh flooding, allow only push 1 transaction every 3 seconds
                if not hasattr(ser, "last_tx_time"): ser.last_tx_time = 0
                if now - ser.last_tx_time < 3.0:
                    continue
                ser.last_tx_time = now
                
                if raw_t_roundB > 0 and raw_t_replyB > 0:
                    # Read the DS-TWR distance computed by the Anchor ESP32
                    dist_cm = float(data.get("dist_cm", -1))
                    if dist_cm < 0:
                        # If distance is negative or missing, skip processing
                        print(f"No valid distance from ESP32, skipping.")
                        continue
                    dist_meters = dist_cm / 100.0  # Convert cm to meters for the max radius check
                    
                    R_MAX = 20.0  # Maximum theoretical range (e.g., room size or UWB effective range limit)
                    
                    # Validate that the bounding distance implies the prover is physically close enough
                    if dist_meters < 0 or dist_meters > R_MAX:
                        metrics["range_rejections"] += 1
                        print(f"Claim rejected! Distance {dist_meters:.2f}m exceeds R_max ({R_MAX}m).")
                        continue 
                        
                    # Verify the block reference returned through the prover's
                    # UWB report. Missing, zero, and malformed values fail closed.
                    prover_hash = data.get("prover_hash")
                    valid_hash_format = (
                        isinstance(prover_hash, str)
                        and len(prover_hash) == 66
                        and prover_hash.startswith("0x")
                        and all(c in "0123456789abcdefABCDEF" for c in prover_hash[2:])
                        and int(prover_hash[2:], 16) != 0
                    )
                    if not valid_hash_format:
                        metrics["replay_rejections"] += 1
                        print(f"Replay/freshness rejection: missing or malformed returned hash '{prover_hash}'")
                        continue

                    # Fetch both the current and immediately prior block hash, recognizing synchronization delays
                    current_block_hash = w3.to_hex(w3.eth.get_block('latest').hash)
                    prev_block_hash = w3.to_hex(w3.eth.get_block(w3.eth.block_number - 1).hash)

                    # Compare the returned hash with our known recent blocks.
                    if prover_hash.lower() not in (current_block_hash.lower(), prev_block_hash.lower()):
                        metrics["replay_rejections"] += 1
                        print(f"Replay/freshness rejection: UWB hash '{prover_hash}' is old or unknown")
                        continue
                    print("Returned UWB hash is bound to the current blockchain state.")
                        
                    print(f"--> Pushing UWB distance claim ({dist_meters:.2f}m) to GoQuorum")
                    
                    # Prepare the integer value of distance for Solidity
                    dist_cm_x100 = int((dist_meters + args.corrupt_range_offset / 100.0) * 10000)
                    
                    if args.inject_delay_ms > 0:
                        time.sleep(args.inject_delay_ms / 1000.0)
                    
                    # Query current nonce (transaction count) from the memory pool
                    nonce = w3.eth.get_transaction_count(my_account.address, 'pending')
                    
                    # Build and format the smart contract interaction
                    txn = ProofOfLocation.functions.recordDistanceClaim(
                        Web3.to_checksum_address(demo_prover_address),
                        raw_t_roundB, raw_t_replyB, dist_cm_x100
                    ).build_transaction({'chainId': 10, 'gas': 2000000, 'gasPrice': 0, 'nonce': nonce})
                    
                    # Cryptographically sign the transaction using the Witness RPi's private key
                    signed_txn = w3.eth.account.sign_transaction(txn, private_key=my_account.key)
                    print(f"--> Signature generated: v={signed_txn.v}, r={hex(signed_txn.r)}, s={hex(signed_txn.s)}")
                    
                    # Push the signed transaction out to the consensus network
                    tx_hash = w3.eth.send_raw_transaction(signed_txn.raw_transaction)
                    print(f"Claim secured on Ledger! TX Hash: {w3.to_hex(tx_hash)}")
                    
                    try:
                        # Enter a blocking wait to guarantee the block gets mined, ensuring finality
                        w3.eth.wait_for_transaction_receipt(tx_hash, timeout=10)
                        metrics["claims_submitted"] += 1
                    except Exception as wait_e:
                        metrics["tx_failures"] += 1
                        print(f"Warning: Transaction receipt timeout or error: {wait_e}")
                    
                    # Clear out buffer to prevent processing stale hardware inputs delayed by the transaction processing
                    ser.reset_input_buffer()
                else:
                    print(f"Warning: Ignored JSON because t_roundB ({raw_t_roundB}) or t_replyB ({raw_t_replyB}) were missing!")
                    
            except json.JSONDecodeError:
                pass
        else:
            time.sleep(0.01)
                
    except Exception as e:
        print(f"CRITICAL ERROR IN LOOP: {e}")
        time.sleep(1)
