# Decentralized Proof-of-Location (PoL) prototype

An exploratory physical Proof-of-Location prototype integrating UWB ranging,
an isolated mesh, multilateration, and a Byzantine-fault-tolerant (IBFT)
ledger.

Physical Layer: Uses ESP32s paired with Decawave DWM3000 UWB transceivers. 

Network Layer: Constructs an isolated, fully decentralized Layer-2 B.A.T.M.A.N.-adv (`bat0`) Ad-Hoc mesh network acting independently of generic internet structures.

Consensus/Ledger Layer: A 4-node private Ethereum variant (GoQuorum using
Istanbul BFT) commits UWB Double-Sided Two-Way Ranging (DS-TWR) intervals into
`ProofOfLocation.sol`, providing an ordered and finalized claim log under the
IBFT assumptions.

## Security scope

The evaluation used four administratively configured physical witnesses and
known coordinates on an isolated mesh. The current contract records transaction
senders but does not enforce a persistent allowlist that binds authorized
witness keys to physical coordinates. The IBFT one-fault guarantee therefore
applies to validator consensus and finality, not to application-level witness
admission. The exported proof also lacks reusable witness signatures and
transaction-inclusion evidence for ledger-independent verification. These are
prototype limitations, not evaluated security guarantees.

## Block-reference exchange binding

The released firmware binds the prover commitment to the prover nonce, witness
challenge, and 66-byte block reference. The prover returns that reference in the
fourth UWB report frame; the witness verifies it against the value sent in its
poll, and the bridge rejects missing, zero, malformed, or older-than-previous
references. This completes the return-path binding after the reported CBI/EDOC
campaign. The published campaign data demonstrate bridge-side rejection of a
ten-block-old injected reference and do not record the internal returned frame.

## Project Structure Overview
The codebase is split into 5 folders depending on the target role inside the Proof-of-Location ecosystem:

- `Prover_ESP`: The mobile target being tracked. Handles UWB response generation and cryptographic hashing.
- `Prover_RPi`: The observer daemon for the physical target. Pulls fully finalized blockchain artifacts over dedicated Ethernet tunnels.
- `Witness_ESP`: The static infrastructure nodes. Handles collision-avoided Time Division Multiple Access Interval measurements.
- `Witness_RPi`: The mesh/blockchain spine running GoQuorum nodes over Docker mappings and directly bridging ESP32 hardware physics equations via Python into the Smart Contract state using Web3.py.
- `Verifier`: Disconnected Python telemetry to mathematically validate the physical limitations independently of nodes.

*(See the `README.md` files located in each of these sub-directories for deeper conceptual architecture).*

## Experimental artifact

The trial-level data and standard-library reproduction scripts for the 340-trial
CBI/EDOC 2026 evaluation are documented in
[`experiments/README.md`](experiments/README.md). The artifact includes the
source workbook, a normalized CSV, prototype-output snapshots, descriptive
statistics, Wilson intervals, and integrity checksums.

## Quick Start

### Hardware Requirements

| Component | Quantity |
|-----------|----------|
| **Qorvo DWM3000 UWB Module** | 5 |
| **ESP32-WROOM Development Board** | 5 |
| **Raspberry Pi 4** | 5 |

Additionally cables and wires are needed to connect the devices between each other.

### Pin Connections

Each ESP32-DWM3000 pair uses the following SPI connections:

| DWM3000 Pin | ESP32 Pin | Function |
|-------------|-----------|----------|
| VCC | 3.3V | **Power Supply (3.3V ONLY)** |
| GND | GND | Ground |
| SCK | GPIO18 | SPI Clock |
| MOSI | GPIO23 | SPI Data (ESP32 → DWM3000) |
| MISO | GPIO19 | SPI Data (DWM3000 → ESP32) |
| CS | GPIO4 | SPI Chip Select |
| RST | GPIO27 | Hardware Reset |
| IRQ | GPIO34 | Interrupt (optional) |

**Warning**: The DWM3000 operates at 3.3V only. Higher voltages will damage the module!

### Hardware Assembly
1. Connect each DWM3000 module to an ESP32 using the pin mapping above
2. Ensure all connections are secure and power is 3.3V
3. Connect Raspberry Pis and ESP32 using an USB cable

### Room Setup

Position the four witnesses at known coordinates and update the `ANCHOR_POSITIONS` array `in Prover_RPi\prover_node.py` script to match the room layout.

## Credits

This project is licensed under the GPLv3. ESP32 scripts are forked from the open-source code from Dharagesh Warans's project [Real-Time Indoor Position Tracking](https://github.com/Circuit-Digest/ESP32-DWM3000-UWB-Indoor-RTLS-Tracker).
