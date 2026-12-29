# Hermes TCP

[**Join in a browser**](https://cigarfeine.github.io/HERMES_TCP/) · [Download Android and Linux apps](https://github.com/Cigarfeine/HERMES_TCP/releases/latest) · [Hotspot guide](Hotspot.md)

Hermes is a local chat and file-sharing project for a computer networking course. One laptop hosts a room. People on the same trusted Wi-Fi network can join using a browser, Android or another desktop. No internet connection is required once the host is set up.

## Start a room

1. On Linux x86-64, extract the desktop archive from Releases. Keep the folder together and run the **Hermes** executable. If your distribution is incompatible, use the Python instructions below.
2. Join the hotspot, select the laptop's Wi-Fi address and click **Start server**. In the updated Linux launcher you can select **Everyone on this Wi-Fi** on a trusted hotspot and authorize temporary access once per session. Choose a display name. The **Show QR** window includes the address and browser link.
3. On another device on the same network, open the displayed link directly, for example `http://192.168.43.125:8890/`. Alternatively, visit the public page and enter the laptop address. The public page navigates to the local server. Android users can install the demo APK, choose a name and scan the QR in Hermes.
4. Send a group message, select a user for a private conversation or attach a file up to 10 MiB. Closing the host stops the room.

The public site requires internet to load. Offline users should open the local link directly in a browser. The laptop must be reachable over TCP port 8890. The temporary Wi-Fi rule covers the connected subnet and is removed on stop. Older phone-only firewall rules can be removed separately. Use a trusted network. Traffic is unencrypted and display names are unauthenticated. Anyone with network access to the port can join. There is no persistent history.

## Run from source

Install Python 3.10+ with Tkinter. Run these commands from the repository root on Linux. On other systems adjust the virtual environment path and enter your private Wi-Fi IPv4 address manually if needed.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r desktop/requirements.txt
.venv/bin/python desktop/hotspot.py
```

For a single-computer test, run `.venv/bin/python desktop/server.py`, then open `http://127.0.0.1:8890/` in two tabs and choose different names. A separate native desktop client can join with `.venv/bin/python desktop/client.py`. Stop the standalone server with Ctrl+C.

## How it works

- [Desktop](desktop/README.md) uses a threaded Python TCP server and Tkinter client. Android and desktop exchange length-prefixed binary frames.
- [Android](mobile/README.md) uses Flutter and Dart sockets with native document selection and offline QR scanning. The APK uses a development signing key for demos.
- [Web](docs/) uses GitHub Pages for the join screen and downloads. The laptop serves the actual room and assets. Its WebSocket endpoint accepts only matching browser origins and uses the same type byte and payload as the native protocol. WebSocket messages supply their own boundaries.

## Credits

Adapted from [mikegpl/pychat](https://github.com/mikegpl/pychat) and [msmrexe/python-tcp-chat](https://github.com/msmrexe/python-tcp-chat). See the [PyChat license](desktop/LICENSE.md) and [transfer code license](desktop/LICENSE-transfer.txt). The Android scanner uses JourneyApps ZXing Android Embedded and ZXing Core.
