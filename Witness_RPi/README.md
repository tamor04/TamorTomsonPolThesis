# Witness Raspberry Pi & GoQuorum Infrastructure

This directory includes all the files that have to be added to the four witness Raspberry Pis or are used to generate the mesh network and GoQuorum blockchain

## Setup & Deployment Guide

### Prerequisites
1. **Hardware:** 4x Raspberry Pi 4
3. **Docker:** Install [Docker Engine](https://docs.docker.com/engine/install/) and `docker-compose` on all nodes.

### Step 1: Blockchain Network Generation (Run Once on PC)
Generate the cryptographic keys for the 4 nodes by running the PowerShell script on your host machine:
```powershell
.\generate_quorum_network.ps1
```
This creates the `quorum_network/` folder containing the genesis blocks and Nodekeys.

### Step 2: Distribution to Raspberry Pis
Copy files `anchor_blockchain.py`, `batman_mesh.sh`, `docker_compose.yml`, `Dockerfile` and `install_autostart.sh` to each of the RPi's and add executable permissions to the .sh files. 
Also copy the correct node folder from the `quorum_network` folder to each of the Pis (`node1` to Pi 1, `node2` to Pi 2 etc.).

### Step 3: Python Environment & Libraries
On each Raspberry Pi, install the requirements for the Python serial bridge:
```bash
sudo apt update
sudo apt install python3-pip
pip3 install web3 pyserial py-solc-x
```

### Step 4: Infrastructure Initialization
Deploy the mesh network and systemd auto-start services on each Pi (assigning sequential IPs from `10.0.0.1` to `10.0.0.4`):
```bash
sudo ./install_autostart.sh 10.0.0.1  # For the first witness
```
*Note: Make sure the ESP32 Witness is plugged into the Pi's USB port (in my case `/dev/ttyACM0` or `/dev/ttyACM1`) so the Docker container can map to the serial interface.*

### Step 5: Deploy Smart Contract & Run Bridge
1. Once GoQuorum is running across the mesh, compile and deploy the `ProofOfLocation.sol` contract using `deploy_contract.py`.
2. Grab the deployed Contract Address (in a form "0x....") and add it to `anchor_blockchain.py` on line 19 (CONTACT_ADDRESS =).
3. Start the node's bridge script to push ESP32 hardware physics onto the blockchain:
```bash
python3 anchor_blockchain.py
```
The bridge fails closed when the block reference returned through the prover's
UWB report is missing, zero, malformed, or neither the latest nor immediately
previous local block hash.

*Note 1: After establishing the BATMAN network, rebooting the RPi's might cause them to go out of sync, in this case their dates have to be synchronized (for example with the* sudo date *command)*
*Note 2: From my experience, the ESP32s connected to RPi's (for both the witnessand the prover) might need to be restarted couple of times to be able to properly send data to each other. When doing this, the first ESP to be reset should be the one connected to the prover.*

## Monitoring the system

Here are couple of commands that can help with monitoring, what the witness RPis are doing:

```bash
sudo journalctl -u uwb-mesh.service -f # Shows the combined logs of the entire service
```
```bash
docker logs -f uwb-mesh-relay # Shows witnesses constantly pinging each other
```
```bash
sudo batctl if # Shows all devices that witness can see
```
```bash
docker logs -f quorum-node # For monitoring the block mining
```
