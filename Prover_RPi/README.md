# Prover Raspberry Pi Utilities

This directory holds the `prover_node.py` script which operates on the prover Raspberry Pi and `experiment_logger.py` that helps with logging the work of the system.

## Setup & Deployment Guide

### Prerequisites
1. **Hardware:** A Raspberry Pi (or a standard PC/Laptop) physically tethered to the mesh via an Ethernet cable or Wi-Fi.
2. **Environment:** Ensure Python 3.x is installed.

### Installation
Move the `prover_node.py` and `experiment_logger.py` scripts to the prover RPi.
Install the required Python dependencies:
```bash
pip3 install numpy scipy web3 shapely
```

### Network Routing
*Note: I used an ethernet cable between the prover and witness 4 to create a connection between them, but other ways are possible aswell.*

Configure a static IPv4 route on the physical Ethernet (`eth0`) or Wi-Fi interface so the Prover Pi can communicate securely with the Witness node exposing the block data. For example, assigning `192.168.99.5` to track endpoint `192.168.99.4` (Witness 4). For this do this on the prover RPi:
```bash
sudo nmtui
# Go to Edit connection -> Wired Connection 1
# Set "IPv4" to be "Manual"
# Set the "Addresses" to 192.168.99.5/24
# Confirm changes
sudo nmcli connection up "Wired connection 1"
```
and this on the chosen witness RPi:
```bash
sudo nmtui
# Go to Edit connection -> Wired Connection 1
# Set "IPv4" to be "Manual"
# Set the "Addresses" to 192.168.99.4/24
# Confirm changes
sudo nmcli connection up "Wired connection 1"
```

### Execution
To start polling the blockchain state for newly confirmed location coordinates:
```bash
python3 prover_node.py
```