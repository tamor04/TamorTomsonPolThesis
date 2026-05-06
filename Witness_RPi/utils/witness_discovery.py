import socket
import threading
import time
import json
import serial
import sys
import argparse

"""
Witness Discovery Utility
-------------------------
This tool serves as an optional debugging mechanism to broadcast and discover 
connected UWB witnesses over the internal batman-adv mesh network independently 
of the heavier GoQuorum consensus layer. It reads pure physical hardware states 
via Serial and blindly multicasts UDP packets across the mesh.
"""

# Mesh settings
BROADCAST_PORT = 5005
BROADCAST_IP = '10.0.0.255' # Subnet broadcast address for the 10.0.0.X bat0 network

def listen_for_witnesses(host_ip):
    """
    Listens for UDP broadcasts from other anchors on the BATMAN mesh.
    Operates the receiver socket bounding to the blanket port.
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(('', BROADCAST_PORT))
    
    print(f"[*] Listening for other witnesses on port {BROADCAST_PORT}...")
    
    while True:
        data, addr = sock.recvfrom(1024)
        sender_ip = addr[0]
        
        # Don't print our own broadcasts
        if sender_ip == host_ip:
            continue
            
        try:
            msg = json.loads(data.decode('utf-8'))
            anchor_id = msg.get("anchor_id", "Unknown")
            uwb_data = msg.get("uwb_data", None)
            
            output = f"[Witness Discovered] I hear IP: {sender_ip} (Anchor {anchor_id})"
            if uwb_data:
                output += f" | UWB Info: {uwb_data}"
            print(output)
        except json.JSONDecodeError:
            pass

def read_serial_and_broadcast(serial_port, baud_rate, my_ip, my_anchor_id):
    """
    Main loop that polls the local ESP32 hardware via Serial, collects the
    latest ranging JSON payloads, and pushes them out via UDP broadcast so 
    all other nodes can "see" this Witness.
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)

    try:
        # Initialize the hardware connection
        ser = serial.Serial(serial_port, baud_rate, timeout=1)
        print(f"[*] Connected to ESP32 on {serial_port} at {baud_rate} baud.")
    except Exception as e:
        print(f"[!] Could not open serial port {serial_port}: {e}")
        print("[!] Will broadcast heartbeat without UWB data.")
        ser = None
        
    while True:
        payload = {
            "type": "heartbeat",
            "ip": my_ip,
            "anchor_id": my_anchor_id
            # We omit uwb_data unless we explicitly just read a recent line from serial
        }
        
        if ser and ser.in_waiting > 0:
            try:
                line = ser.readline().decode('utf-8').strip()
                if line.startswith("{") and line.endswith("}"):
                    # Valid JSON from ESP32
                    uwb_json = json.loads(line)
                    payload["type"] = "uwb_data"
                    payload["uwb_data"] = uwb_json
                    
                    # Update our anchor ID to match the ESP32 if not set
                    if my_anchor_id == "Unknown" and "anchor_id" in uwb_json:
                        my_anchor_id = uwb_json["anchor_id"]
                        
                    payload["anchor_id"] = my_anchor_id
                    
                    print(f"[Local UWB Read] {uwb_json}")
            except Exception as e:
                pass
                
        # Send broadcast
        try:
            sock.sendto(json.dumps(payload).encode('utf-8'), (BROADCAST_IP, BROADCAST_PORT))
        except Exception as e:
            print(f"[!] Network error: {e}")
            
        time.sleep(2)  # Broadcast every 2 seconds

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Witness Discovery and UWB serial relayer for BATMAN-Adv mesh.")
    parser.add_argument("--ip", required=True, help="The static IP address of THIS node (e.g. 10.0.0.1)")
    parser.add_argument("--anchor_id", default="Unknown", help="The ID of this anchor (auto-detected if ESP32 connected)")
    parser.add_argument("--serial", default="/dev/ttyUSB0", help="Serial port for ESP32 (default: /dev/ttyUSB0)")
    parser.add_argument("--baud", type=int, default=115200, help="Baud rate (default: 115200)")
    
    args = parser.parse_args()

    # Start listener thread
    listener_thread = threading.Thread(target=listen_for_witnesses, args=(args.ip,))
    listener_thread.daemon = True
    listener_thread.start()

    # Start broadcaster / serial reader
    read_serial_and_broadcast(args.serial, args.baud, args.ip, args.anchor_id)
