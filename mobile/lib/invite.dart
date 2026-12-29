import 'dart:io';

/// Only accept Hermes invites for a private IPv4 host on the chat port.
/// Never launch scanned links or forward arbitrary QR text to the OS.
String? inviteHost(String raw) {
  final match = RegExp(r'^hermes://join/([0-9.]{7,15}):8890$').firstMatch(raw);
  if (match == null || match.end != raw.length) return null;
  final address = InternetAddress.tryParse(match[1]!);
  if (address == null ||
      address.type != InternetAddressType.IPv4 ||
      address.address != match[1])
    return null;
  final ip = address.rawAddress;
  if (ip[0] == 10 ||
      (ip[0] == 172 && ip[1] >= 16 && ip[1] <= 31) ||
      (ip[0] == 192 && ip[1] == 168))
    return address.address;
  return null;
}
