"""
Automated Contract Deployment Script for Proof of Location
Compiles and deploys the 'ProofOfLocation.sol' solidity smart contract onto the running GoQuorum Network.
"""

import json
import sys
import os
from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

# --- CONFIGURATION ---
# Connect to one of the GoQuorum nodes
RPC_URL = "http://XXX.XXX:8545" # RPi's address

print(f"Connecting to GoQuorum Node at {RPC_URL}.")
w3 = Web3(Web3.HTTPProvider(RPC_URL))
w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)

if not w3.is_connected():
    print("Cannot connect to blockchain! Is the RPC URL correct and GoQuorum running?")
    sys.exit(1)

# Ensure py-solc-x is installed for compilation
try:
    import solcx
except ImportError:
    print("py-solc-x is not installed. Please run: pip install py-solc-x")
    sys.exit(1)

# Install Solidity compiler
print("Installing/Verifying Solidity compiler (0.8.0)...")
try:
    solcx.install_solc('0.8.0')
except Exception as e:
    print(f"Failed to install solc: {e}")
    print("Make sure you have an internet connection.")
    sys.exit(1)

# Read contract source code
contract_path = os.path.join(os.path.dirname(__file__), "..", "src", "contracts", "ProofOfLocation.sol")
if not os.path.exists(contract_path):
    print(f"Contract file not found at: {contract_path}")
    sys.exit(1)

with open(contract_path, "r") as f:
    contract_source = f.read()

# Compile the contract
print("Compiling contract...")
compiled_sol = solcx.compile_source(
    contract_source,
    output_values=["abi", "bin"],
    solc_version="0.8.0"
)

# Extract ABI and Bytecode
contract_id, contract_interface = compiled_sol.popitem()
abi = contract_interface['abi']
bytecode = contract_interface['bin']

# Deploy the contract
print("Deploying contract...")
# We use the coinbase account (the first unlocked account on the IBFT node)
w3.eth.default_account = w3.eth.accounts[0]

ProofOfLocation = w3.eth.contract(abi=abi, bytecode=bytecode)

# Submit the transaction that deploys the contract
tx_hash = ProofOfLocation.constructor().transact()

# Wait for the transaction to be mined
print(f"Transaction Hash: {w3.to_hex(tx_hash)}")
print("Waiting for transaction to be mined...")
tx_receipt = w3.eth.wait_for_transaction_receipt(tx_hash)

contract_address = tx_receipt.contractAddress
print("\n" + "="*50)
print("Contract Deployed Successfully!")
print(f"New Contract Address: {contract_address}")
print("="*50)

print(f"\nDon't forget to update the CONTRACT_ADDRESS variable in:")
print("- py_script/witness/anchor_blockchain.py")
print("- py_script/prover_node.py")
print(f"With this new address: {contract_address}")
