import 'package:flutter/widgets.dart' show EditableText;
import 'package:flutter/services.dart';
import 'package:hermes/invite.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:hermes/main.dart' as app;
import 'package:hermes/wire.dart';

void main() {
  testWidgets('Join screen handles a phone viewport', (tester) async {
    tester.view.physicalSize = const Size(360, 720);
    tester.view.devicePixelRatio = 1;
    app.main();
    await tester.pumpAndSettle();
    expect(find.text('Scan laptop QR'), findsOneWidget);
    await tester.tap(find.text('Scan laptop QR'));
    await tester.pump();
    expect(find.textContaining('short name'), findsOneWidget);
  });
  test('Only Hermes private network invites on port 8890', () {
    for (final host in [
      '192.168.43.125',
      '172.16.0.1',
      '172.31.255.1',
      '10.0.0.1',
    ]) {
      expect(inviteHost('hermes://join/$host:8890'), host);
      expect(inviteHost('http://$host:8890/'), host);
      final parsed = parseInvite('http://$host:8890/?t=A7F3C2');
      expect(parsed?.host, host);
      expect(parsed?.token, 'A7F3C2');
      final legacyToken = parseInvite('hermes://join/$host:8890?t=ROOM_1');
      expect(legacyToken?.host, host);
      expect(legacyToken?.token, 'ROOM_1');
    }
    for (final bad in [
      '127.0.0.1',
      '172.32.0.1',
      '10.0.0.256',
      '8.8.8.8',
      'localhost',
      '192.168.1.1@evil',
      '192.168.1.1/path',
    ]) {
      expect(inviteHost('hermes://join/$bad:8890'), isNull);
      expect(parseInvite('http://$bad:8890/?t=ABC'), isNull);
    }
    expect(inviteHost('hermes://join/192.168.1.2:80'), isNull);
    expect(inviteHost('https://192.168.1.2:8890'), isNull);
    expect(parseInvite('http://192.168.1.2:8890/extra'), isNull);
    expect(parseInvite('http://192.168.1.2:8890/?t=bad;tok'), isNull);
    expect(parseInvite('http://192.168.1.2:8890/?t=' + 'A' * 33), isNull);
  });
  test('Ping and pong frame decoding', () async {
    final parts = Stream.fromIterable([
      Uint8List.fromList([0, 0, 0, 1, pingType, 0, 0, 0, 1, pongType]),
    ]);
    expect(await frames(parts).toList(), [
      [pingType],
      [pongType],
    ]);
  });
  testWidgets('Reject unrelated QR codes and retain manual option', (
    tester,
  ) async {
    const channel = MethodChannel('hermes/qr');
    final messenger = tester.binding.defaultBinaryMessenger;
    messenger.setMockMethodCallHandler(
      channel,
      (call) async => 'https://example.org',
    );
    addTearDown(() => messenger.setMockMethodCallHandler(channel, null));
    app.main();
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(EditableText).first, 'Phone');
    await tester.tap(find.text('Scan laptop QR'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Scan the Hermes QR'), findsOneWidget);
    expect(find.byTooltip('Join chat'), findsOneWidget);
  });
  test('Coalesced and fragmented messages', () async {
    final parts = Stream.fromIterable([
      Uint8List.fromList([0, 0]),
      Uint8List.fromList([0, 2, 1, 65, 0, 0, 0, 1, 3]),
    ]);
    expect(await frames(parts).toList(), [
      [1, 65],
      [3],
    ]);
  });
  test('Reject overlimit', () async {
    await expectLater(
      frames(Stream.value(Uint8List.fromList([1, 0, 0, 0]))),
      emitsError(isA<FormatException>()),
    );
  });
}
