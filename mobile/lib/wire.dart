import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

const limit = 10 * 1024 * 1024;
const textType = 1, fileType = 2, joinType = 3, errorType = 5, pingType = 7, pongType = 8;
bool validFile(String s) =>
    s.isNotEmpty &&
    s != '.' &&
    s != '..' &&
    utf8.encode(s).length <= 240 &&
    !RegExp(r'[\x00-\x1f\x7f/\\:]').hasMatch(s);

void sendFrame(Socket socket, int type, List<int> body) {
  final head = ByteData(5)
    ..setUint32(0, body.length + 1)
    ..setUint8(4, type);
  socket.add(head.buffer.asUint8List());
  socket.add(body);
}

void post(Socket socket, String target, String text, [Uint8List? file]) {
  final payload = BytesBuilder(copy: false)..add(utf8.encode('$target;$text'));
  if (file != null) {
    if (!validFile(text) || file.length > limit)
      throw FormatException('Invalid file');
    payload
      ..add([58, 58])
      ..add(file);
  }
  sendFrame(socket, file == null ? textType : fileType, payload.takeBytes());
}

// TCP can fragment one frame or combine multiple frames in a single read.
Stream<Uint8List> frames(Stream<Uint8List> stream) async* {
  var buf = Uint8List(4);
  var used = 0;
  var header = true;
  await for (final chunk in stream) {
    var at = 0;
    while (at < chunk.length) {
      final n = (chunk.length - at).clamp(0, buf.length - used);
      buf.setRange(used, used + n, chunk, at);
      at += n;
      used += n;
      if (used == buf.length) {
        if (header) {
          final size = ByteData.sublistView(buf).getUint32(0);
          if (size < 1 || size > limit + 512)
            throw FormatException('Bad frame');
          buf = Uint8List(size);
        } else {
          yield buf;
          buf = Uint8List(4);
        }
        header = !header;
        used = 0;
      }
    }
  }
  if (!header || used > 0) throw FormatException('Incomplete transfer');
}

class Message {
  final String sender, room, text;
  final bool attachment;
  Uint8List? data;
  final time = DateTime.now();
  Message(
    this.sender,
    this.room,
    this.text, {
    this.attachment = false,
    this.data,
  });
  factory Message.decode(Uint8List raw) {
    final first = raw.indexOf(59, 1), second = raw.indexOf(59, first + 1);
    if (first < 2 || second <= first + 1)
      throw FormatException('Invalid sender');
    final who = utf8.decode(raw.sublist(1, first)),
        to = utf8.decode(raw.sublist(first + 1, second));
    final room = to == 'ALL' ? 'ALL' : who;
    if (raw.first == textType)
      return Message(who, room, utf8.decode(raw.sublist(second + 1)));
    final split = raw.indexOf(58, second + 1);
    if (raw.first != fileType ||
        split <= second ||
        split + 1 >= raw.length ||
        raw[split + 1] != 58 ||
        raw.length - split - 2 > limit)
      throw FormatException('Invalid attachment');
    final name = utf8.decode(raw.sublist(second + 1, split));
    if (!validFile(name)) throw FormatException('Invalid name');
    return Message(
      who,
      room,
      name,
      attachment: true,
      data: Uint8List.sublistView(raw, split + 2),
    );
  }
}
