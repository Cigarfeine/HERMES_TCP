# Hermes
For phone connections, join the hotspot and run `python3 hotspot.py`. See Hotspot.md in the bundle. The separate steps below are for testing on a single computer.

Python 3.10+ with Tkinter and Pillow. From this directory, install Pillow with `python3 -m pip install -r requirements.txt` in your Python environment if needed.

1. Start the server with `python3 server.py`.
2. In two other terminals run `python3 client.py` and enter different names.
3. Select Group chat or a username, then type a message and press Enter or click the paperclip to attach a file. The recipient chooses a new filename or cancels. Existing files are never overwritten. Maximum attachment size is 10 MiB. Files are buffered in memory. Outgoing bubbles do not confirm receipt. Each chat keeps up to 250 messages in memory until you exit. Ctrl+F focuses search and Ctrl+O selects a file.
4. Close clients and press Ctrl+C in the server terminal to stop.

On a trusted lab network use `python3 server.py --host SERVER_LAN_IP` and `python3 client.py SERVER_LAN_IP`, substituting the server's actual LAN address. TCP port 8890. No authentication or encryption. Only accept files you trust. Use matching clients and server. The original version uses a different protocol and port 8888.


## Credits
Adapted from https://github.com/mikegpl/pychat (GUI and chat design, LICENSE.md) and https://github.com/msmrexe/python-tcp-chat (network_utils.py unchanged and file payload format, LICENSE-transfer.txt). The new client and server use length-prefixed frames, destination routing, bounded reads and a save dialog.
