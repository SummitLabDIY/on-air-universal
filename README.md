# ON AIR Universal

ON AIR Universal is a Windows desktop application developed by Summit Lab DIY.

It connects to compatible ON AIR devices via Bluetooth Low Energy (BLE) and synchronizes their light status with Microsoft Teams call activity.

## Features

- Bluetooth LE device discovery.
- Connection to compatible ON AIR devices.
- Support for multiple devices.
- Individual device selection and control.
- Manual ON and OFF commands.
- Automatic mode synchronized with Microsoft Teams calls.
- System tray operation.

## Requirements

- Windows 10 or Windows 11.
- Python 3.13 (for running from source).
- Bluetooth Low Energy support.
- Microsoft Teams desktop application (for automatic call synchronization).

## Installation from source

Clone the repository:

```powershell
git clone https://github.com/SummitLabDIY/on-air-universal.git
cd on-air-universal
```

Create and activate a virtual environment:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install the dependencies:

```powershell
python -m pip install -r requirements.txt
```

Run the application:

```powershell
python .\onair_universal.py
```

## Build a Windows executable

Install the build dependencies:

```powershell
python -m pip install -r requirements-build.txt
```

Build the application:

```powershell
python -m PyInstaller --clean --noconfirm ".\ON AIR Universal.spec"
```

The application will be created in:

```text
dist/ON AIR Universal/
```

The distribution uses PyInstaller's **onedir** mode.

Keep the entire `ON AIR Universal` folder, including the `_internal` directory, when distributing the application. Do not distribute the executable alone.

## Configuration and logs

The application stores its configuration and log file in the user home directory:

- `onair_config.json`
- `onair_universal.log`

## Project structure

```text
ON-AIR-UNIVERSAL/
├── onair_universal.py
├── onair_icon.png
├── ON AIR Universal.spec
├── requirements.txt
├── requirements-build.txt
├── LICENSE
├── THIRD-PARTY-NOTICES.txt
├── THIRD-PARTY-LICENSES/
└── README.md
```

## Third-party components

This application uses third-party software components.

Their applicable license texts and notices are provided in:

- `THIRD-PARTY-NOTICES.txt`
- `THIRD-PARTY-LICENSES/`

Please refer to these files for information about the third-party components and their respective licenses.

## License

Copyright © 2026 Summit Lab DIY.

This project is licensed under the European Union Public Licence (EUPL), version 1.2 or – at your option – any later version.

See the LICENSE file for the full licence text.
