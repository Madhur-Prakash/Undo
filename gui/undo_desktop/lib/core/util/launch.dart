// Open a file with the system's default app (used by "Open" on a version).
import 'dart:io';

/// Opens [path] in its default app. Returns null on success, else why it was not opened.
Future<String?> openInDefaultApp(String path) async {
  try {
    if (Platform.isWindows) {
      // Explorer hands the file to its default app; its exit code is not meaningful.
      await Process.start('explorer.exe', [path], mode: ProcessStartMode.detached);
    } else if (Platform.isMacOS) {
      await Process.start('open', [path], mode: ProcessStartMode.detached);
    } else {
      await Process.start('xdg-open', [path], mode: ProcessStartMode.detached);
    }
    return null;
  } catch (e) {
    return '$e';
  }
}
