# Hermes for Android

This Flutter client connects over TCP port 8890 to the Python server in the desktop folder. Use Hotspot.md for the demo. The APK has no cloud dependency. Building from source requires Flutter, the Android SDK, a JDK and cached or downloadable build packages.

## Build and test

The development machine used Flutter 3.50.2, Dart 3.14.2, JDK 21 and Android SDK 36.

```
flutter pub get
flutter analyze
flutter test
flutter build apk --release
```

The release configuration uses Android's debug signing key for installing locally. Use a private release keystore before publishing. No private signing key is included.

## Code map

- lib/main.dart handles joining, per-chat state, the conversation drawer and bubbles. Chats are kept in memory for one connection.
- lib/wire.dart packs frames and decodes fragmented TCP data. A big-endian 4-byte length counts the type byte and payload. Type 1 is text, 2 a file, 3 a join or roster and 5 a server error. Outgoing payloads start with the UTF-8 destination plus a semicolon. The server adds the sender and a semicolon. File content is a filename, two colons and unmodified bytes.
- android/app/src/main/kotlin/dev/hermes/hermes/MainActivity.kt uses the Android document picker via the hermes/files channel. Android grants access to individual documents. There is no storage-wide permission.
- assets contains the Hermes desktop mark, lettering and star field rendered at phone sizes.

The desktop project's MIT notices are included in the desktop folder. The two clients use the same wire protocol. Do not use this unencrypted demo on an untrusted network.

PickerSession.kt keeps a short-lived foreground notification while Android's document picker covers the chat. It stops on picker return or after 150 seconds. It does not run a permanent background listener.

## QR connection

The camera opens only when you tap Scan laptop QR. JourneyApps ZXing Android Embedded and ZXing Core are packaged in the APK for offline scanning. The native activity returns text to Flutter over the hermes/qr channel. The invite parser accepts only hermes://join/PRIVATE_IPV4:8890 on RFC 1918 networks. Manual address entry works without camera access.
