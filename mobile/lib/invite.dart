import 'dart:io';

class Invite {
  final String host;
  final String token;
  const Invite(this.host, [this.token = '']);
}

/// Only accept Hermes invites for a private IPv4 host on the chat port.
/// Accepts universal http://IP:8890/?t=CODE links and legacy hermes://join/IP:8890.
/// Never launch scanned links or forward arbitrary QR text to the OS.
Invite? parseInvite(String raw) {
  final httpMatch = RegExp(
    r'^http://([0-9.]{7,15}):8890/?(?:\?t=([A-Za-z0-9_-]{1,32}))?$',
  ).firstMatch(raw);
  final legacyMatch = RegExp(
    r'^hermes://join/([0-9.]{7,15}):8890(?:\?t=([A-Za-z0-9_-]{1,32}))?$',
  ).firstMatch(raw);
  final match = httpMatch ?? legacyMatch;
  if (match == null || match.end != raw.length) return null;
  final host = match[1]!;
  final token = match[2] ?? '';
  final address = InternetAddress.tryParse(host);
  if (address == null ||
      address.type != InternetAddressType.IPv4 ||
      address.address != host) {
    return null;
  }
  final ip = address.rawAddress;
  if (ip[0] == 10 ||
      (ip[0] == 172 && ip[1] >= 16 && ip[1] <= 31) ||
      (ip[0] == 192 && ip[1] == 168)) {
    return Invite(address.address, token);
  }
  return null;
}

String? inviteHost(String raw) => parseInvite(raw)?.host;
