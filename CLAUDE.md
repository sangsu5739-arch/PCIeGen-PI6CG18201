# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Engineering control tool for the **PI6CG18201** 100 MHz HCSL Clock Generator (2 differential outputs). Communicates over I2C/SMBus at 100kHz via an FTDI FT4232H USB adapter using MPSSE mode.

## Running the Application

```bash
pip install -r requirements.txt
python main.py
```

Requires FTDI drivers (`ftd2xx` DLL on Windows) and physical FT4232H + PI6CG18201 hardware to use communication features. The GUI launches and operates without hardware connected.

## Architecture

Four-module layered architecture with PySide6 signals connecting layers:

```
MainWindow (main_window.py)
├── HardwareManager (hardware_manager.py)  — FTDI/I2C comms, emits signals upward
├── RegisterMap (register_map.py)          — 8-byte register model, emits register_changed / full_map_changed
└── ClockVisualizer (clock_visualizer.py)  — QPainter waveform widget, called via update_parameters()
```

**Data flow:**
- User input → `_on_control_changed()` → `RegisterMap.set_field()` → signals → table refresh + visualizer update
- Live mode ON → also triggers `HardwareManager.write_register()` → I2C TX to chip
- Hardware read → `HardwareManager.read_register()` → `RegisterMap.set_all_bytes()` → `_sync_controls_from_regmap()` syncs UI

## Key Files

| File | Role |
|------|------|
| [main.py](main.py) | Entry point; sets dark theme, HiDPI, launches `MainWindow` |
| [main_window.py](main_window.py) | All UI logic (~1300 lines); 4-panel layout (connection, controls, visualizer, register tables + I2C log) |
| [hardware_manager.py](hardware_manager.py) | Bit-bang I2C over FTDI MPSSE; SMBus block read/write; no auto-reconnect |
| [register_map.py](register_map.py) | `BitField` dataclass definitions per datasheet DS39996 Rev 6-2; 8 bytes total |
| [clock_visualizer.py](clock_visualizer.py) | Differential waveform rendering; slew rate affects edge width (slow=16px, fast=4px) |
| [_test_signal.py](_test_signal.py) | Dev utility to inspect and test `HardwareManager` signals |

## Register Map (PI6CG18201)

8 bytes (Byte 0–7). Key writable fields:
- **Byte 0:** `OE_Q0` [bit 1], `OE_Q1` [bit 2]
- **Byte 1:** `AMPLITUDE` [1:0] (0=0.6V … 3=0.9V), `SS_MODE` [4:3], `SS_SW_CTRL` [5]
- **Byte 2:** `SLEW_Q0` [bit 1], `SLEW_Q1` [bit 2]
- **Byte 3:** `REF_SLEW` [7:6], `REF_OE` [bit 4], `REF_PDSTATE` [bit 5]
- **Bytes 4–6:** Reserved / Device ID (read-only)
- **Byte 7:** `BYTE_COUNT` [4:0]

Slave address: `0x68` (SADR pin Low) or `0x6A` (SADR pin High).

## I2C Hardware Details

- Interface: FT4232H channel A or B, MPSSE mode
- Clock: ~100kHz (divider 299 from 60MHz MPSSE clock)
- SCL = AD0, SDA = AD1
- Buffers: 65536 bytes RX/TX; latency timer: 2ms
- Protocol: SMBus Block Write / Block Read

## UI Persistence

Settings stored via `QSettings("PI6CG18201Tool", "MainWindow")`:
- `ui/advanced_mode` — toggles byte/bit hint columns in detail table
- `ui/show_advanced_columns` — controls column visibility in register detail table
