import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:math' as math;
import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';
import 'invite.dart';
import 'wire.dart';

const _caAccent = Color(0xffff9100);
const _caPaper = Color(0xfff1eee7);
const _caCharcoal = Color(0xff232323);
const _caDim = Color(0xff191919);
const _caOled = Color(0xff000000);
const _caMuted = Color(0xff5b5a56);
const _caGhost = Color(0xffdedede);

const _caSansFallback = ['GeistSans', 'Adwaita Sans', 'Noto Sans', 'sans-serif'];
const _caMonoFallback = [
  'GeistMono',
  'JetBrainsMono Nerd Font',
  'Adwaita Mono',
  'iA Writer Mono S',
  'monospace',
];

const _poolCapBytes = 32 * 1024 * 1024;
const _messageCap = 250;

const files = MethodChannel('hermes/files');
const updates = MethodChannel('hermes/update');

enum _DisplayMode { paper, charcoal, oled }

class _Palette {
  final String label;
  final Brightness brightness;
  final Color bg;
  final Color fg;
  final Color muted;
  final Color card;
  final Color line;
  final Color secondaryBg;
  final Color secondaryFg;
  final Color bubbleMeBg;
  final Color bubbleMeFg;
  final Color sendBg;
  final Color sendFg;
  final Color barBg;
  final Color statusBg;
  final Color ctaBg;
  final Color ctaFg;

  const _Palette({
    required this.label,
    required this.brightness,
    required this.bg,
    required this.fg,
    required this.muted,
    required this.card,
    required this.line,
    required this.secondaryBg,
    required this.secondaryFg,
    required this.bubbleMeBg,
    required this.bubbleMeFg,
    required this.sendBg,
    required this.sendFg,
    required this.barBg,
    required this.statusBg,
    required this.ctaBg,
    required this.ctaFg,
  });

  static const paper = _Palette(
    label: 'Paper',
    brightness: Brightness.light,
    bg: _caPaper,
    fg: _caCharcoal,
    muted: _caMuted,
    card: Color(0xffffffff),
    line: Color(0x24232323),
    secondaryBg: _caGhost,
    secondaryFg: _caCharcoal,
    bubbleMeBg: _caCharcoal,
    bubbleMeFg: _caPaper,
    sendBg: _caCharcoal,
    sendFg: _caPaper,
    barBg: _caPaper,
    statusBg: _caCharcoal,
    ctaBg: _caCharcoal,
    ctaFg: _caPaper,
  );

  static const charcoal = _Palette(
    label: 'Charcoal',
    brightness: Brightness.dark,
    bg: _caCharcoal,
    fg: _caPaper,
    muted: Color(0x9ef1eee7),
    card: _caDim,
    line: Color(0x1fffffff),
    secondaryBg: Color(0xff323232),
    secondaryFg: _caPaper,
    bubbleMeBg: _caPaper,
    bubbleMeFg: _caCharcoal,
    sendBg: _caPaper,
    sendFg: _caCharcoal,
    barBg: _caCharcoal,
    statusBg: _caDim,
    ctaBg: _caPaper,
    ctaFg: _caCharcoal,
  );

  static const oled = _Palette(
    label: 'AMOLED',
    brightness: Brightness.dark,
    bg: _caOled,
    fg: _caPaper,
    muted: Color(0x99f1eee7),
    card: Color(0xff121212),
    line: Color(0x24ffffff),
    secondaryBg: _caDim,
    secondaryFg: _caPaper,
    bubbleMeBg: _caPaper,
    bubbleMeFg: _caOled,
    sendBg: _caPaper,
    sendFg: _caOled,
    barBg: _caOled,
    statusBg: _caOled,
    ctaBg: _caPaper,
    ctaFg: _caCharcoal,
  );

  static _Palette of(_DisplayMode mode) => switch (mode) {
    _DisplayMode.paper => paper,
    _DisplayMode.charcoal => charcoal,
    _DisplayMode.oled => oled,
  };
}

TextStyle _sans({
  double size = 14,
  Color? color,
  FontWeight weight = FontWeight.w400,
  double? letterSpacing,
  double? height,
}) => TextStyle(
  fontFamilyFallback: _caSansFallback,
  fontSize: size,
  color: color,
  fontWeight: weight,
  letterSpacing: letterSpacing,
  height: height,
);

TextStyle _mono({
  double size = 12,
  Color? color,
  FontWeight weight = FontWeight.w400,
  double? letterSpacing,
  double? height,
}) => TextStyle(
  fontFamily: 'monospace',
  fontFamilyFallback: _caMonoFallback,
  fontSize: size,
  color: color,
  fontWeight: weight,
  letterSpacing: letterSpacing,
  height: height,
);

ThemeData _buildTheme(_Palette p) {
  final base = p.brightness == Brightness.dark
      ? ThemeData.dark()
      : ThemeData.light();
  return base.copyWith(
    scaffoldBackgroundColor: p.bg,
    colorScheme: ColorScheme.fromSeed(
      seedColor: _caAccent,
      brightness: p.brightness,
      primary: _caAccent,
      surface: p.card,
    ),
    textSelectionTheme: TextSelectionThemeData(
      cursorColor: _caAccent,
      selectionColor: _caAccent.withValues(alpha: 0.25),
      selectionHandleColor: _caAccent,
    ),
    snackBarTheme: SnackBarThemeData(
      backgroundColor: _caDim,
      contentTextStyle: _mono(size: 12, color: _caPaper),
      behavior: SnackBarBehavior.floating,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(6),
        side: BorderSide(color: Colors.white.withValues(alpha: 0.14)),
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: p.card,
      isDense: true,
      hintStyle: _mono(size: 14, color: p.muted),
      contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 14),
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(6),
        borderSide: BorderSide(color: p.line),
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(6),
        borderSide: BorderSide(color: p.line),
      ),
      disabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(6),
        borderSide: BorderSide(color: p.line),
      ),
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(6),
        borderSide: const BorderSide(color: _caAccent),
      ),
    ),
  );
}

void main() => runApp(const Hermes());

class Hermes extends StatefulWidget {
  const Hermes({super.key});
  @override
  State<Hermes> createState() => _HermesState();
}

