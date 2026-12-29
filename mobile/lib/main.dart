import 'dart:async';
import 'dart:io';
import 'dart:convert';
import 'package:material_ui/material_ui.dart';
import 'package:flutter/services.dart';
import 'wire.dart';
import 'invite.dart';

const night = Color(0xff070c19),
    panel = Color(0xff0c1323),
    field = Color(0xff151f35),
    muted = Color(0xffa1b4d2),
    ice = Color(0xff63daff),
    blue = Color(0xff214bb2);
const files = MethodChannel('hermes/files');
void main() => runApp(
  MaterialApp(
    title: 'Hermes',
    debugShowCheckedModeBanner: false,
    theme: ThemeData.dark().copyWith(
      scaffoldBackgroundColor: night,
      colorScheme: ColorScheme.fromSeed(
        seedColor: ice,
        brightness: Brightness.dark,
        primary: ice,
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: field,
        border: OutlineInputBorder(
          borderSide: BorderSide.none,
          borderRadius: BorderRadius.circular(15),
        ),
      ),
    ),
    home: const Hermes(),
  ),
);
Widget brand() => Row(
  mainAxisSize: MainAxisSize.min,
  children: [
    Image.asset('assets/mark.png', width: 46),
    const SizedBox(width: 10),
    Image.asset('assets/type.png', width: 119),
  ],
);
Widget sky(Widget child) => DecoratedBox(
  decoration: const BoxDecoration(
    image: DecorationImage(
      image: AssetImage('assets/sky.png'),
      fit: BoxFit.cover,
    ),
  ),
  child: child,
);

class Hermes extends StatefulWidget {
  const Hermes({super.key});
  @override
  State<Hermes> createState() => _HermesState();
}

