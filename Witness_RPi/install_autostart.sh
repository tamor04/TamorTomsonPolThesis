#!/bin/bash
# Script to configure the Raspberry Pi to start the bat0 mesh and GoQuorum Docker stack automatically on boot.
# This establishes the baseline continuous operability required so the nodes act as true decentralized infrastructure.

# Run as root: sudo ./install_autostart.sh [NODE_IP]
# Example: sudo ./install_autostart.sh 10.0.0.1

if [ "$EUID" -ne 0 ]
  then echo "Please run as root (using sudo)"
  exit
fi

if [ -z "$1" ]
  then echo "Usage: ./install_autostart.sh [NODE_IP_ADDRESS]"
  echo "Example: ./install_autostart.sh 10.0.0.1"
  exit
fi

NODE_IP=$1
DIR=$(pwd)

echo "Creating systemd service for UWB Mesh with IP $NODE_IP."

cat <<EOF > /etc/systemd/system/uwb-mesh.service
[Unit]
Description=UWB BATMAN Mesh and Discovery Service
After=network.target

[Service]
Type=simple
# First, run the bash script to configure the physical Cw channel (wlan0 to bat0 mesh interface)
ExecStartPre=/bin/bash $DIR/batman_mesh.sh $NODE_IP
# Then run docker compose up (brings up GoQuorum node + relay securely linked to the mesh)
ExecStart=/usr/bin/docker compose -f $DIR/docker-compose.yml up
ExecStop=/usr/bin/docker compose -f $DIR/docker-compose.yml down
WorkingDirectory=$DIR
StandardOutput=journal
StandardError=journal
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable uwb-mesh.service

echo "BATMAN mesh network and GoQuorum Docker stack will now start automatically whenever the Raspberry Pi boots."
echo "To view the output logs later, run: sudo journalctl -u uwb-mesh.service -f"
