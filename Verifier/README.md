# Proof-of-Location Verifier

This directory contains offline Python verification tooling
(`verifier_script.py`) that checks the prover's assembly signature and supplied
geometric, residual, timestamp-spread, and minimum-count predicates without a
live connection to GoQuorum or the `bat0` mesh.

The current proof format does not carry reusable witness signatures or
transaction-inclusion evidence. The verifier therefore does not authenticate a
registered witness quorum or independently establish ledger inclusion.

## Setup & Deployment Guide

### Prerequisites
1. **Hardware:** Any standard PC, server, or laptop.
2. **Environment:** Python 3.x installed.

### Required Libraries
The Verifier logic requires Web3 modules to interact with GoQuorum over RPC, along with mathematical libraries to run the Verification Triangles for geometric consistency:
```bash
pip install web3 numpy scipy
```

### Execution

Run this to constantly receive the location proofs from the prover (add the Prover IP address instead of the X'es):

```bash
while ($true) {
    try {
        Invoke-WebRequest -Uri "http://XXX.XXX.XXX.XXX:8000/pol_proof.json" -OutFile "pol_proof.json" -UseBasicParsing | Out-Null
        echo "Downloaded latest pol_proof.json"
        
        # Optional: Verify the proof mathematically
        python Verifier\verifier_script.py
    } catch {
        echo "Failed to fetch proof. Retrying..."
    }
    Start-Sleep -Seconds 5
}
```

Run the Python script to confirm if the presented location proof is possible
```bash
python verifier_script.py
```