class _HermesState extends State<Hermes> {
  final name = TextEditingController(),
      host = TextEditingController(),
      draft = TextEditingController();
  Socket? socket;
  int session = 0;
  bool joining = false, online = false, sending = false;
  String me = '', room = 'ALL', error = '';
  List<String> peers = [];
  final chats = <String, List<Message>>{};
  final unread = <String, int>{};
  final drafts = <String, String>{};
  final scaffold = GlobalKey<ScaffoldState>();
  bool get active => room == 'ALL' ? peers.isNotEmpty : peers.contains(room);
  String title(String s) => s == 'ALL' ? 'Group chat' : s;
  void notice(String msg) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
      ..clearSnackBars()
      ..showSnackBar(SnackBar(content: Text(msg)));
  }

  @override
  void dispose() {
    session++;
    socket?.destroy();
    for (final c in [name, host, draft]) {
      c.dispose();
    }
    super.dispose();
  }

  void leave([String why = '']) {
    session++;
    socket?.destroy();
    socket = null;
    if (!mounted) return;
    setState(() {
      online = joining = sending = false;
      error = why;
      room = 'ALL';
      peers = [];
      chats.clear();
      unread.clear();
      drafts.clear();
      draft.clear();
    });
  }

  bool scanning = false;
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
    FocusScope.of(context).unfocus();
    setState(() {
      scanning = true;
      error = '';
    });
    try {
      const scanner = MethodChannel('hermes/qr');
      final raw = await scanner.invokeMethod<String>('scan');
      if (!mounted || raw == null) return;
      final address = inviteHost(raw);
      if (address == null) {
        setState(() => error = 'Scan the Hermes QR code shown on the laptop.');
        return;
      }
      host.text = address;
    } on PlatformException catch (e) {
      if (mounted)
        setState(
          () => error =
              e.message ?? 'Camera unavailable. Enter the address manually.',
        );
      return;
    } on MissingPluginException {
      if (mounted)
        setState(
          () => error = 'Use the Android scanner or enter the laptop address.',
        );
      return;
    } finally {
      if (mounted) setState(() => scanning = false);
    }
    if (mounted) await connect();
  }

  Future<void> connect() async {
    if (joining || scanning || !validName()) return;
    final ip = InternetAddress.tryParse(host.text.trim());
    if (ip == null || ip.type != InternetAddressType.IPv4) {
      setState(() => error = 'Enter the IPv4 address shown on your laptop.');
      return;
    }
    FocusScope.of(context).unfocus();
    setState(() {
      joining = true;
      error = '';
    });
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
      socket = s;
      s.done.catchError((Object e) {
        if (session == id) leave('Connection lost. Join again.');
      });
      sendFrame(s, joinType, utf8.encode(me));
      Future.delayed(const Duration(seconds: 7), () {
        if (id == session && joining)
          leave('No reply from Hermes. Check the address.');
      });
      await for (final raw in frames(s)) {
        if (session != id) return;
        if (raw.first == joinType) {
          final names = utf8.decode(raw.sublist(1)).split(';');
          if (!names.contains(me)) continue;
          setState(() {
            joining = false;
            online = true;
            peers = names.where((n) => n != 'ALL' && n != me).toList();
          });
        } else if (raw.first == errorType) {
          final reason = utf8.decode(raw.sublist(1));
          if (joining) {
            leave(reason);
            return;
          }
          notice(reason);
        } else if (online) {
          final msg = Message.decode(raw);
          if (msg.data != null) {
            final used = chats.values
                .expand((v) => v)
                .fold<int>(0, (a, b) => a + (b.data?.length ?? 0));
            if (used + msg.data!.length > 32 * 1024 * 1024) {
              notice('Attachment buffer full. Save files or reconnect.');
              continue;
            }
          }
          add(msg);
        }
      }
      if (id == session) leave('Laptop disconnected. Join again.');
    } catch (e) {
      if (id == session)
        leave('Could not reach Hermes. Check the hotspot, server and address.');
    }
  }

  void add(Message m) {
    setState(() {
      final list = chats.putIfAbsent(m.room, () => []);
      list.insert(0, m);
      if (list.length > 250) list.removeLast();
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

  Widget login() => Scaffold(
    body: sky(
      SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(28),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 410),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  brand(),
                  const SizedBox(height: 36),
                  const Text(
                    'Join a local chat',
                    style: TextStyle(
                      fontSize: 26,
                      fontWeight: FontWeight.w600,
                      letterSpacing: -.7,
                    ),
                  ),
                  const SizedBox(height: 8),
                  const Text(
                    'Connect to the same hotspot as your laptop.',
                    style: TextStyle(color: muted, fontSize: 15, height: 1.45),
                  ),
                  const SizedBox(height: 28),
                  TextField(
                    controller: name,
                    enabled: !joining,
                    textInputAction: TextInputAction.next,
                    decoration: const InputDecoration(
                      labelText: 'Display name',
                      prefixIcon: Icon(Icons.person_outline),
                    ),
                  ),
                  if (error.isNotEmpty)
                    Padding(
                      padding: const EdgeInsets.only(top: 14),
                      child: Text(
                        error,
                        style: const TextStyle(color: Color(0xffffb5b5)),
                      ),
                    ),
                  const SizedBox(height: 20),
                  FilledButton.icon(
                    style: FilledButton.styleFrom(
                      backgroundColor: ice,
                      foregroundColor: night,
                      minimumSize: const Size(double.infinity, 54),
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(15),
                      ),
                    ),
                    onPressed: joining || scanning ? null : scan,
                    icon: const Icon(Icons.qr_code_scanner_rounded),
                    label: Text(
                      joining ? 'Connecting…' : 'Scan laptop QR',
                      style: const TextStyle(
                        fontSize: 16,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                  ),
                  const SizedBox(height: 20),
                  const Row(
                    children: [
                      Expanded(child: Divider(color: field)),
                      Padding(
                        padding: EdgeInsets.symmetric(horizontal: 12),
                        child: Text(
                          'or enter manually',
                          style: TextStyle(color: muted, fontSize: 13),
                        ),
                      ),
                      Expanded(child: Divider(color: field)),
                    ],
                  ),
                  const SizedBox(height: 20),
                  TextField(
                    controller: host,
                    enabled: !joining && !scanning,
                    keyboardType: const TextInputType.numberWithOptions(
                      decimal: true,
                    ),
                    onSubmitted: (_) => connect(),
                    decoration: InputDecoration(
                      labelText: 'Laptop IP address',
                      hintText: '192.168.43.125',
                      prefixIcon: const Icon(Icons.laptop_outlined),
                      suffixIcon: IconButton(
                        tooltip: 'Join chat',
                        onPressed: joining || scanning ? null : connect,
                        icon: const Icon(
                          Icons.arrow_forward_rounded,
                          color: ice,
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(height: 18),
                  const Center(
                    child: Text(
                      'No internet needed',
                      style: TextStyle(color: muted),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    ),
  );
  Widget avatar(String n) => CircleAvatar(
    backgroundColor: const Color(0xff182e52),
    foregroundColor: ice,
    child: n == 'ALL'
        ? const Icon(Icons.group_outlined)
        : Text(n.characters.first.toUpperCase()),
  );
  Widget contact(String n) => ListTile(
    selected: n == room,
    selectedTileColor: const Color(0xff192d50),
    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(13)),
    leading: avatar(n),
    title: Text(title(n), maxLines: 1, overflow: TextOverflow.ellipsis),
    trailing: (unread[n] ?? 0) > 0 ? Badge.count(count: unread[n]!) : null,
    onTap: () {
      scaffold.currentState?.closeDrawer();
      setState(() {
        drafts[room] = draft.text;
        room = n;
        unread[n] = 0;
        draft.text = drafts[n] ?? '';
      });
    },
  );
  Widget drawer() => Drawer(
    backgroundColor: panel,
    child: SafeArea(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const SizedBox(height: 16),
            brand(),
            const SizedBox(height: 32),
            contact('ALL'),
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 16),
              child: Text(
                'ONLINE',
                style: TextStyle(
                  color: muted,
                  letterSpacing: 1.4,
                  fontSize: 12,
                ),
              ),
            ),
            Expanded(
              child: ListView(
                children: [
                  ...peers.map(contact),
                  if (chats.keys.any(
                    (n) => n != 'ALL' && !peers.contains(n),
                  )) ...[
                    const Padding(
                      padding: EdgeInsets.symmetric(vertical: 16),
                      child: Text('OFFLINE', style: TextStyle(color: muted)),
                    ),
                    ...chats.keys
                        .where((n) => n != 'ALL' && !peers.contains(n))
                        .map(contact),
                  ],
                ],
              ),
            ),
            ListTile(
              title: Text(me),
              subtitle: Text(host.text.trim()),
              trailing: IconButton(
                tooltip: 'Disconnect',
                icon: const Icon(Icons.logout),
                onPressed: () => leave(),
              ),
            ),
          ],
        ),
      ),
    ),
  );
  Widget bubble(Message m) {
    final mine = m.sender == me;
    return Align(
      alignment: mine ? Alignment.centerRight : Alignment.centerLeft,
      child: Container(
        constraints: BoxConstraints(
          maxWidth: MediaQuery.sizeOf(context).width * .78,
        ),
        margin: const EdgeInsets.symmetric(vertical: 5),
        padding: const EdgeInsets.fromLTRB(14, 10, 14, 8),
        decoration: BoxDecoration(
          color: mine ? blue : field,
          borderRadius: BorderRadius.circular(16),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisSize: MainAxisSize.min,
          children: [
            if (!mine && room == 'ALL')
              Text(
                m.sender,
                style: const TextStyle(
                  color: ice,
                  fontWeight: FontWeight.w600,
                  fontSize: 13,
                ),
              ),
            if (m.attachment)
              TextButton.icon(
                style: TextButton.styleFrom(
                  foregroundColor: Colors.white,
                  disabledForegroundColor: Colors.white,
                  padding: EdgeInsets.zero,
                ),
                onPressed: m.data == null ? null : () => save(m),
                icon: Icon(
                  m.data != null
                      ? Icons.download_rounded
                      : Icons.insert_drive_file_outlined,
                ),
                label: Text(
                  m.text,
                  overflow: TextOverflow.ellipsis,
                  maxLines: 2,
                ),
              )
            else
              Text(m.text, style: const TextStyle(fontSize: 16, height: 1.42)),
            const SizedBox(height: 4),
            Text(
              TimeOfDay.fromDateTime(m.time).format(context),
              style: TextStyle(
                color: mine ? Colors.white70 : muted,
                fontSize: 11,
              ),
            ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    if (!online) return login();
    final list = chats[room] ?? [];
    return Scaffold(
      key: scaffold,
      drawer: drawer(),
      appBar: AppBar(
        backgroundColor: panel,
        leading: IconButton(
          tooltip: 'Chats',
          onPressed: () => scaffold.currentState?.openDrawer(),
          icon: Badge(
            isLabelVisible: unread.values.any((n) => n > 0),
            child: const Icon(Icons.menu),
          ),
        ),
        titleSpacing: 0,
        title: Row(
          children: [
            avatar(room),
            const SizedBox(width: 10),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    title(room),
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                      fontSize: 17,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                  Text(
                    room == 'ALL'
                        ? '${peers.length + 1} online'
                        : active
                        ? 'Online'
                        : 'Offline',
                    style: const TextStyle(fontSize: 12, color: ice),
                  ),
                ],
              ),
            ),
          ],
        ),
        actions: [
          Padding(
            padding: const EdgeInsets.only(right: 18),
            child: Image.asset('assets/mark.png', width: 36),
          ),
        ],
      ),
      body: sky(
        SafeArea(
          child: Column(
            children: [
              Expanded(
                child: list.isEmpty
                    ? Center(
                        child: Text(
                          active
                              ? 'Start the conversation'
                              : 'Waiting for someone to join',
                          style: const TextStyle(color: muted),
                        ),
                      )
                    : ListView.builder(
                        key: ValueKey(room),
                        reverse: true,
                        padding: const EdgeInsets.all(14),
                        itemCount: list.length,
                        itemBuilder: (_, i) => bubble(list[i]),
                      ),
              ),
              Padding(
                padding: const EdgeInsets.fromLTRB(12, 8, 12, 12),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.end,
                  children: [
                    Expanded(
                      child: TextField(
                        controller: draft,
                        enabled: active,
                        maxLength: 4096,
                        minLines: 1,
                        maxLines: 4,
                        decoration: InputDecoration(
                          counterText: '',
                          hintText: 'Type a message',
                          prefixIcon: IconButton(
                            tooltip: 'Attach file',
                            onPressed: active && !sending
                                ? () => send(attach: true)
                                : null,
                            icon: const Icon(Icons.attach_file),
                          ),
                        ),
                      ),
                    ),
                    const SizedBox(width: 9),
                    IconButton.filled(
                      tooltip: 'Send',
                      style: IconButton.styleFrom(
                        backgroundColor: ice,
                        foregroundColor: night,
                        minimumSize: const Size.square(50),
                      ),
                      onPressed: active && !sending ? () => send() : null,
                      icon: const Icon(Icons.send_rounded),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
