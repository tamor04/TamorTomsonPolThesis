# Prover ESP32 Firmware

This directory contains the C++ codebase (`main_tag.cpp` / `.ino`) that is used by the prover's ESP32.

*Note: In VSCode, the ESP32 files give an exception. This is because I used Arduino IDE to flash the ESPs and in that app the files work perfectly.*

## Setup & Deployment Guide

### Required Libraries
You must install the following via the Arduino Library Manager:

A compatible `DWM3000` library (Ensure SPI and DWM3000 registers match the defined macros in `main_tag.cpp`).

### Flashing the Device
1. Connect the prover ESP32 via USB.
2. Open `main_tag.ino` in Arduino IDE.
3. Select the correct COM Port and Board.
4. Click Upload.

Once flashed, connect each ESP32 via USB directly to the Raspberry Pi.

During ranging, the prover commits to its nonce together with the witness
challenge and block reference. It returns the reference in the fourth report
frame so the witness can verify that the response belongs to the current poll.
