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

/// Where the newest release is downloaded. Only a GitHub page of the Undo project is opened:
/// the link comes from the network, and explorer.exe would run anything it is given.
const releasesUrl = 'https://github.com/Madhur-Prakash/Undo/releases';

String safeReleaseUrl(String? url) {
  final uri = url == null ? null : Uri.tryParse(url);
  final ok = uri != null &&
      uri.scheme == 'https' &&
      uri.host == 'github.com' &&
      uri.path.startsWith('/Madhur-Prakash/Undo/') &&
      !uri.path.contains('..');
  return ok ? uri.toString() : releasesUrl;
}

/// File types that run when opened (scripts, programs, shortcuts). Opening a stored copy of
/// one asks first. Keep in step with RUNS_AS_PROGRAM in undo_core/recovery/opened.py.
const _runsAsProgram = {
  '.bat', '.cmd', '.com', '.cpl', '.exe', '.hta', '.jar', '.js', '.jse', '.lnk', '.msc', //
  '.msi', '.msp', '.pif', '.ps1', '.psm1', '.py', '.pyw', '.reg', '.scr', '.sh', '.url', //
  '.vbe', '.vbs', '.ws', '.wsf', '.wsh', '.appimage', '.desktop', '.run', '.command', //
  '.app', '.pl', '.rb',
};

bool runsAsProgram(String name) {
  final dot = name.lastIndexOf('.');
  final slash = name.lastIndexOf(RegExp(r'[\\/]'));
  if (dot <= slash + 1) return false;
  return _runsAsProgram.contains(name.substring(dot).toLowerCase());
}
