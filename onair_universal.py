# ON AIR Universal
# Copyright © 2026 Summit Lab DIY
#
# Licensed under the EUPL-1.2-or-later.
# See the LICENSE file for details.
# SPDX-License-Identifier: EUPL-1.2+

import asyncio
import re
import threading
import logging
import json
from pathlib import Path

import pystray
from PIL import Image
from bleak import BleakClient, BleakScanner


# ============================================================
# CONFIGURAZIONE
# ============================================================

SERVICE_UUID = "7b6f0001-4f3a-4b2c-9d8e-1a2b3c4d5e6f"
COMMAND_UUID = "7b6f0002-4f3a-4b2c-9d8e-1a2b3c4d5e6f"

LOG_DIR = (
    Path.home()
    / "AppData/Local/Packages/MSTeams_8wekyb3d8bbwe"
    / "LocalCache/Microsoft/MSTeams/Logs"
)

ICON_PATH = Path(__file__).with_name("onair_icon.png")
LOG_PATH = Path.home() / "onair_universal.log"
CONFIG_PATH = Path.home() / "onair_config.json"

START_PATTERN = re.compile(
    r"TeamsCallTracker: Call became active:\s*([0-9a-fA-F-]{36})"
)

END_PATTERN = re.compile(
    r"TeamsCallTracker: Call ended:\s*([0-9a-fA-F-]{36})"
)


# ============================================================
# STATO APPLICAZIONE
# ============================================================

active_calls = set()
desired_command = "OFF"
manual_command = None
running = True

selected_device_name = None
selected_device_address = None

available_devices = []
scan_in_progress = False
scan_request_event = None
scan_finished_event = None
scan_request_lock = None


app_icon = None
async_loop = None


logging.basicConfig(
    filename=LOG_PATH,
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)


# ============================================================
# CONFIGURAZIONE DISPOSITIVO
# ============================================================

def load_config():
    global selected_device_name, selected_device_address

    try:
        if CONFIG_PATH.exists():
            config = json.loads(
                CONFIG_PATH.read_text(encoding="utf-8")
            )

            selected_device_name = config.get("device_name")
            selected_device_address = config.get("device_address")

            logging.info(
                "Configurazione caricata: %s",
                selected_device_name
            )

    except Exception:
        logging.exception("Errore lettura configurazione")


def save_config():
    config = {
        "device_name": selected_device_name,
        "device_address": selected_device_address
    }

    try:
        CONFIG_PATH.write_text(
            json.dumps(config, indent=4),
            encoding="utf-8"
        )
    except Exception:
        logging.exception("Errore salvataggio configurazione")


# ============================================================
# RICERCA DISPOSITIVI BLUETOOTH ON AIR
# ============================================================



async def scan_onair_devices():
    global available_devices, scan_in_progress

    if scan_in_progress:
        logging.info("Scansione gi? in corso: richiesta ignorata")
        return available_devices

    scan_in_progress = True

    try:
        logging.info("Ricerca dispositivi ON AIR avviata")

        devices = await BleakScanner.discover(
            timeout=7.0,
            return_adv=True
        )

        found = {}

        for device, advertisement in devices.values():
            name = (
                advertisement.local_name
                or device.name
                or ""
            )

            normalized_name = (
                name.upper()
                .replace(" ", "")
                .replace("_", "")
            )

            if normalized_name.startswith("ONAIR"):
                found[device.address] = (
                    name,
                    device.address
                )

        available_devices = sorted(
            found.values(),
            key=lambda item: item[0].lower()
        )

        logging.info(
            "Dispositivi ON AIR rilevati: %s",
            len(available_devices)
        )

        for name, address in available_devices:
            logging.info(
                "Dispositivo rilevato: %s - %s",
                name,
                address
            )

        return available_devices

    except Exception:
        logging.exception("Errore durante la scansione BLE")
        return available_devices

    finally:
        scan_in_progress = False
async def scan_and_refresh():

    global scan_request_event
    global scan_finished_event
    global scan_request_lock

    if (
        scan_request_event is None
        or scan_finished_event is None
        or scan_request_lock is None
    ):
        logging.warning("Controller Bluetooth non ancora pronto")
        return

    async with scan_request_lock:

        scan_finished_event.clear()
        scan_request_event.set()

        logging.info(
            "Richiesta scansione inoltrata al controller Bluetooth"
        )

        await scan_finished_event.wait()



def request_scan(icon, item):
    if async_loop is not None:
        asyncio.run_coroutine_threadsafe(
            scan_and_refresh(),
            async_loop
        )

        logging.info("Ricerca dispositivi richiesta")


# ============================================================
# SELEZIONE DISPOSITIVO
# ============================================================

