// Files that were not captured, and why: the app's `undo skipped`.
import 'package:flutter/material.dart';

import '../../core/api/undo_api.dart';
import '../../core/models/models.dart';
import '../../core/util/format.dart';

/// Shows skipped files of one folder ([root]), or of every tracked folder.
Future<void> showSkippedDialog(BuildContext context, UndoApi api, {RootInfo? root, List<RootInfo> roots = const []}) {
  final paths = {for (final r in roots) r.id: r.path};
  return showDialog<void>(
    context: context,
    builder: (ctx) => AlertDialog(
      title: Text(root == null ? 'Skipped files' : 'Skipped files in ${root.path}'),
      content: SizedBox(
        width: 760,
        height: 480,
        child: FutureBuilder<List<SkipInfo>>(
          future: api.skippedFiles(rootId: root?.id),
          builder: (ctx, snap) {
            if (snap.hasError) return Center(child: Text('${snap.error}'));
            if (!snap.hasData) return const Center(child: CircularProgressIndicator());
            final items = snap.data!;
            if (items.isEmpty) {
              return const Center(child: Text('Nothing skipped: every file was captured or excluded on purpose.'));
            }
            return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text('${items.length} file(s). Excluded files are skipped on purpose; others are retried on the next change '
                  'or scan.'),
              const SizedBox(height: 8),
              Expanded(
                child: ListView.separated(
                  itemCount: items.length,
                  separatorBuilder: (_, _) => const Divider(height: 1),
                  itemBuilder: (ctx, i) {
                    final s = items[i];
                    final folder = root == null ? (paths[s.rootId] ?? 'root ${s.rootId}') : null;
                    return ListTile(
                      dense: true,
                      title: SelectableText(folder == null ? s.relativePath : '$folder · ${s.relativePath}'),
                      subtitle: Text([
                        s.reason,
                        if (s.detail != null && s.detail!.isNotEmpty) s.detail!,
                        'last seen ${formatRelative(s.lastSeen)}',
                        if (s.count > 1) '${s.count} times',
                      ].join(' · ')),
                    );
                  },
                ),
              ),
            ]);
          },
        ),
      ),
      actions: [TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Close'))],
    ),
  );
}
