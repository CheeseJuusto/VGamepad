# VGamepad - Keyboard & Mouse to Virtual Xbox 360 Controller Remapper

**Version:** v4.0  
**GitHub Repository:** [CheeseJuusto/VGamepad](https://github.com/CheeseJuusto/VGamepad)

## ⚠️ IMPORTANT - This app is made ONLY for emulators. Using the app with native PC games may result in your account being BANNED.

VGamepad is a high-performance input remapping tool designed for Windows. The application converts keyboard and mouse inputs in real time into virtual Xbox 360 controller inputs via the ViGEmBus driver. It is specifically built for emulator use (such as RPCS3) and games that require precise analog mouse control along with versatile control profiles and advanced macro sequencing.

---

## 🌟 Key Features (v4.0)

- **ViGEmBus Virtual Controller (VX360Gamepad):** Reliable, ultra-low-latency Xbox 360 controller emulation.
- **Raw Input Processing:** Utilizes the Windows Raw Input API to read mouse and keyboard hardware inputs directly without OS delays.
- **🧩 Comprehensive Macro System & Visual Editor:**
  - **Playback Modes:** *On Keypress*, *On Release*, *While Pressed* (interrupted cleanly upon key release), and *Toggle*.
  - **Clear UI Action Labels:** Controller inputs and buttons in macro sequences are formatted in **UPPERCASE** (e.g., `A`, `RIGHT_SHOULDER`, `DPAD_UP`) for high contrast and readability.
  - **Smart Cleanup Protection:** Automatically releases buttons and resets joystick axes activated by a specific macro instance when interrupted or when emulation is toggled off, preventing ghost inputs.
  - **Streamlined Macro Editor UX:**
    - Inline key binding with clear `[Press Key...]` state and dedicated **Clear** button.
    - Automatic selection focus on newly added timer commands (`Add timer (50ms)`) for rapid sequence building.
    - Multi-item selection support (Shift/Ctrl) for batch deletion and multi-line reordering (Move Up / Move Down).
    - Deselect on click outside the actions list to ensure seamless inserting.
  - **Macro Management:** Stored safely per configuration alongside `macro_*.json` structures.
- **Context Profiles:** Separate key and mouse configurations for different gameplay scenarios (**Soldier**, **Vehicle**, **Plane**). Switch profiles automatically or using dedicated hotkeys.
- **High Polling Rate Support (Up to 120 Hz):** Configurable update rates (30, 60, 100, 120 Hz) ensure smooth and precise analog responsiveness.
- **Advanced Mouse Fine-Tuning:**
  - Independent X and Y axis sensitivity
  - Deadzones and Anti-Deadzones
  - Linearity / Gamma curve adjustment (includes Unfocus button in Linear Graph view)
  - Invert Y-axis option
  - Mouse smoothing samples and Pixel-to-Unit conversion factor
- **Custom Keys (Renamed from Custom Auxiliary Macros):** Configure custom input rows for remapping specific combo triggers and profile switches directly.
- **Left Stick Limiter (Walk Key):** Emulate walk/run states with an analog stick multiplier (supports Toggle/Hold modes).
- **Controller Passthrough:** Connect a physical USB controller and pass its inputs directly through to the emulated controller or remap its axes and buttons.
- **In-Game Mouse Lock:** Locks the cursor to the center of the screen/emulator window in windowed and fullscreen modes (`F5`).
- **Direct Game Launch Integration:** Specify executable paths and launch arguments directly inside the app.

---

## 📋 System Requirements

- **Operating System:** Windows 10 / 11 (64-bit)
- **Required Drivers:**
  - [**ViGEmBus Driver**](https://github.com/nefarius/ViGEmBus/releases): Mandatory for virtual controller emulation.

---

## 🛠️ Installation & Setup

### 1. Install the ViGEmBus Driver
Download and install the latest **ViGEmBus driver** from:  
👉 [https://github.com/nefarius/ViGEmBus/releases](https://github.com/nefarius/ViGEmBus/releases)

### 2. Run the Application
1. Download the latest release executable from the GitHub Releases page.
2. Launch `VGamepad.exe`.

---

## 🎮 Usage Guide & Tab Overview

VGamepad GUI consists of four primary sections:

1. **⌨️ Keyboard Mapping:**
   - Map keyboard keys to virtual controller buttons (`A`, `B`, `X`, `Y`, `LEFT_SHOULDER`, `RIGHT_SHOULDER`, `LEFT_TRIGGER`, `RIGHT_TRIGGER`, `LEFT_THUMB`, `RIGHT_THUMB`, `BACK`, `START`, `DPAD`).
   - Switch active context profiles (**Soldier**, **Vehicle**, **Plane**) to view or adjust context-specific key bindings.
   - Configure **Custom Keys** for dedicated binding scenarios.
   - Configure Left Stick movement keys (W/A/S/D) and the Stick Limiter (Walk Key).

2. **🖱️ Mouse Input Settings:**
   - Adjust Right Stick emulation parameters including sensitivity, deadzones, anti-deadzones, and linearity for X and Y axes.
   - Inspect curves using the Linear Graph view.
   - Set the update rate (**Update Rate HZ**: 30, 60, 100, 120 Hz) and mouse smoothing samples.

3. **⚙️ Application Settings:**
   - **Hotkeys:**
     - `F5` *(default)*: Toggle Mouse Lock (Locks/unlocks the mouse cursor).
     - `F6` *(default)*: Toggle Master Emulation (Enables/disables overall emulation and clears active inputs/macros).
     - `F8` *(default)*: Toggle Passthrough (Enables/disables physical controller passthrough).
   - **Config Management:** Create new configs ("Add new Config"), toggle auto-save behavior ("Disable auto save"), and load custom configuration profiles.
   - **Controller Passthrough:** Configure physical USB controller axes and button mappings.
   - **Game Settings:** Set executable paths (`executable_path`) and startup parameters (`arguments`).

4. **🧩 Macros:**
   - Create complex button and axis sequences with custom time delays. All controller inputs appear in uppercase for maximum visual clarity.
   - Bind activation keys directly using **Bind** (`[Press Key...]`) and **Clear** buttons.
   - Edit action sequences easily using smart insertion beneath selected items, multi-selection removal, and batch Move Up / Move Down controls.

---

## ⚙️ Configuration File (`config.json`)

Configuration data and key maps are stored automatically in JSON format:

```json
{
  "profiles_enabled": false,
  "soldier_key": "z",
  "vehicle_key": "x",
  "plane_key": "v",
  "keyboard": {
    "cross": {"display": "Cross", "bind_key": "space", "xinput": "A"},
    "circle": {"display": "Circle", "bind_key": "e", "xinput": "B"},
    "square": {"display": "Square", "bind_key": "r", "xinput": "X"},
    "triangle": {"display": "Triangle", "bind_key": "f", "xinput": "Y"}
  },
  "mouse": {
    "sensitivity_x": 3.0,
    "sensitivity_y": 3.2,
    "deadzone_x": 0.0,
    "deadzone_y": 0.0,
    "anti_deadzone_x": 0.0,
    "anti_deadzone_y": 0.0,
    "linearity": 1.5,
    "invert_y": true,
    "pixel_to_unit": 100.0,
    "smoothing_samples": 1
  },
  "update_rate_hz": 120,
  "hotkeys": {
    "toggle_lock": "f5",
    "toggle_emulation": "f6",
    "toggle_passthrough": "f8"
  },
  "emulation_enabled": true,
  "custom_count": 4,
  "left_stick": {"up": "w", "down": "s", "left": "a", "right": "d"},
  "left_stick_limiter": {
    "bind_key": "ctrl_l",
    "is_toggle": true,
    "value": 0.45
  }
}
```