# Witness ESP32 Firmware

This folder contains the C++ codebase (`main_anchor.cpp` / `.ino`), that is used by the witness ESP32 devices. Each ESP32 has its own folder that contains the .ino file that has to be flashed to it. The base code for these files is from Circuit Digest's indoor tracker repository that is linked in the main `README.md` file. The main function of the files is to constantly poll the Prover for distance measuring and the data received is then sent to the Witness RPi. 

*Note: In VSCode, the ESP32 files give an exception. This is because I used Arduino IDE to flash the ESPs and in that app the files work perfectly.*

## Setup & Deployment Guide

### Required Libraries
Install the following via the Arduino Library Manager:

- `ArduinoJson` (v6.x+)
- A compatible `DWM3000` library (Ensure SPI and DWM3000 registers match the defined macros in the respective `main_anchor.ino` file).

### Flashing the Devices
1. Connect the ESP32 of the first Witness via USB and open `Witness_1/main_anchor.ino`.
2. Select the COM Port and click **Upload**.
3. Repeat this process for other three witnesses, using their respective numbered `.ino` files.

Once flashed, connect each ESP32 via USB directly to its assigned Raspberry Pi. The RPi will read the UWB timings over Serial.

The witness poll carries a fresh challenge and current block reference. The
witness accepts the fourth report frame only when the prover returns the same
reference and opens a commitment bound to the nonce, challenge, and reference.