def select_device(name, address):

    def callback(icon, item):
        global selected_device_name
        global selected_device_address
        global manual_command

        selected_device_name = name
        selected_device_address = address

        # Torna alla modalitÃƒÂ  automatica Teams
        manual_command = None

        save_config()

        logging.info(
            "Dispositivo selezionato: %s - %s",
            name,
            address
        )

        if app_icon is not None:
            app_icon.menu = build_menu()
            app_icon.update_menu()

    return callback


# ============================================================
# MONITOR MICROSOFT TEAMS
# ============================================================

def get_logs():
    return sorted(LOG_DIR.glob("MSTeams_*.log"))


def process_line(line):
    global desired_command

    start = START_PATTERN.search(line)
    end = END_PATTERN.search(line)

    if start:
        call_id = start.group(1)

        if call_id not in active_calls:
            active_calls.add(call_id)
            logging.info("Chiamata Teams attiva")

    elif end:
        call_id = end.group(1)

        if call_id in active_calls:
            active_calls.remove(call_id)
            logging.info("Chiamata Teams terminata")

    desired_command = "ON" if active_calls else "OFF"


async def teams_monitor():
    global desired_command

    logs = get_logs()

    # Ricostruisce lo stato attuale dalle registrazioni storiche
    for log in logs:
        try:
            with log.open(
                "r",
                encoding="utf-8",
                errors="ignore"
            ) as f:

                for line in f:
                    start = START_PATTERN.search(line)
                    end = END_PATTERN.search(line)

                    if start:
                        active_calls.add(start.group(1))

                    elif end:
                        active_calls.discard(end.group(1))

        except OSError:
            pass

    desired_command = "ON" if active_calls else "OFF"

    logging.info(
        "Monitor Teams avviato. Stato iniziale: %s",
        desired_command
    )

    positions = {}

    for log in logs:
        try:
            positions[log] = log.stat().st_size
        except OSError:
            pass

    while running:

        for log in get_logs():

            if log not in positions:
                positions[log] = 0
                logging.info("Nuovo log Teams: %s", log.name)

            try:
                with log.open(
                    "r",
                    encoding="utf-8",
                    errors="ignore"
                ) as f:

                    f.seek(positions[log])

                    while True:
                        line = f.readline()

                        if not line:
                            break

                        process_line(line)
                        positions[log] = f.tell()

            except OSError:
                pass

        await asyncio.sleep(0.2)


# ============================================================
# COLLEGAMENTO BLUETOOTH
# ============================================================

async def bluetooth_controller():

    global desired_command, manual_command

    global scan_request_event
    global scan_finished_event

    client = None
    connected_address = None
    last_sent = None
    retry_at = 0

    while running:

        try:

            # ------------------------------------------------
            # RICHIESTA DI SCANSIONE
            # ------------------------------------------------

            if (
                scan_request_event is not None
                and scan_request_event.is_set()
            ):

                logging.info(
                    "Avvio scansione: sospendo temporaneamente "
                    "la connessione Bluetooth"
                )

                scan_request_event.clear()

                try:

                    if client is not None:

                        try:
                            if client.is_connected:
                                await client.disconnect()
                                logging.info(
                                    "Connessione chiusa per scansione"
                                )
                        except Exception:
                            logging.exception(
                                "Errore chiusura connessione per scansione"
                            )

                    client = None
                    connected_address = None
                    last_sent = None
                    retry_at = 0

                    await scan_onair_devices()

                    if app_icon is not None:
                        app_icon.menu = build_menu()
                        app_icon.update_menu()

                    logging.info(
                        "Scansione completata. Dispositivi rilevati: %s",
                        len(available_devices)
                    )

                except Exception:
                    logging.exception(
                        "Errore durante la scansione richiesta"
                    )

                finally:
                    if scan_finished_event is not None:
                        scan_finished_event.set()

                await asyncio.sleep(0.2)
                continue

            # ------------------------------------------------
            # CONTROLLO DISPOSITIVO SELEZIONATO
            # ------------------------------------------------

            target_address = selected_device_address

            if target_address != connected_address:

                if client is not None:

                    try:
                        if client.is_connected:
                            await client.disconnect()
                    except Exception:
                        logging.exception(
                            "Errore chiusura precedente connessione"
                        )

                client = None
                connected_address = None
                last_sent = None
                retry_at = 0

            if target_address is None:
                await asyncio.sleep(0.5)
                continue

            # ------------------------------------------------
            # CONNESSIONE / RICONNESSIONE
            # ------------------------------------------------

            if client is None or not client.is_connected:

                if asyncio.get_running_loop().time() >= retry_at:

                    logging.info(
                        "Tentativo connessione Bluetooth a %s",
                        target_address
                    )

                    client = BleakClient(
                        target_address,
                        timeout=5.0
                    )

                    await asyncio.wait_for(
                        client.connect(),
                        timeout=7.0
                    )

                    if selected_device_address != target_address:

                        logging.info(
                            "Selezione cambiata durante la connessione: "
                            "annullo la connessione a %s",
                            target_address
                        )

                        if client.is_connected:
                            await client.disconnect()

                        client = None
                        connected_address = None
                        last_sent = None
                        retry_at = 0
                        continue

                    connected_address = target_address
                    last_sent = None

                    logging.info(
                        "Bluetooth connesso a %s",
                        selected_device_name
                    )

                else:
                    await asyncio.sleep(0.2)
                    continue

            # ------------------------------------------------
            # INVIO COMANDI
            # ------------------------------------------------

            if client is not None and client.is_connected:

                if selected_device_address != connected_address:
                    continue

                if manual_command is not None:
                    command = manual_command
                else:
                    command = desired_command

                if command != last_sent:

                    await client.write_gatt_char(
                        COMMAND_UUID,
                        command.encode("utf-8"),
                        response=True
                    )

                    last_sent = command

                    logging.info(
                        "Comando inviato: %s",
                        command
                    )

            await asyncio.sleep(0.2)

        except Exception:

            logging.exception("Errore Bluetooth")

            if client is not None:
                try:
                    await client.disconnect()
                except Exception:
                    pass

            client = None
            connected_address = None
            last_sent = None

            if target_address != selected_device_address:
                retry_at = 0
            else:
                retry_at = (
                    asyncio.get_running_loop().time() + 3
                )

            await asyncio.sleep(0.2)

    if client is not None and client.is_connected:
        await client.disconnect()