class _HermesState extends State<Hermes>
    with WidgetsBindingObserver, TickerProviderStateMixin {
  final name = TextEditingController(),
      host = TextEditingController(),
      code = TextEditingController(),
      draft = TextEditingController();
  final scaffold = GlobalKey<ScaffoldState>();

  // Bounded controllers triggered strictly on explicit pointer tap-and-hold.
  // Never call .repeat() so tester.pumpAndSettle() settles immediately.
  late final AnimationController _chargeCtrl;
  late final AnimationController _rippleCtrl;
  double _ripplePower = 0.0;
  bool _holdingSpiral = false;

  _DisplayMode _mode = _DisplayMode.paper;
  bool _asciiMotion = true;

  Socket? socket;
  Timer? reconnectTimer, heartbeatTimer;
  DateTime lastSeen = DateTime.now();
  int session = 0, reconnectAttempt = 0;
  bool joining = false,
      online = false,
      sending = false,
      reconnecting = false,
      updateChecked = false,
      updating = false,
      scanning = false;
  Map<String, dynamic>? availableUpdate;
  String me = '', room = 'ALL', error = '';
  List<String> peers = [];
  final chats = <String, List<Message>>{};
  final unread = <String, int>{};
  final drafts = <String, String>{};

  _Palette get p => _Palette.of(_mode);
  bool get active =>
      !reconnecting && (room == 'ALL' ? peers.isNotEmpty : peers.contains(room));
  String title(String s) => s == 'ALL' ? 'Group chat' : s;

  void notice(String msg) {
    final ctx = scaffold.currentContext;
    if (!mounted || ctx == null) return;
    ScaffoldMessenger.of(ctx)
      ..clearSnackBars()
      ..showSnackBar(SnackBar(content: Text(msg)));
  }

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _chargeCtrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 900),
    );
    _rippleCtrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1800),
    );
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state != AppLifecycleState.resumed || !online) return;
    if (reconnecting) {
      reconnectTimer?.cancel();
      connect(isReconnect: true);
    } else if (socket != null) {
      try {
        sendFrame(socket!, pingType, const []);
      } catch (_) {}
    }
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    session++;
    reconnectTimer?.cancel();
    heartbeatTimer?.cancel();
    socket?.destroy();
    _chargeCtrl.dispose();
    _rippleCtrl.dispose();
    for (final c in [name, host, code, draft]) {
      c.dispose();
    }
    super.dispose();
  }

  void _onSpiralDown() {
    if (!_asciiMotion) return;
    setState(() => _holdingSpiral = true);
    _chargeCtrl.forward();
  }

  void _onSpiralUp() {
    if (!_holdingSpiral) return;
    final power = math.max(0.35, _chargeCtrl.value);
    setState(() {
      _holdingSpiral = false;
      _ripplePower = power;
    });
    _chargeCtrl.reverse();
    _rippleCtrl.forward(from: 0);
  }

  void leave([String why = '']) {
    session++;
    reconnectTimer?.cancel();
    heartbeatTimer?.cancel();
    reconnectTimer = null;
    heartbeatTimer = null;
    socket?.destroy();
    socket = null;
    if (!mounted) return;
    setState(() {
      online = joining = sending = reconnecting = updating = false;
      updateChecked = false;
      availableUpdate = null;
      reconnectAttempt = 0;
      error = why;
      room = 'ALL';
      peers = [];
      chats.clear();
      unread.clear();
      drafts.clear();
      draft.clear();
    });
  }

  void _startHeartbeat(int id, Socket s) {
    heartbeatTimer?.cancel();
    lastSeen = DateTime.now();
    heartbeatTimer = Timer.periodic(const Duration(seconds: 15), (_) {
      if (id != session || socket != s) {
        heartbeatTimer?.cancel();
        return;
      }
      if (DateTime.now().difference(lastSeen) > const Duration(seconds: 35)) {
        heartbeatTimer?.cancel();
        s.destroy();
        return;
      }
      try {
        sendFrame(s, pingType, const []);
      } catch (_) {
        heartbeatTimer?.cancel();
        s.destroy();
      }
    });
  }

  void _scheduleReconnect() {
    heartbeatTimer?.cancel();
    socket?.destroy();
    socket = null;
    if (!mounted) return;
    const steps = [1, 2, 4, 8, 10];
    final delay = steps[reconnectAttempt.clamp(0, steps.length - 1)];
    reconnectAttempt++;
    setState(() {
      reconnecting = true;
      joining = false;
      sending = false;
    });
    reconnectTimer?.cancel();
    reconnectTimer = Timer(Duration(seconds: delay), () {
      if (mounted && online && reconnecting) {
        connect(isReconnect: true);
      }
    });
  }

  Future<void> _checkForUpdate() async {
    updateChecked = true;
    final addr = host.text.trim();
    if (addr.isEmpty) return;
    try {
      final local = await updates.invokeMapMethod<String, dynamic>('version');
      final localCode = (local?['versionCode'] as num?)?.toInt() ?? 0;
      final client = HttpClient()
        ..connectionTimeout = const Duration(seconds: 4);
      try {
        final req = await client.getUrl(
          Uri.parse('http://$addr:8890/update/info'),
        );
        final res = await req.close().timeout(const Duration(seconds: 4));
        if (res.statusCode != 200) return;
        final body = await res.transform(utf8.decoder).join();
        final info = jsonDecode(body);
        if (info is! Map<String, dynamic>) return;
        final remoteCode = (info['versionCode'] as num?)?.toInt() ?? 0;
        final remoteName = info['versionName']?.toString() ?? '';
        final remoteSha = info['sha256']?.toString() ?? '';
        final remoteSize = (info['size'] as num?)?.toInt() ?? 0;
        if (mounted &&
            online &&
            remoteCode > localCode &&
            remoteName.isNotEmpty &&
            remoteSha.length == 64 &&
            remoteSize > 0) {
          setState(() => availableUpdate = info);
        }
      } finally {
        client.close(force: true);
      }
    } on MissingPluginException {
      // Running in widget tests or non-Android host.
    } catch (_) {
      // Update check is best-effort and never interrupts chat.
    }
  }

  Future<void> _installUpdate() async {
    final info = availableUpdate;
    if (info == null || updating) return;
    final addr = host.text.trim();
    setState(() => updating = true);
    try {
      final status = await updates.invokeMethod<String>('install', {
        'url': 'http://$addr:8890/update/Hermes.apk',
        'sha256': info['sha256'].toString(),
      });
      if (!mounted) return;
      if (status == 'permission_needed') {
        notice(
          "Enable 'Allow from this source' for Hermes, then tap Update again.",
        );
      }
    } on PlatformException catch (e) {
      notice(e.message ?? 'Update failed.');
    } on MissingPluginException {
      notice('In-app updates are available on Android.');
    } finally {
      if (mounted) setState(() => updating = false);
    }
  }

  bool validName() {
    me = name.text.trim();
    if (me.isEmpty ||
        me == 'ALL' ||
        me.contains(';') ||
        utf8.encode(me).length > 64) {
      setState(() => error = 'Enter a short name without semicolons.');
      return false;
    }
    return true;
  }

  Future<void> scan() async {
    if (scanning || joining || !validName()) return;
    FocusManager.instance.primaryFocus?.unfocus();
    setState(() {
      scanning = true;
      error = '';
    });
    try {
      const scanner = MethodChannel('hermes/qr');
      final raw = await scanner.invokeMethod<String>('scan');
      if (!mounted || raw == null) return;
      final invite = parseInvite(raw);
      if (invite == null) {
        setState(() => error = 'Scan the Hermes QR code shown on the laptop.');
        return;
      }
      host.text = invite.host;
      code.text = invite.token;
    } on PlatformException catch (e) {
      if (mounted) {
        setState(
          () => error =
              e.message ?? 'Camera unavailable. Enter the address manually.',
        );
      }
      return;
    } on MissingPluginException {
      if (mounted) {
        setState(
          () => error = 'Use the Android scanner or enter the laptop address.',
        );
      }
      return;
    } finally {
      if (mounted) setState(() => scanning = false);
    }
    if (mounted) await connect();
  }

  Future<void> connect({bool isReconnect = false}) async {
    if ((!isReconnect && joining) || scanning) return;
    if (!isReconnect && !validName()) return;
    final ip = InternetAddress.tryParse(host.text.trim());
    if (ip == null || ip.type != InternetAddressType.IPv4) {
      if (!isReconnect) {
        setState(() => error = 'Enter the IPv4 address shown on your laptop.');
      }
      return;
    }
    final token = code.text.trim().toUpperCase();
    if (token.isNotEmpty && !RegExp(r'^[A-Za-z0-9_-]{1,32}$').hasMatch(token)) {
      if (!isReconnect) {
        setState(
          () =>
              error = 'Room code can contain only letters, digits, - and _.',
        );
      }
      return;
    }
    if (!isReconnect) {
      FocusManager.instance.primaryFocus?.unfocus();
      setState(() {
        joining = true;
        error = '';
      });
    }
    final id = ++session;
    try {
      final s = await Socket.connect(
        ip,
        8890,
        timeout: const Duration(seconds: 6),
      );
      if (id != session) {
        s.destroy();
        return;
      }
      try {
        s.setOption(SocketOption.tcpNoDelay, true);
      } catch (_) {}
      socket = s;
      s.done.catchError((Object e) {
        if (session != id) return;
        if (online) {
          _scheduleReconnect();
        } else {
          leave('Connection lost. Join again.');
        }
      });
      final joinText = token.isEmpty ? me : '$me;$token';
      sendFrame(s, joinType, utf8.encode(joinText));
      _startHeartbeat(id, s);
      var awaitingJoin = true;
      Future.delayed(const Duration(seconds: 7), () {
        if (id == session && awaitingJoin) {
          if (online) {
            _scheduleReconnect();
          } else {
            leave('No reply from Hermes. Check the address.');
          }
        }
      });
      await for (final raw in frames(s)) {
        if (session != id) return;
        lastSeen = DateTime.now();
        if (raw.first == pingType) {
          try {
            sendFrame(s, pongType, const []);
          } catch (_) {}
          continue;
        }
        if (raw.first == pongType) continue;
        if (raw.first == joinType) {
          final names = utf8.decode(raw.sublist(1)).split(';');
          if (!names.contains(me)) continue;
          awaitingJoin = false;
          reconnectAttempt = 0;
          setState(() {
            joining = false;
            online = true;
            reconnecting = false;
            peers = names.where((n) => n != 'ALL' && n != me).toList();
          });
          if (!updateChecked) _checkForUpdate();
        } else if (raw.first == errorType) {
          final reason = utf8.decode(raw.sublist(1));
          if (joining || awaitingJoin) {
            leave(reason);
            return;
          }
          notice(reason);
        } else if (online && !awaitingJoin) {
          final msg = Message.decode(raw);
          if (msg.data != null) {
            final used = chats.values
                .expand((v) => v)
                .fold<int>(0, (a, b) => a + (b.data?.length ?? 0));
            if (used + msg.data!.length > _poolCapBytes) {
              notice('Attachment buffer full. Save files or reconnect.');
              continue;
            }
          }
          add(msg);
        }
      }
      if (id == session) {
        if (online) {
          _scheduleReconnect();
        } else {
          leave('Laptop disconnected. Join again.');
        }
      }
    } catch (e) {
      if (id == session) {
        if (online) {
          _scheduleReconnect();
        } else {
          leave(
            'Could not reach Hermes. Check the hotspot, server and address.',
          );
        }
      }
    }
  }

  void add(Message m) {
    setState(() {
      final list = chats.putIfAbsent(m.room, () => []);
      list.insert(0, m);
      if (list.length > _messageCap) list.removeLast();
      if (m.room != room) unread[m.room] = (unread[m.room] ?? 0) + 1;
    });
  }

  Future<void> send({bool attach = false}) async {
    if (sending || !active || socket == null) return;
    final id = session, target = room;
    String value = draft.text.trim();
    if (!attach && value.isEmpty) return;
    setState(() => sending = true);
    try {
      Uint8List? bytes;
      if (attach) {
        final picked = await files.invokeMapMethod<String, dynamic>('pick');
        if (picked == null || session != id) return;
        value = picked['name'] as String;
        bytes = picked['bytes'] as Uint8List;
        if (!validFile(value)) {
          notice('Use a short filename without colons or slashes.');
          return;
        }
        if (bytes.length > limit) {
          notice('Rejected: $value exceeds 10 MiB limit.');
          return;
        }
        if (target != 'ALL' && !peers.contains(target)) {
          notice('Recipient went offline.');
          return;
        }
      }
      post(socket!, target, value, bytes);
      if (!attach) draft.clear();
      add(Message(me, target, value, attachment: attach));
      await socket!.flush();
    } on PlatformException catch (e) {
      notice(e.message ?? 'Cannot read file.');
    } catch (e) {
      notice('Could not send. Check the connection.');
    } finally {
      if (session == id) setState(() => sending = false);
    }
  }

  Future<void> save(Message m) async {
    try {
      final ok = await files.invokeMethod<bool>('save', {
        'name': m.text,
        'bytes': m.data,
      });
      if (mounted && ok == true) {
        setState(() => m.data = null);
        notice('File saved.');
      }
    } catch (e) {
      notice('Could not save the file.');
    }
  }

  void _openDisplaySettings(BuildContext sheetContext) {
    showModalBottomSheet<void>(
      context: sheetContext,
      backgroundColor: Colors.transparent,
      isScrollControlled: true,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setSheetState) {
          return _DisplaySheet(
            mode: _mode,
            asciiMotion: _asciiMotion,
            onModeChanged: (next) {
              setState(() => _mode = next);
              setSheetState(() {});
            },
            onAsciiChanged: (next) {
              setState(() {
                _asciiMotion = next;
                if (!next) {
                  _holdingSpiral = false;
                  _chargeCtrl.value = 0;
                  _rippleCtrl.value = 0;
                }
              });
              setSheetState(() {});
            },
          );
        },
      ),
    );
  }

  Widget _orangeDot({double size = 5}) => Container(
    width: size,
    height: size,
    decoration: const BoxDecoration(color: _caAccent, shape: BoxShape.circle),
  );

  Widget _displaySettingsIcon(Color color) => SizedBox(
    width: 18,
    height: 18,
    child: CustomPaint(painter: _SlidersIconPainter(color: color)),
  );

  Widget _spiralHeaderBand(BuildContext ctx) {
    return Listener(
      behavior: HitTestBehavior.opaque,
      onPointerDown: (e) {
        // Ignore taps starting inside the right-hand Display Settings button.
        final box = ctx.findRenderObject() as RenderBox?;
        final w = box?.size.width ?? 360;
        if (e.localPosition.dx > w - 68 && e.localPosition.dy < 68) return;
        _onSpiralDown();
      },
      onPointerUp: (_) => _onSpiralUp(),
      onPointerCancel: (_) => _onSpiralUp(),
      child: SizedBox(
        height: 156,
        width: double.infinity,
        child: Stack(
          fit: StackFit.expand,
          clipBehavior: Clip.hardEdge,
          children: [
            AnimatedBuilder(
              animation: Listenable.merge([_chargeCtrl, _rippleCtrl]),
              builder: (_, _) => CustomPaint(
                painter: _HermesSpiralPainter(
                  charge: _chargeCtrl.value,
                  rippleProgress: _rippleCtrl.value,
                  ripplePower: _ripplePower,
                ),
              ),
            ),
            const IgnorePointer(
              child: DecoratedBox(
                decoration: BoxDecoration(
                  gradient: LinearGradient(
                    begin: Alignment.topCenter,
                    end: Alignment.bottomCenter,
                    colors: [
                      Color(0x40232323),
                      Color(0x00232323),
                      Color(0xcc232323),
                    ],
                    stops: [0.0, 0.45, 1.0],
                  ),
                ),
              ),
            ),
            Positioned(
              top: 12,
              left: 16,
              right: 16,
              child: Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Container(
                    height: 44,
                    padding: const EdgeInsets.symmetric(horizontal: 12),
                    decoration: BoxDecoration(
                      color: _caDim.withValues(alpha: 0.9),
                      borderRadius: BorderRadius.circular(6),
                      border: Border.all(
                        color: Colors.white.withValues(alpha: 0.1),
                      ),
                    ),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        const SizedBox(
                          width: 16,
                          height: 12,
                          child: CustomPaint(painter: _HermesWingPainter()),
                        ),
                        const SizedBox(width: 8),
                        Text('8890', style: _mono(size: 12, color: _caPaper)),
                      ],
                    ),
                  ),
                  Material(
                    color: _caDim.withValues(alpha: 0.9),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(6),
                      side: BorderSide(
                        color: Colors.white.withValues(alpha: 0.15),
                      ),
                    ),
                    child: InkWell(
                      borderRadius: BorderRadius.circular(6),
                      onTap: () => _openDisplaySettings(ctx),
                      child: SizedBox(
                        width: 44,
                        height: 44,
                        child: Center(child: _displaySettingsIcon(_caPaper)),
                      ),
                    ),
                  ),
                ],
              ),
            ),
            Positioned(
              bottom: 10,
              left: 16,
              child: IgnorePointer(
                child: Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 8,
                    vertical: 4,
                  ),
                  decoration: BoxDecoration(
                    color: _caDim.withValues(alpha: 0.9),
                    borderRadius: BorderRadius.circular(4),
                    border: Border.all(
                      color: Colors.white.withValues(alpha: 0.1),
                    ),
                  ),
                  child: Text(
                    'Hermes TCP',
                    style: _mono(
                      size: 12,
                      color: _caPaper.withValues(alpha: 0.78),
                      height: 1,
                    ),
                  ),
                ),
              ),
            ),
            Positioned(
              bottom: 10,
              right: 12,
              child: IgnorePointer(
                child: AnimatedBuilder(
                  animation: _chargeCtrl,
                  builder: (_, _) {
                    final charging = _holdingSpiral;
                    final label = charging
                        ? (_chargeCtrl.value >= 0.88
                              ? 'Release'
                              : 'Keep holding')
                        : 'Tap & hold';
                    return Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 8,
                        vertical: 4,
                      ),
                      decoration: BoxDecoration(
                        color: _caDim.withValues(alpha: 0.92),
                        borderRadius: BorderRadius.circular(4),
                        border: Border.all(
                          color: charging
                              ? _caAccent.withValues(alpha: 0.5)
                              : Colors.white.withValues(alpha: 0.14),
                        ),
                      ),
                      child: Text(
                        label,
                        style: _mono(
                          size: 12,
                          color: charging ? _caAccent : _caPaper,
                          height: 1,
                        ),
                      ),
                    );
                  },
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _splitQrButton() {
    final disabled = joining || scanning;
    return Opacity(
      opacity: disabled ? 0.55 : 1,
      child: Material(
        color: Colors.transparent,
        child: InkWell(
          borderRadius: BorderRadius.circular(6),
          onTap: disabled ? null : scan,
          child: SizedBox(
            height: 52,
            width: double.infinity,
            child: Stack(
              children: [
                Positioned.fill(
                  child: DecoratedBox(
                    decoration: BoxDecoration(
                      color: p.ctaBg,
                      borderRadius: BorderRadius.circular(6),
                    ),
                  ),
                ),
                Positioned.fill(
                  child: IgnorePointer(
                    child: CustomPaint(
                      painter: _SplitNotchPainter(notchColor: p.bg),
                    ),
                  ),
                ),
                Center(
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(
                        Icons.qr_code_scanner_rounded,
                        size: 16,
                        color: p.ctaFg,
                      ),
                      const SizedBox(width: 10),
                      Text(
                        joining ? 'Connecting...' : 'Scan laptop QR',
                        style: _mono(
                          size: 12,
                          color: p.ctaFg,
                          letterSpacing: 0.6,
                        ),
                      ),
                    ],
                  ),
                ),
                Positioned(top: 7, right: 7, child: _orangeDot()),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _fieldLabel(String label) => Text(
    label,
    style: _mono(size: 12, color: p.fg, letterSpacing: 0.6),
  );

  Widget _loginScreen(BuildContext ctx) {
    final barOverlay = SystemUiOverlayStyle(
      statusBarColor: p.statusBg,
      statusBarIconBrightness: Brightness.light,
      statusBarBrightness: Brightness.dark,
    );
    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: barOverlay,
      child: Scaffold(
        key: scaffold,
        backgroundColor: p.bg,
        body: Column(
          children: [
            ColoredBox(
              color: p.statusBg,
              child: const SafeArea(bottom: false, child: SizedBox(width: double.infinity)),
            ),
            Expanded(
              child: SafeArea(
                top: false,
                child: Column(
                  children: [
                    _spiralHeaderBand(ctx),
                    Expanded(
                      child: SingleChildScrollView(
                        padding: const EdgeInsets.fromLTRB(20, 22, 20, 16),
                        child: Center(
                          child: ConstrainedBox(
                            constraints: const BoxConstraints(maxWidth: 420),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  'LOCAL LAN · PORT 8890',
                                  style: _mono(
                                    size: 12,
                                    color: p.muted,
                                    letterSpacing: 0.72,
                                  ),
                                ),
                                const SizedBox(height: 10),
                                Text(
                                  'Join local room.',
                                  style: _sans(
                                    size: 32,
                                    weight: FontWeight.w500,
                                    color: p.fg,
                                    height: 1.02,
                                    letterSpacing: -0.96,
                                  ),
                                ),
                                const SizedBox(height: 10),
                                Text(
                                  'Connect to the laptop hotspot Wi-Fi, then scan the QR code or enter its private IPv4 address.',
                                  style: _sans(
                                    size: 14,
                                    color: p.muted,
                                    height: 1.5,
                                  ),
                                ),
                                const SizedBox(height: 22),
                                _fieldLabel('DISPLAY NAME'),
                                const SizedBox(height: 6),
                                TextField(
                                  controller: name,
                                  enabled: !joining,
                                  textInputAction: TextInputAction.next,
                                  style: _mono(size: 14, color: p.fg),
                                  decoration: const InputDecoration(
                                    hintText: 'Your name',
                                  ),
                                ),
                                const SizedBox(height: 14),
                                _fieldLabel('HOST IPV4'),
                                const SizedBox(height: 6),
                                TextField(
                                  controller: host,
                                  enabled: !joining && !scanning,
                                  keyboardType:
                                      const TextInputType.numberWithOptions(
                                        decimal: true,
                                      ),
                                  textInputAction: TextInputAction.next,
                                  style: _mono(size: 14, color: p.fg),
                                  decoration: InputDecoration(
                                    hintText: '192.168.43.125',
                                    suffixIcon: IconButton(
                                      tooltip: 'Join chat',
                                      onPressed: joining || scanning
                                          ? null
                                          : connect,
                                      icon: Icon(
                                        Icons.arrow_forward_rounded,
                                        color: p.fg,
                                        size: 20,
                                      ),
                                    ),
                                  ),
                                ),
                                const SizedBox(height: 14),
                                _fieldLabel('ROOM CODE (OPTIONAL)'),
                                const SizedBox(height: 6),
                                TextField(
                                  controller: code,
                                  enabled: !joining && !scanning,
                                  textCapitalization:
                                      TextCapitalization.characters,
                                  onSubmitted: (_) => connect(),
                                  style: _mono(size: 14, color: p.fg),
                                  decoration: const InputDecoration(
                                    hintText: 'Shown on laptop',
                                  ),
                                ),
                                if (error.isNotEmpty) ...[
                                  const SizedBox(height: 10),
                                  Text(
                                    error,
                                    style: _mono(size: 12, color: _caAccent),
                                  ),
                                ],
                                const SizedBox(height: 20),
                                _splitQrButton(),
                                const SizedBox(height: 10),
                                SizedBox(
                                  height: 48,
                                  width: double.infinity,
                                  child: TextButton(
                                    style: TextButton.styleFrom(
                                      backgroundColor: p.secondaryBg,
                                      foregroundColor: p.secondaryFg,
                                      shape: RoundedRectangleBorder(
                                        borderRadius: BorderRadius.circular(6),
                                      ),
                                    ),
                                    onPressed: joining || scanning
                                        ? null
                                        : connect,
                                    child: Text(
                                      'CONNECT',
                                      style: _mono(
                                        size: 12,
                                        color: p.secondaryFg,
                                        letterSpacing: 0.6,
                                      ),
                                    ),
                                  ),
                                ),
                                const SizedBox(height: 14),
                                Center(
                                  child: Text(
                                    'No internet needed · 0x01 text · 0x02 file',
                                    style: _mono(size: 12, color: p.muted),
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _drawerTile(String n, {required bool isOnline}) {
    final selected = n == room;
    final count = unread[n] ?? 0;
    final label = n == 'ALL' ? 'GROUP CHAT' : n;
    return Padding(
      padding: const EdgeInsets.only(bottom: 4),
      child: Material(
        color: selected
            ? Colors.white.withValues(alpha: 0.1)
            : Colors.transparent,
        borderRadius: BorderRadius.circular(6),
        child: InkWell(
          borderRadius: BorderRadius.circular(6),
          onTap: () {
            scaffold.currentState?.closeDrawer();
            setState(() {
              drafts[room] = draft.text;
              room = n;
              unread[n] = 0;
              draft.text = drafts[n] ?? '';
            });
          },
          child: SizedBox(
            height: 48,
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 12),
              child: Row(
                children: [
                  Container(
                    width: 2,
                    height: 14,
                    decoration: BoxDecoration(
                      color: selected ? _caAccent : Colors.transparent,
                      borderRadius: BorderRadius.circular(2),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Text(
                      label,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: _mono(
                        size: n == 'ALL' ? 12 : 13,
                        letterSpacing: n == 'ALL' ? 0.5 : 0,
                        color: selected
                            ? _caPaper
                            : _caPaper.withValues(alpha: 0.72),
                      ),
                    ),
                  ),
                  if (count > 0) ...[
                    Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 6,
                        vertical: 2,
                      ),
                      decoration: BoxDecoration(
                        color: _caAccent,
                        borderRadius: BorderRadius.circular(4),
                      ),
                      child: Text(
                        '$count',
                        style: _mono(
                          size: 11,
                          color: _caOled,
                          weight: FontWeight.w600,
                        ),
                      ),
                    ),
                    const SizedBox(width: 8),
                  ],
                  if (n == 'ALL')
                    Text(
                      '${peers.length} live',
                      style: _mono(
                        size: 12,
                        color: _caPaper.withValues(alpha: 0.55),
                      ),
                    )
                  else
                    Container(
                      width: 5,
                      height: 5,
                      decoration: BoxDecoration(
                        shape: BoxShape.circle,
                        color: isOnline
                            ? _caAccent
                            : Colors.white.withValues(alpha: 0.25),
                      ),
                    ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _drawer() {
    final offlinePeers = chats.keys
        .where((n) => n != 'ALL' && !peers.contains(n))
        .toList();
    return Drawer(
      backgroundColor: _caCharcoal,
      surfaceTintColor: Colors.transparent,
      shape: const RoundedRectangleBorder(),
      width: math.min(296, MediaQuery.sizeOf(context).width * 0.82),
      child: Stack(
        children: [
          SafeArea(
            child: Padding(
              padding: const EdgeInsets.only(right: 6),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Container(
                    width: double.infinity,
                    padding: const EdgeInsets.fromLTRB(20, 24, 20, 18),
                    decoration: BoxDecoration(
                      border: Border(
                        bottom: BorderSide(
                          color: Colors.white.withValues(alpha: 0.1),
                        ),
                      ),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            Text(
                              'CONNECTED HOST',
                              style: _mono(
                                size: 12,
                                color: _caPaper.withValues(alpha: 0.5),
                                letterSpacing: 0.6,
                              ),
                            ),
                            _orangeDot(),
                          ],
                        ),
                        const SizedBox(height: 6),
                        Text(
                          '${host.text.trim()}:8890',
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: _mono(size: 15, color: _caPaper),
                        ),
                        const SizedBox(height: 4),
                        Text(
                          'You: $me',
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: _mono(
                            size: 12,
                            color: _caPaper.withValues(alpha: 0.55),
                          ),
                        ),
                      ],
                    ),
                  ),
                  Expanded(
                    child: ListView(
                      padding: const EdgeInsets.fromLTRB(12, 12, 12, 12),
                      children: [
                        _drawerTile('ALL', isOnline: peers.isNotEmpty),
                        Padding(
                          padding: const EdgeInsets.fromLTRB(12, 16, 12, 6),
                          child: Text(
                            'PEERS',
                            style: _mono(
                              size: 12,
                              color: _caPaper.withValues(alpha: 0.45),
                              letterSpacing: 0.6,
                            ),
                          ),
                        ),
                        ...peers.map((n) => _drawerTile(n, isOnline: true)),
                        if (offlinePeers.isNotEmpty) ...[
                          Padding(
                            padding: const EdgeInsets.fromLTRB(12, 16, 12, 6),
                            child: Text(
                              'OFFLINE',
                              style: _mono(
                                size: 12,
                                color: _caPaper.withValues(alpha: 0.45),
                                letterSpacing: 0.6,
                              ),
                            ),
                          ),
                          ...offlinePeers.map(
                            (n) => _drawerTile(n, isOnline: false),
                          ),
                        ],
                      ],
                    ),
                  ),
                  Container(
                    width: double.infinity,
                    padding: const EdgeInsets.fromLTRB(16, 14, 16, 16),
                    decoration: BoxDecoration(
                      border: Border(
                        top: BorderSide(
                          color: Colors.white.withValues(alpha: 0.1),
                        ),
                      ),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          '0x01 text · 0x02 file · 10 MiB',
                          style: _mono(
                            size: 12,
                            color: _caPaper.withValues(alpha: 0.45),
                          ),
                        ),
                        const SizedBox(height: 12),
                        SizedBox(
                          height: 48,
                          width: double.infinity,
                          child: OutlinedButton(
                            style: OutlinedButton.styleFrom(
                              foregroundColor: _caPaper,
                              side: BorderSide(
                                color: Colors.white.withValues(alpha: 0.2),
                              ),
                              shape: RoundedRectangleBorder(
                                borderRadius: BorderRadius.circular(6),
                              ),
                            ),
                            onPressed: () {
                              scaffold.currentState?.closeDrawer();
                              leave();
                            },
                            child: Text(
                              'DISCONNECT',
                              style: _mono(
                                size: 12,
                                color: _caPaper,
                                letterSpacing: 0.6,
                              ),
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
          ),
          const Positioned(
            top: 0,
            right: 0,
            bottom: 0,
            width: 6,
            child: IgnorePointer(
              child: CustomPaint(painter: _DitherEdgePainter()),
            ),
          ),
        ],
      ),
    );
  }

  String _clock(DateTime t) =>
      '${t.hour.toString().padLeft(2, '0')}:${t.minute.toString().padLeft(2, '0')}';

  Widget _bubble(Message m) {
    final mine = m.sender == me;
    final canSave = m.attachment && m.data != null;
    final actionText = mine ? 'Sent' : (canSave ? 'Save' : 'Saved');
    return Padding(
      padding: const EdgeInsets.only(bottom: 14),
      child: Column(
        crossAxisAlignment:
            mine ? CrossAxisAlignment.end : CrossAxisAlignment.start,
        children: [
          Padding(
            padding: const EdgeInsets.only(bottom: 4),
            child: Text(
              '${m.sender} · ${_clock(m.time)}',
              style: _mono(size: 12, color: p.muted),
            ),
          ),
          Container(
            constraints: BoxConstraints(
              maxWidth: MediaQuery.sizeOf(context).width * 0.85,
            ),
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
            decoration: BoxDecoration(
              color: mine ? p.bubbleMeBg : p.card,
              borderRadius: BorderRadius.circular(10),
              border: mine ? null : Border.all(color: p.line),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisSize: MainAxisSize.min,
              children: [
                if (m.attachment)
                  Material(
                    color: _caDim,
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(6),
                      side: BorderSide(
                        color: Colors.white.withValues(alpha: 0.1),
                      ),
                    ),
                    child: InkWell(
                      borderRadius: BorderRadius.circular(6),
                      onTap: canSave ? () => save(m) : null,
                      child: SizedBox(
                        height: 48,
                        width: double.infinity,
                        child: Padding(
                          padding: const EdgeInsets.symmetric(horizontal: 12),
                          child: Row(
                            children: [
                              Expanded(
                                child: Text(
                                  m.text,
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  style: _mono(size: 12, color: _caPaper),
                                ),
                              ),
                              const SizedBox(width: 10),
                              if (!canSave && !mine) ...[
                                Icon(
                                  Icons.check,
                                  size: 14,
                                  color: _caPaper.withValues(alpha: 0.65),
                                ),
                                const SizedBox(width: 4),
                              ],
                              Text(
                                actionText,
                                style: _mono(
                                  size: 12,
                                  color: canSave
                                      ? _caAccent
                                      : _caPaper.withValues(alpha: 0.65),
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                  )
                else
                  Text(
                    m.text,
                    style: _sans(
                      size: 14,
                      color: mine ? p.bubbleMeFg : p.fg,
                      height: 1.45,
                    ),
                  ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _chatScreen(BuildContext ctx) {
    final list = chats[room] ?? [];
    final hasUnread = unread.values.any((n) => n > 0);
    final barOverlay = SystemUiOverlayStyle(
      statusBarColor: p.statusBg,
      statusBarIconBrightness: Brightness.light,
      statusBarBrightness: Brightness.dark,
    );
    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: barOverlay,
      child: Scaffold(
        key: scaffold,
        backgroundColor: p.bg,
        drawer: _drawer(),
        body: Column(
          children: [
            ColoredBox(
              color: p.statusBg,
              child: const SafeArea(bottom: false, child: SizedBox(width: double.infinity)),
            ),
            Container(
              height: 56,
              padding: const EdgeInsets.symmetric(horizontal: 8),
              decoration: BoxDecoration(
                color: p.bg,
                border: Border(bottom: BorderSide(color: p.line)),
              ),
              child: Row(
                children: [
                  Material(
                    color: Colors.transparent,
                    child: InkWell(
                      borderRadius: BorderRadius.circular(6),
                      onTap: () => scaffold.currentState?.openDrawer(),
                      child: SizedBox(
                        width: 48,
                        height: 48,
                        child: Stack(
                          children: [
                            Center(
                              child: Icon(Icons.menu, size: 20, color: p.fg),
                            ),
                            Positioned(
                              top: 11,
                              right: 10,
                              child: _orangeDot(size: hasUnread ? 6 : 5),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(width: 4),
                  Expanded(
                    child: Column(
                      mainAxisAlignment: MainAxisAlignment.center,
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          title(room),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: _sans(
                            size: 15,
                            weight: FontWeight.w500,
                            color: p.fg,
                            height: 1.15,
                            letterSpacing: -0.15,
                          ),
                        ),
                        Text(
                          reconnecting
                              ? 'Reconnecting...'
                              : room == 'ALL'
                              ? '${peers.length + 1} online · 8890'
                              : active
                              ? 'Online · direct'
                              : 'Offline · direct',
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: _mono(
                            size: 12,
                            color: reconnecting ? _caAccent : p.muted,
                            height: 1.2,
                          ),
                        ),
                      ],
                    ),
                  ),
                  Material(
                    color: Colors.transparent,
                    child: InkWell(
                      borderRadius: BorderRadius.circular(6),
                      onTap: () => _openDisplaySettings(ctx),
                      child: SizedBox(
                        width: 48,
                        height: 48,
                        child: Center(child: _displaySettingsIcon(p.fg)),
                      ),
                    ),
                  ),
                ],
              ),
            ),
            if (reconnecting)
              Container(
                width: double.infinity,
                padding: const EdgeInsets.symmetric(
                  horizontal: 14,
                  vertical: 6,
                ),
                decoration: BoxDecoration(
                  color: _caDim,
                  border: Border(
                    bottom: BorderSide(
                      color: _caAccent.withValues(alpha: 0.4),
                    ),
                  ),
                ),
                child: Row(
                  children: [
                    _orangeDot(),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        'Connection lost · Reconnecting...',
                        style: _mono(size: 12, color: _caAccent),
                      ),
                    ),
                    TextButton(
                      onPressed: () {
                        reconnectTimer?.cancel();
                        connect(isReconnect: true);
                      },
                      child: Text(
                        'Retry',
                        style: _mono(size: 12, color: _caPaper),
                      ),
                    ),
                    TextButton(
                      onPressed: () => leave(),
                      child: Text(
                        'Leave',
                        style: _mono(
                          size: 12,
                          color: _caPaper.withValues(alpha: 0.65),
                        ),
                      ),
                    ),
                  ],
                ),
              )
            else if (availableUpdate != null)
              Container(
                width: double.infinity,
                padding: const EdgeInsets.symmetric(
                  horizontal: 14,
                  vertical: 6,
                ),
                decoration: BoxDecoration(
                  color: _caDim,
                  border: Border(
                    bottom: BorderSide(
                      color: Colors.white.withValues(alpha: 0.14),
                    ),
                  ),
                ),
                child: Row(
                  children: [
                    const Icon(
                      Icons.system_update_rounded,
                      color: _caAccent,
                      size: 18,
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        'Update v${availableUpdate!['versionName']} (${(((availableUpdate!['size'] as num?)?.toDouble() ?? 0) / (1024 * 1024)).toStringAsFixed(1)} MB)',
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: _mono(size: 12, color: _caPaper),
                      ),
                    ),
                    updating
                        ? const SizedBox(
                            width: 16,
                            height: 16,
                            child: CircularProgressIndicator(
                              strokeWidth: 2,
                              color: _caAccent,
                            ),
                          )
                        : TextButton(
                            onPressed: _installUpdate,
                            child: Text(
                              'Update',
                              style: _mono(size: 12, color: _caAccent),
                            ),
                          ),
                    IconButton(
                      tooltip: 'Dismiss',
                      icon: Icon(
                        Icons.close,
                        size: 18,
                        color: _caPaper.withValues(alpha: 0.65),
                      ),
                      onPressed: () => setState(() => availableUpdate = null),
                    ),
                  ],
                ),
              ),
            Expanded(
              child: list.isEmpty
                  ? Center(
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          _orangeDot(),
                          const SizedBox(width: 8),
                          Text(
                            active
                                ? 'Start the conversation'
                                : 'Waiting for someone to join',
                            style: _mono(size: 12, color: p.muted),
                          ),
                        ],
                      ),
                    )
                  : ListView.builder(
                      key: ValueKey(room),
                      reverse: true,
                      padding: const EdgeInsets.symmetric(
                        horizontal: 16,
                        vertical: 18,
                      ),
                      itemCount: list.length,
                      itemBuilder: (_, i) => _bubble(list[i]),
                    ),
            ),
            Container(
              decoration: BoxDecoration(
                color: p.barBg,
                border: Border(top: BorderSide(color: p.line)),
              ),
              child: SafeArea(
                top: false,
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(12, 10, 12, 12),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.end,
                    children: [
                      Material(
                        color: p.card,
                        shape: CircleBorder(side: BorderSide(color: p.line)),
                        child: IconButton(
                          tooltip: 'Attach file',
                          constraints: const BoxConstraints.tightFor(
                            width: 48,
                            height: 48,
                          ),
                          onPressed: active && !sending
                              ? () => send(attach: true)
                              : null,
                          icon: Icon(
                            Icons.attach_file_rounded,
                            size: 20,
                            color: active && !sending ? p.fg : p.muted,
                          ),
                        ),
                      ),
                      const SizedBox(width: 10),
                      Expanded(
                        child: TextField(
                          controller: draft,
                          enabled: active,
                          maxLength: 4096,
                          minLines: 1,
                          maxLines: 4,
                          style: _sans(size: 14, color: p.fg),
                          decoration: InputDecoration(
                            counterText: '',
                            hintText: 'Message...',
                            hintStyle: _sans(size: 14, color: p.muted),
                            contentPadding: const EdgeInsets.symmetric(
                              horizontal: 16,
                              vertical: 13,
                            ),
                            border: OutlineInputBorder(
                              borderRadius: BorderRadius.circular(24),
                              borderSide: BorderSide(color: p.line),
                            ),
                            enabledBorder: OutlineInputBorder(
                              borderRadius: BorderRadius.circular(24),
                              borderSide: BorderSide(color: p.line),
                            ),
                            disabledBorder: OutlineInputBorder(
                              borderRadius: BorderRadius.circular(24),
                              borderSide: BorderSide(color: p.line),
                            ),
                            focusedBorder: OutlineInputBorder(
                              borderRadius: BorderRadius.circular(24),
                              borderSide: const BorderSide(color: _caAccent),
                            ),
                          ),
                        ),
                      ),
                      const SizedBox(width: 10),
                      Material(
                        color: active && !sending
                            ? p.sendBg
                            : p.sendBg.withValues(alpha: 0.4),
                        shape: const CircleBorder(),
                        child: IconButton(
                          tooltip: 'Send',
                          constraints: const BoxConstraints.tightFor(
                            width: 48,
                            height: 48,
                          ),
                          onPressed: active && !sending ? () => send() : null,
                          icon: sending
                              ? SizedBox(
                                  width: 18,
                                  height: 18,
                                  child: CircularProgressIndicator(
                                    strokeWidth: 2,
                                    color: p.sendFg,
                                  ),
                                )
                              : Icon(
                                  Icons.send_rounded,
                                  size: 18,
                                  color: p.sendFg,
                                ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Hermes',
      debugShowCheckedModeBanner: false,
      theme: _buildTheme(p),
      home: Builder(
        builder: (ctx) => online ? _chatScreen(ctx) : _loginScreen(ctx),
      ),
    );
  }
}

class _DisplaySheet extends StatelessWidget {
  final _DisplayMode mode;
  final bool asciiMotion;
  final ValueChanged<_DisplayMode> onModeChanged;
  final ValueChanged<bool> onAsciiChanged;

  const _DisplaySheet({
    required this.mode,
    required this.asciiMotion,
    required this.onModeChanged,
    required this.onAsciiChanged,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: BoxDecoration(
        color: _caCharcoal,
        borderRadius: const BorderRadius.vertical(top: Radius.circular(18)),
        border: Border(
          top: BorderSide(color: Colors.white.withValues(alpha: 0.1)),
        ),
      ),
      child: SafeArea(
        top: false,
        child: Padding(
          padding: const EdgeInsets.fromLTRB(20, 14, 20, 20),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Center(
                child: Container(
                  width: 40,
                  height: 4,
                  decoration: BoxDecoration(
                    color: Colors.white.withValues(alpha: 0.2),
                    borderRadius: BorderRadius.circular(2),
                  ),
                ),
              ),
              const SizedBox(height: 16),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text(
                    'DISPLAY SETTINGS',
                    style: _mono(
                      size: 12,
                      color: _caPaper,
                      letterSpacing: 0.6,
                    ),
                  ),
                  Text(
                    _Palette.of(mode).label,
                    style: _mono(size: 12, color: _caAccent),
                  ),
                ],
              ),
              const SizedBox(height: 16),
              Row(
                children: [
                  Expanded(
                    child: _ModeSwatch(
                      label: 'Paper',
                      selected: mode == _DisplayMode.paper,
                      bg: _caPaper,
                      fg: _caCharcoal,
                      cardBg: const Color(0xffffffff),
                      barColor: const Color(0x40232323),
                      bubbleColor: _caCharcoal,
                      onTap: () => onModeChanged(_DisplayMode.paper),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: _ModeSwatch(
                      label: 'Charcoal',
                      selected: mode == _DisplayMode.charcoal,
                      bg: _caCharcoal,
                      fg: _caPaper,
                      cardBg: _caDim,
                      barColor: const Color(0x4dffffff),
                      bubbleColor: _caPaper,
                      onTap: () => onModeChanged(_DisplayMode.charcoal),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: _ModeSwatch(
                      label: 'AMOLED',
                      selected: mode == _DisplayMode.oled,
                      bg: _caOled,
                      fg: _caPaper,
                      cardBg: const Color(0xff0c0c0c),
                      barColor: const Color(0x40ffffff),
                      bubbleColor: _caPaper,
                      onTap: () => onModeChanged(_DisplayMode.oled),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 14),
              Material(
                color: _caDim,
                borderRadius: BorderRadius.circular(8),
                child: InkWell(
                  borderRadius: BorderRadius.circular(8),
                  onTap: () => onAsciiChanged(!asciiMotion),
                  child: SizedBox(
                    height: 48,
                    child: Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 16),
                      child: Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Text(
                            'ASCII motion',
                            style: _mono(size: 12, color: _caPaper),
                          ),
                          AnimatedContainer(
                            duration: const Duration(milliseconds: 220),
                            width: 44,
                            height: 26,
                            padding: const EdgeInsets.all(3),
                            decoration: BoxDecoration(
                              color: asciiMotion ? _caAccent : _caMuted,
                              borderRadius: BorderRadius.circular(999),
                            ),
                            child: AnimatedAlign(
                              duration: const Duration(milliseconds: 240),
                              curve: Curves.easeOutCubic,
                              alignment: asciiMotion
                                  ? Alignment.centerRight
                                  : Alignment.centerLeft,
                              child: Container(
                                width: 20,
                                height: 20,
                                decoration: const BoxDecoration(
                                  color: _caPaper,
                                  shape: BoxShape.circle,
                                ),
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
              ),
              const SizedBox(height: 14),
              SizedBox(
                height: 48,
                child: OutlinedButton(
                  style: OutlinedButton.styleFrom(
                    foregroundColor: _caPaper,
                    side: BorderSide(
                      color: Colors.white.withValues(alpha: 0.2),
                    ),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(6),
                    ),
                  ),
                  onPressed: () => Navigator.of(context).pop(),
                  child: Text(
                    'DONE',
                    style: _mono(
                      size: 12,
                      color: _caPaper,
                      letterSpacing: 0.6,
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _ModeSwatch extends StatelessWidget {
  final String label;
  final bool selected;
  final Color bg;
  final Color fg;
  final Color cardBg;
  final Color barColor;
  final Color bubbleColor;
  final VoidCallback onTap;

  const _ModeSwatch({
    required this.label,
    required this.selected,
    required this.bg,
    required this.fg,
    required this.cardBg,
    required this.barColor,
    required this.bubbleColor,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return Material(
      color: bg,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(8),
        side: BorderSide(
          color: selected ? _caAccent : Colors.white.withValues(alpha: 0.2),
          width: selected ? 2 : 1,
        ),
      ),
      child: InkWell(
        borderRadius: BorderRadius.circular(8),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.all(10),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Container(
                height: 48,
                padding: const EdgeInsets.all(6),
                decoration: BoxDecoration(
                  color: cardBg,
                  borderRadius: BorderRadius.circular(4),
                  border: Border.all(
                    color: fg.withValues(alpha: 0.15),
                  ),
                ),
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    FractionallySizedBox(
                      widthFactor: 0.6,
                      child: Container(
                        height: 6,
                        decoration: BoxDecoration(
                          color: barColor,
                          borderRadius: BorderRadius.circular(3),
                        ),
                      ),
                    ),
                    Align(
                      alignment: Alignment.centerRight,
                      child: FractionallySizedBox(
                        widthFactor: 0.75,
                        child: Container(
                          height: 6,
                          decoration: BoxDecoration(
                            color: bubbleColor,
                            borderRadius: BorderRadius.circular(3),
                          ),
                        ),
                      ),
                    ),
                    Row(
                      children: [
                        Expanded(
                          child: Container(
                            height: 6,
                            decoration: BoxDecoration(
                              color: barColor.withValues(alpha: 0.5),
                              borderRadius: BorderRadius.circular(3),
                            ),
                          ),
                        ),
                        const SizedBox(width: 4),
                        Container(
                          width: 5,
                          height: 5,
                          decoration: const BoxDecoration(
                            color: _caAccent,
                            shape: BoxShape.circle,
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 8),
              Text(
                label,
                textAlign: TextAlign.center,
                style: _mono(size: 12, color: fg),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _HermesWingPainter extends CustomPainter {
  const _HermesWingPainter();

  @override
  void paint(Canvas canvas, Size size) {
    final sx = size.width / 120.0;
    final sy = size.height / 80.0;
    const pts = [
      [6.0, 9.0],
      [46.0, 16.0],
      [49.0, 34.0],
      [71.0, 34.0],
      [74.0, 16.0],
      [114.0, 9.0],
      [104.0, 22.0],
      [86.0, 25.0],
      [77.0, 69.0],
      [65.0, 74.0],
      [69.0, 46.0],
      [51.0, 46.0],
      [55.0, 74.0],
      [43.0, 69.0],
      [34.0, 25.0],
      [16.0, 22.0],
    ];
    final path = Path()..moveTo(pts.first[0] * sx, pts.first[1] * sy);
    for (var i = 1; i < pts.length; i++) {
      path.lineTo(pts[i][0] * sx, pts[i][1] * sy);
    }
    path.close();
    canvas.drawPath(path, Paint()..color = _caPaper);
  }

  @override
  bool shouldRepaint(covariant _HermesWingPainter oldDelegate) => false;
}

class _SlidersIconPainter extends CustomPainter {
  final Color color;
  const _SlidersIconPainter({required this.color});

  @override
  void paint(Canvas canvas, Size size) {
    final sx = size.width / 24.0;
    final sy = size.height / 24.0;
    final stroke = Paint()
      ..color = color
      ..strokeWidth = 2.0 * sx
      ..strokeCap = StrokeCap.round;
    canvas.drawLine(Offset(4 * sx, 6 * sy), Offset(20 * sx, 6 * sy), stroke);
    canvas.drawLine(Offset(4 * sx, 12 * sy), Offset(20 * sx, 12 * sy), stroke);
    canvas.drawLine(Offset(4 * sx, 18 * sy), Offset(20 * sx, 18 * sy), stroke);
    canvas.drawCircle(
      Offset(9 * sx, 6 * sy),
      2.2 * sx,
      Paint()..color = _caAccent,
    );
    canvas.drawCircle(
      Offset(15 * sx, 12 * sy),
      2.2 * sx,
      Paint()..color = color,
    );
    canvas.drawCircle(
      Offset(11 * sx, 18 * sy),
      2.2 * sx,
      Paint()..color = color,
    );
  }

  @override
  bool shouldRepaint(covariant _SlidersIconPainter oldDelegate) =>
      oldDelegate.color != color;
}

class _SplitNotchPainter extends CustomPainter {
  final Color notchColor;
  const _SplitNotchPainter({required this.notchColor});

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()..color = notchColor;
    final x = size.width * 0.42;
    canvas.drawCircle(Offset(x, 0), 3.5, paint);
    canvas.drawCircle(Offset(x, size.height), 3.5, paint);
  }

  @override
  bool shouldRepaint(covariant _SplitNotchPainter oldDelegate) =>
      oldDelegate.notchColor != notchColor;
}

class _DitherEdgePainter extends CustomPainter {
  const _DitherEdgePainter();

  @override
  void paint(Canvas canvas, Size size) {
    canvas.drawRect(
      Offset.zero & size,
      Paint()..color = _caOled,
    );
    final speck = Paint()..color = Colors.white.withValues(alpha: 0.22);
    const cell = 2.0;
    for (double y = 0; y < size.height; y += cell) {
      final row = (y / cell).floor();
      for (double x = 0; x < size.width; x += cell) {
        final col = (x / cell).floor();
        if ((row + col) % 2 == 0) {
          canvas.drawRect(Rect.fromLTWH(x, y, cell, cell), speck);
        }
      }
    }
  }

  @override
  bool shouldRepaint(covariant _DitherEdgePainter oldDelegate) => false;
}

class _HermesSpiralPainter extends CustomPainter {
  static const _phrase = 'HERMES TCP.';
  static const _rings = 12;

  final double charge;
  final double rippleProgress;
  final double ripplePower;

  const _HermesSpiralPainter({
    required this.charge,
    required this.rippleProgress,
    required this.ripplePower,
  });

  double _hash(int ringIdx, int charIdx, int tick) {
    var h =
        (((ringIdx + 1) * 374761393) & 0xffffffff) ^
        (((charIdx + 1) * 668265263) & 0xffffffff) ^
        (((tick + 1) * 2246822519) & 0xffffffff);
    h = ((h ^ (h >> 13)) * 1274126177) & 0xffffffff;
    h = (h ^ (h >> 16)) & 0xffffffff;
    return h / 4294967295.0;
  }

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;
    canvas.save();
    canvas.clipRect(Offset.zero & size);
    canvas.drawRect(Offset.zero & size, Paint()..color = _caCharcoal);

    final cx = w * 0.68;
    final cy = h * 0.56;
    final baseR = math.max(w, h) * 0.68;
    final rippleActive = rippleProgress > 0 && rippleProgress < 1 && ripplePower > 0;
    final gather = charge * 0.12;
    final glitchTick = (charge * 8).floor() + (rippleProgress * 10).floor();
    final tp = TextPainter(textDirection: TextDirection.ltr);

    for (var i = 0; i < _rings; i++) {
      final frac = i / (_rings - 1);
      final baseNormR = 0.14 + 1.18 * frac;
      final dir = i.isEven ? 1.0 : -1.0;
      final angle = i * 0.55 + dir * (charge * 0.45 + rippleProgress * 0.35);

      var ripplePush = 0.0;
      var rippleScale = 0.0;
      var rippleAccent = 0.0;
      if (rippleActive) {
        final front = rippleProgress * 1.48;
        final dist = (baseNormR - front).abs();
        if (dist < 0.22) {
          var env = math.cos((dist / 0.22) * (math.pi / 2));
          env = env * env * (1 - rippleProgress * 0.35);
          ripplePush = env * 0.045 * ripplePower;
          rippleScale = env * 0.5 * ripplePower;
          rippleAccent = env;
        }
      }

      final r = baseR * (baseNormR * (1 - gather) + ripplePush);
      if (r < 22) continue;

      canvas.drawCircle(
        Offset(cx, cy),
        r,
        Paint()
          ..style = PaintingStyle.stroke
          ..strokeWidth = 1
          ..color = rippleAccent > 0.25
              ? _caAccent.withValues(alpha: 0.16)
              : _caPaper.withValues(alpha: 0.045),
      );

      final fontPx = (12 + 2 * frac).roundToDouble();
      final stepPx = math.max(10.5, fontPx * 0.96);
      final repeats = math.max(
        1,
        ((2 * math.pi * r) / (_phrase.length * stepPx)).round(),
      );
      final cnt = repeats * _phrase.length;
      final glyphSize = math.max(12.0, (fontPx * (1 + rippleScale * 0.32)));

      for (var j = 0; j < cnt; j++) {
        final ch = _phrase[j % _phrase.length];
        if (ch == ' ') continue;
        if (charge <= 0.04 && _hash(i + 5, j + 11, 1) < 0.12) continue;

        final th = (j / cnt) * math.pi * 2 + angle;
        var rx = r;
        var drawDot = ch == '.';

        if (charge > 0.04) {
          final hBlink = _hash(i, j, glitchTick);
          final hShiver = _hash(i + 31, j + 17, glitchTick);
          if (hBlink < 0.15 * charge) drawDot = true;
          if (hShiver < 0.18 * charge) {
            rx += (hBlink - 0.5) * (baseR * 0.012) * charge;
          }
        }

        final px = cx + math.cos(th) * rx;
        final py = cy + math.sin(th) * rx;
        if (px < -18 || px > w + 18 || py < -18 || py > h + 18) continue;

        var alpha = 0.14 + 0.16 * frac + rippleScale * 0.42 + charge * 0.14;
        if (alpha > 0.85) alpha = 0.85;

        if (drawDot) {
          final dotR = (ch == '.' ? 1.5 : 1.9) + rippleScale * 0.8;
          final useAccent =
              rippleAccent > 0.18 || (charge > 0.2 && ch != '.');
          final color = useAccent
              ? _caAccent.withValues(
                  alpha: math.min(0.95, 0.45 + rippleAccent * 0.5),
                )
              : _caPaper.withValues(alpha: math.min(0.75, alpha * 1.15));
          canvas.drawCircle(Offset(px, py), dotR, Paint()..color = color);
        } else {
          final color = rippleAccent > 0.35
              ? _caAccent.withValues(alpha: math.min(0.88, alpha + 0.2))
              : _caPaper.withValues(alpha: alpha);
          tp.text = TextSpan(
            text: ch,
            style: _mono(
              size: glyphSize,
              color: color,
              weight: FontWeight.w500,
              height: 1,
            ),
          );
          tp.layout();
          canvas.save();
          canvas.translate(px, py);
          canvas.rotate(th + math.pi / 2);
          tp.paint(canvas, Offset(-tp.width / 2, -tp.height / 2));
          canvas.restore();
        }
      }
    }
    canvas.restore();
  }

  @override
  bool shouldRepaint(covariant _HermesSpiralPainter oldDelegate) =>
      oldDelegate.charge != charge ||
      oldDelegate.rippleProgress != rippleProgress ||
      oldDelegate.ripplePower != ripplePower;
}
