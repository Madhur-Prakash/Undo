// Export a snapshot or a version as a .zip: pick a folder, write it, offer to show it.
import 'dart:io';

import 'package:flutter/material.dart';

import '../core/api/undo_api.dart';
import '../core/models/models.dart';
import '../core/util/format.dart';
import '../core/util/launch.dart';
import 'widgets.dart';

/// Asks for a folder, then runs [write] with it. The .zip is named after the snapshot or file.
/// If a .zip with that name exists, asks before overwriting it. Returns the result, or null.
Future<ExportResult?> exportZip(
  BuildContext context, {
  required String what,
  required Future<ExportResult> Function(String folder, bool overwrite) write,
}) async {
  final folder = await pickFolder('Export $what to folder');
  if (folder == null || !context.mounted) return null;
  ExportResult? result;
  try {
    result = await _withProgress(context, () => write(folder, false));
  } on ApiException catch (e) {
    if (!context.mounted) return null;
    if (e.code != 'conflict') {
      showMessage(context, e.message, error: true);
      return null;
    }
    final ok = await confirmDialog(context,
        title: 'Overwrite the .zip?', message: '${e.message}\n\nReplace it with a new export?', confirm: 'Overwrite');
    if (!ok || !context.mounted) return null;
    try {
      result = await _withProgress(context, () => write(folder, true));
    } catch (e2) {
      if (context.mounted) showMessage(context, e2.toString(), error: true);
      return null;
    }
  } catch (e) {
    if (context.mounted) showMessage(context, e.toString(), error: true);
    return null;
  }
  final done = result!; // every failure above has returned
  if (!context.mounted) return done;
  ScaffoldMessenger.of(context).showSnackBar(SnackBar(
    behavior: SnackBarBehavior.floating,
    width: 640,
    duration: const Duration(seconds: 10),
    content: Text('Exported ${done.fileCount} file${done.fileCount == 1 ? '' : 's'}, '
        '${formatBytes(done.totalSize)} (${formatBytes(done.zipSize)} zipped):\n${done.path}'),
    action: SnackBarAction(label: 'Show folder', onPressed: () => openInDefaultApp(File(done.path).parent.path)),
  ));
  return done;
}

Future<T> _withProgress<T>(BuildContext context, Future<T> Function() run) async {
  showDialog<void>(
    context: context,
    barrierDismissible: false,
    builder: (_) => const AlertDialog(
      content: Row(children: [
        SizedBox(width: 24, height: 24, child: CircularProgressIndicator(strokeWidth: 3)),
        SizedBox(width: 16),
        Flexible(child: Text('Writing the .zip … each file is checked as it is written.')),
      ]),
    ),
  );
  try {
    return await run();
  } finally {
    if (context.mounted) Navigator.of(context, rootNavigator: true).pop();
  }
}