# ============================================================
# MODALITÃƒâ‚¬ E COMANDI MANUALI
# ============================================================

def force_on(icon, item):
    global manual_command

    manual_command = "ON"

    logging.info("Comando manuale ON richiesto")


def force_off(icon, item):
    global manual_command

    manual_command = "OFF"

    logging.info("Comando manuale OFF richiesto")


def auto_mode(icon, item):
    global manual_command

    manual_command = None

    logging.info("Modalita automatica Teams attivata")


# ============================================================
# MENU DINAMICO WINDOWS
# ============================================================

def build_menu():

    device_items = []

    if available_devices:

        for name, address in available_devices:

            label = f"{name} ({address[-5:]})"

            if address == selected_device_address:
                label = "[X] " + label

            device_items.append(
                pystray.MenuItem(
                    label,
                    select_device(name, address)
                )
            )

    else:

        device_items.append(
            pystray.MenuItem(
                "Nessun dispositivo trovato",
                lambda icon, item: None,
                enabled=False
            )
        )

    return pystray.Menu(

        pystray.MenuItem(
            "ON AIR Control",
            lambda icon, item: None,
            enabled=False
        ),

        pystray.MenuItem(
            "Cerca dispositivi",
            request_scan
        ),

        pystray.MenuItem(
            "Seleziona ON AIR",
            pystray.Menu(*device_items)
        ),

        pystray.Menu.SEPARATOR,

        pystray.MenuItem("Forza ON", force_on),

        pystray.MenuItem("Forza OFF", force_off),

        pystray.MenuItem(
            "Modalita automatica Teams",
            auto_mode
        ),

        pystray.Menu.SEPARATOR,

        pystray.MenuItem("Esci", quit_app)
    )


# ============================================================
# CICLO PRINCIPALE
# ============================================================

async def background_main():

    global async_loop
    global scan_request_event
    global scan_finished_event
    global scan_request_lock

    async_loop = asyncio.get_running_loop()

    scan_request_event = asyncio.Event()
    scan_finished_event = asyncio.Event()
    scan_request_lock = asyncio.Lock()

    # Ricerca iniziale dei dispositivi
    await scan_onair_devices()

    if app_icon is not None:
        app_icon.menu = build_menu()
        app_icon.update_menu()

    await asyncio.gather(
        teams_monitor(),
        bluetooth_controller()
    )



def background_worker():
    try:
        asyncio.run(background_main())

    except Exception:
        logging.exception("Errore nel processo principale")


# ============================================================
# USCITA
# ============================================================

def quit_app(icon, item):
    global running

    running = False

    logging.info("Chiusura ON AIR")

    icon.stop()


# ============================================================
# AVVIO APPLICAZIONE
# ============================================================

if __name__ == "__main__":

    logging.info("Avvio ON AIR Universal")

    load_config()

    image = Image.open(ICON_PATH)

    app_icon = pystray.Icon(
        "ON AIR",
        image,
        "ON AIR Control",
        build_menu()
    )

    worker = threading.Thread(
        target=background_worker,
        daemon=True
    )

    worker.start()

    app_icon.run()

    running = False

    logging.info("ON AIR Universal terminato")

