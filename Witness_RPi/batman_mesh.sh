#!/bin/bash
# Script to automate setting up batman-adv on Raspberry Pi 4
# This script establishes the physical Cw (Witness-to-Witness) mesh network channel
#
# Run as root: sudo ./batman_mesh.sh [NODE_IP]
# Example: sudo ./batman_mesh.sh 10.0.0.1

if [ "$EUID" -ne 0 ]
  then echo "Please run as root (using sudo)"
  exit
fi

if [ -z "$1" ]
  then echo "Usage: ./batman_mesh.sh [NODE_IP_ADDRESS]"
  echo "Example: ./batman_mesh.sh 10.0.0.1"
  exit
fi

NODE_IP=$1

echo "Configuring BATMAN-adv mesh with IP $NODE_IP..."

# Stop networking services
systemctl stop NetworkManager

ip link set wlan0 down

# Configure wlan0 for Independent Basic Service Set (IBSS) (ad-hoc mode)
iw wlan0 set type ibss

ip link set wlan0 up

# Join the ad-hoc network directly
iw wlan0 ibss join rpi-mesh-uwb 2432

# Load the B.A.T.M.A.N. kernel module
modprobe batman-adv

# Attach the wlan0 hardware interface as the transport for batman routing
batctl if add wlan0

# Bring the virtual bat0 routing interface up online
ip link set up dev bat0

# Assign the static IP to bat0
# This creates the 10.0.0.X local blockchain consensus subnet
ip addr add $NODE_IP/24 dev bat0

echo "BATMAN-adv mesh interface (bat0) mapped to $NODE_IP."
echo "Use 'sudo batctl n' to see neighbors."