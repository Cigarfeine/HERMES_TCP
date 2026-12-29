# Hermes on a phone and laptop

## Set up once

Install **Hermes.apk** on the Android phone. You can copy the APK by USB. This is a local demo build, signed with a development key. No Google account, cloud service or Flutter installation on the phone is needed.

Use the Linux download or install the Python dependencies as described in README.md before going offline. Python qrcode or the qrencode command can generate the code. Keep the desktop files together.

## Join from a browser

After the laptop host signs in, open **Show QR**. On the same Wi-Fi, visit the displayed http link including port 8890. The phone can join without the APK. On an internet connection you can also [enter the address on GitHub Pages](https://cigarfeine.github.io/HERMES_TCP/).

## Start an offline chat

1. Turn on your phone’s Wi-Fi hotspot and join it from the laptop. Mobile data can stay off if the phone allows its hotspot to run that way. A laptop hotspot or a shared Wi-Fi router also works.
2. On the laptop, run the Hermes executable or start desktop/hotspot.py using the project virtual environment. It suggests the Linux Wi-Fi address automatically. If blank or wrong, enter the laptop's IPv4 address on the hotspot. On Linux, `ip -br -4 address` shows it on the Wi-Fi line, usually beginning with wl. Omit the slash and suffix.
3. Click **Start server**. Choose a name such as Laptop. Leave this window open. A QR code appears after sign-in. Click **Show QR** in the chat header to reopen it.
4. Open Hermes on Android. Enter a different display name, tap **Scan laptop QR**, allow camera access and point the camera at the code. Hermes connects automatically. If you prefer manual entry, type the laptop IP and tap the arrow. No port or http prefix is needed.
5. Send a group message. Open the phone's top-left menu and select a name to chat privately. On desktop use the sidebar. Use the paperclip to send a local file up to 10 MiB. On Android tap the incoming file to choose where to save it. On the laptop select a folder, then Save. Choose a new name if a file already exists.

## Allow a phone hotspot through UFW on Linux

If the phone provides the hotspot and UFW blocks inbound TCP 8890, open Hermes from the Apps menu. Before starting the server, click **Allow hotspot phone**. Only do this on your own trusted phone hotspot. Check the gateway and laptop addresses, confirm and approve sudo in the system terminal. Look for **UFW rule saved** in the launcher. Close the terminal after the command finishes. Start the server and scan the new QR code.

The rule persists after the server stops. It is limited to the detected Wi-Fi interface, gateway source IP, laptop destination IP and TCP port 8890. An IP address is not proof of device identity. Use **Remove rule** on the launcher after the demo. If DHCP changes the addresses, remove the old rule and allow the current pair. On a router network the gateway is usually the router, so this button is only appropriate when your phone is the gateway.

## If the phone cannot connect

- Both devices must be on the same local network. Keep the connection even if Wi-Fi says “no internet”. Do not use 127.0.0.1, the phone's own address, a Docker address or an old address from a previous hotspot.
- Reopen the launcher after changing networks. Close any other Hermes server on port 8890. Check that the laptop firewall permits inbound TCP 8890 on this trusted network. Some hotspots block device-to-device access. Try hosting from the laptop instead.
- A duplicate name is rejected. Keep Hermes in the foreground during the demo. Android can suspend background apps.
- Android uses the system document picker. Its appearance follows the device settings. While choosing a file Hermes briefly keeps the connection active with an Android foreground service. Finish within 2½ minutes to avoid background suspension. Choose local files in Downloads or device storage, not a cloud-only file.

## Privacy and limits

Use a private, trusted hotspot. Anyone able to reach the server can join. The server routes private messages but traffic is unencrypted. There is no identity verification. Accept only files you trust. Outgoing bubbles indicate a send attempt, not a delivery receipt. The last 250 messages per chat are held in memory. Android buffers up to 32 MiB in unsaved attachments. Save files before disconnecting. Closing the hosting laptop client stops the server. No messages are queued for disconnected devices.
