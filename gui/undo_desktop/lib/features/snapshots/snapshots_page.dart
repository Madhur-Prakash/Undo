// Snapshots: create, compare, restore, delete.
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/models/models.dart';
import '../../core/providers/providers.dart';
import '../../core/util/format.dart';
import '../../shared/export_zip.dart';
import '../../shared/widgets.dart';
import '../restore/restore_dialog.dart';

const _sortOptions = [
  SortOption('created', 'Created', descendingFirst: true, ascendingHint: 'oldest first', descendingHint: 'newest first'),
  SortOption('name', 'Name', ascendingHint: 'A to Z', descendingHint: 'Z to A'),
  SortOption('root', 'Root', ascendingHint: 'A to Z', descendingHint: 'Z to A'),
  SortOption('files', 'Files', descendingFirst: true, ascendingHint: 'fewest first', descendingHint: 'most first'),
  SortOption('size', 'Size', descendingFirst: true, ascendingHint: 'smallest first', descendingHint: 'largest first'),
];

int _compareSnapshots(SnapshotInfo a, SnapshotInfo b, String key) => switch (key) {
      'name' => a.name.toLowerCase().compareTo(b.name.toLowerCase()),
      'root' => a.rootPath.toLowerCase().compareTo(b.rootPath.toLowerCase()),
      'files' => a.fileCount.compareTo(b.fileCount),
      'size' => a.totalSize.compareTo(b.totalSize),
      _ => a.createdAt.compareTo(b.createdAt),
    };

class SnapshotsPage extends ConsumerStatefulWidget {
  const SnapshotsPage({super.key});

  @override
  ConsumerState<SnapshotsPage> createState() => _SnapshotsPageState();
}

class _SnapshotsPageState extends ConsumerState<SnapshotsPage> {
  final Set<int> _selected = {};
  SortState _sort = (key: 'created', descending: true);

  @override
  Widget build(BuildContext context) {
    final snaps = ref.watch(snapshotsProvider);
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      PageHeader(
        title: 'Snapshots',
        subtitle: 'Named records of a root\'s complete state. They reference stored data; nothing is copied.',
        actions: [
          SortControl(options: _sortOptions, value: _sort, onChanged: (s) => setState(() => _sort = s)),
          const SizedBox(width: 8),
          OutlinedButton.icon(
            onPressed: (snaps.value?.length ?? 0) >= 2 ? () => _compare(snaps.value ?? const []) : null,
            icon: const Icon(Icons.compare),
            label: Text(_selected.length == 2 ? 'Compare ticked (2)' : 'Compare'),
          ),
          FilledButton.icon(onPressed: _create, icon: const Icon(Icons.add_a_photo_outlined), label: const Text('Create snapshot')),
          IconButton(tooltip: 'Refresh', onPressed: () => ref.invalidate(snapshotsProvider), icon: const Icon(Icons.refresh)),
        ],
      ),
      const _ScheduleLine(),
      Expanded(
        child: AsyncView<List<SnapshotInfo>>(
          value: snaps,
          onRetry: () => ref.invalidate(snapshotsProvider),
          isEmpty: (l) => l.isEmpty,
          empty: EmptyState(
            icon: Icons.photo_library_outlined,
            title: 'No snapshots yet',
            message: 'Create one before risky changes, e.g. "before-upgrade".',
            action: FilledButton(onPressed: _create, child: const Text('Create snapshot')),
          ),
          builder: (unsorted) {
            final list = [...unsorted]
              ..sort((a, b) {
                final c = _compareSnapshots(a, b, _sort.key);
                final tie = c != 0 ? c : a.id.compareTo(b.id);
                return _sort.descending ? -tie : tie;
              });
            return ListView.separated(
            padding: const EdgeInsets.symmetric(horizontal: 16),
            itemCount: list.length,
            separatorBuilder: (_, _) => const Divider(),
            itemBuilder: (_, i) {
              final s = list[i];
              return ListTile(
                leading: Checkbox(
                  value: _selected.contains(s.id),
                  onChanged: (v) => setState(() {
                    if (v == true) {
                      if (_selected.length == 2) _selected.remove(_selected.first);
                      _selected.add(s.id);
                    } else {
                      _selected.remove(s.id);
                    }
                  }),
                ),
                title: Wrap(spacing: 8, crossAxisAlignment: WrapCrossAlignment.center, children: [
                  Text(s.name),
                  if (s.automatic)
                    Tooltip(
                      message: 'Taken automatically (Settings › Automatic snapshots); '
                          'old automatic snapshots are deleted',
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 1),
                        decoration: BoxDecoration(
                          border: Border.all(color: Theme.of(context).colorScheme.outline),
                          borderRadius: BorderRadius.circular(4),
                        ),
                        child: Text('auto', style: Theme.of(context).textTheme.labelSmall),
                      ),
                    ),
                ]),
                subtitle: Text([
                  if (s.description != null && s.description!.isNotEmpty) s.description!,
                  formatDateTime(s.createdAt),
                  s.rootPath,
                  '${s.fileCount} files · ${formatBytes(s.totalSize)}',
                ].join(' · ')),
                trailing: Row(mainAxisSize: MainAxisSize.min, children: [
                  TextButton.icon(onPressed: () => _restore(s), icon: const Icon(Icons.restore), label: const Text('Restore')),
                  IconButton(
                      tooltip: 'Export as .zip', onPressed: () => _export(s), icon: const Icon(Icons.archive_outlined)),
                  IconButton(tooltip: 'Rename snapshot', onPressed: () => _rename(s), icon: const Icon(Icons.edit_outlined)),
                  IconButton(tooltip: 'Delete snapshot', onPressed: () => _delete(s), icon: const Icon(Icons.delete_outline)),
                ]),
              );
            },
          );
          },
        ),
      ),
    ]);
  }

  Future<void> _create() async {
    final roots = await ref.read(rootsProvider.future);
    if (!mounted) return;
    if (roots.isEmpty) {
      showMessage(context, 'Track a folder first', error: true);
      return;
    }
    final name = TextEditingController();
    final desc = TextEditingController();
    var rootId = roots.first.id;
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setLocal) => AlertDialog(
          title: const Text('Create snapshot'),
          content: SizedBox(
            width: 520,
            child: Column(mainAxisSize: MainAxisSize.min, children: [
              TextField(controller: name, autofocus: true, decoration: const InputDecoration(labelText: 'Name')),
              const SizedBox(height: 12),
              TextField(controller: desc, decoration: const InputDecoration(labelText: 'Description (optional)')),
              const SizedBox(height: 12),
              DropdownButtonFormField<int>(
                initialValue: rootId,
                decoration: const InputDecoration(labelText: 'Root'),
                isExpanded: true,
                // Not dense, and no fixed item height: a dense dropdown is 24 px tall and would cut
                // a long path; this way it wraps onto more lines.
                isDense: false,
                itemHeight: null,
                items: [for (final r in roots) DropdownMenuItem(value: r.id, child: Text(r.path))],
                onChanged: (v) => setLocal(() => rootId = v ?? rootId),
              ),
              const SizedBox(height: 12),
              Text('The root is scanned first so the snapshot reflects its current state.',
                  style: Theme.of(ctx).textTheme.bodySmall),
            ]),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
            FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Create')),
          ],
        ),
      ),
    );
    if (ok != true || name.text.trim().isEmpty || !mounted) return;
    final snap = await runAction(
      context,
      () => ref.read(apiProvider).createSnapshot(name.text.trim(),
          description: desc.text.trim().isEmpty ? null : desc.text.trim(), rootId: rootId),
      success: 'Snapshot "${name.text.trim()}" created',
    );
    if (snap != null) refreshAll(ref);
  }

  Future<void> _restore(SnapshotInfo s) async {
    final api = ref.read(apiProvider);
    final res = await showRestoreDialog(
      context,
      title: 'Restore snapshot "${s.name}"',
      source: '${s.fileCount} files from ${formatDateTime(s.createdAt)}',
      originalLocation: s.rootPath,
      run: (dest, overwrite, dry) => api.restoreSnapshot(s.id, destination: dest, overwrite: overwrite, dryRun: dry),
    );
    if (res != null) refreshAll(ref);
  }

  Future<void> _rename(SnapshotInfo s) async {
    final name = TextEditingController(text: s.name);
    final description = TextEditingController(text: s.description ?? '');
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Rename snapshot'),
        content: SizedBox(
          width: 480,
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            TextField(controller: name, autofocus: true, decoration: const InputDecoration(labelText: 'Name')),
            const SizedBox(height: 12),
            TextField(
              controller: description,
              decoration: const InputDecoration(labelText: 'Description (optional)'),
            ),
          ]),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Rename')),
        ],
      ),
    );
    final newName = name.text.trim();
    final newDescription = description.text.trim();
    name.dispose();
    description.dispose();
    if (ok != true || !mounted) return;
    if (newName.isEmpty) {
      showMessage(context, 'The name must not be empty', error: true);
      return;
    }
    final changedName = newName != s.name ? newName : null;
    final changedDescription = newDescription != (s.description ?? '') ? newDescription : null;
    if (changedName == null && changedDescription == null) return;
    await runAction(
      context,
      () => ref.read(apiProvider).renameSnapshot(s.id, name: changedName, description: changedDescription),
      success: 'Snapshot renamed',
    );
    refreshAll(ref);
  }

  Future<void> _delete(SnapshotInfo s) async {
    final ok = await confirmDialog(context,
        title: 'Delete snapshot?',
        message: '"${s.name}" will be deleted. File versions are kept; data only referenced by this snapshot '
            'can be reclaimed by garbage collection.',
        confirm: 'Delete',
        destructive: true);
    if (!ok || !mounted) return;
    await runAction(context, () => ref.read(apiProvider).deleteSnapshot(s.id), success: 'Snapshot deleted');
    _selected.remove(s.id);
    refreshAll(ref);
  }

  Future<void> _export(SnapshotInfo s) => exportZip(
        context,
        what: 'snapshot "${s.name}"',
        write: (folder, overwrite) => ref.read(apiProvider).exportSnapshot(s.id, folder, overwrite: overwrite),
      );

  /// Compare two snapshots: the two ticked ones, or two picked from dropdowns.
  Future<void> _compare(List<SnapshotInfo> all) async {
    var chosen = all.where((s) => _selected.contains(s.id)).toList();
    if (chosen.length != 2) {
      final picked = await _pickPair(all);
      if (picked == null || !mounted) return;
      chosen = picked;
    }
    chosen.sort((a, b) => a.createdAt.compareTo(b.createdAt));
    await _showDiff(chosen);
  }

  Future<List<SnapshotInfo>?> _pickPair(List<SnapshotInfo> all) async {
    final byNewest = [...all]..sort((a, b) => b.createdAt.compareTo(a.createdAt));
    var newer = byNewest[0].id;
    var older = byNewest.firstWhere((s) => s.rootId == byNewest[0].rootId && s.id != newer, orElse: () => byNewest[1]).id;
    String label(SnapshotInfo s) =>
        '${s.name}${s.automatic ? ' (auto)' : ''} · ${formatDateTime(s.createdAt)} · ${s.rootPath} · ${s.fileCount} files';
    final items = [for (final s in byNewest) DropdownMenuItem(value: s.id, child: Text(label(s)))];
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setLocal) => AlertDialog(
          title: const Text('Compare snapshots'),
          content: SizedBox(
            width: 620,
            child: Column(mainAxisSize: MainAxisSize.min, children: [
              DropdownButtonFormField<int>(
                initialValue: older,
                isExpanded: true,
                isDense: false,
                itemHeight: null,
                decoration: const InputDecoration(labelText: 'Older snapshot'),
                items: items,
                onChanged: (v) => setLocal(() => older = v ?? older),
              ),
              const SizedBox(height: 12),
              DropdownButtonFormField<int>(
                initialValue: newer,
                isExpanded: true,
                isDense: false,
                itemHeight: null,
                decoration: const InputDecoration(labelText: 'Newer snapshot'),
                items: items,
                onChanged: (v) => setLocal(() => newer = v ?? newer),
              ),
              const SizedBox(height: 12),
              Text('Tip: tick two snapshots in the list to compare them directly.',
                  style: Theme.of(ctx).textTheme.bodySmall),
            ]),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
            FilledButton(onPressed: older == newer ? null : () => Navigator.pop(ctx, true), child: const Text('Compare')),
          ],
        ),
      ),
    );
    if (ok != true) return null;
    return [all.firstWhere((s) => s.id == older), all.firstWhere((s) => s.id == newer)];
  }

  Future<void> _showDiff(List<SnapshotInfo> chosen) async {
    final api = ref.read(apiProvider);
    await showDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text('${chosen[0].name} → ${chosen[1].name}'),
        content: SizedBox(
          width: 760,
          height: 520,
          child: FutureBuilder<SnapshotDiff>(
            future: api.diffSnapshots(chosen[0].id, chosen[1].id),
            builder: (ctx, snap) {
              if (snap.hasError) return ErrorView(message: snap.error.toString());
              if (!snap.hasData) return const Center(child: CircularProgressIndicator());
              final d = snap.data!;
              final rows = [
                for (final c in d.added) ('+', c, Colors.green.shade600),
                for (final c in d.removed) ('−', c, Theme.of(ctx).colorScheme.error),
                for (final c in d.modified) ('~', c, Theme.of(ctx).colorScheme.primary),
              ];
              return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                Text('${d.added.length} added · ${d.removed.length} removed · ${d.modified.length} modified · ${d.unchanged} unchanged'),
                const SizedBox(height: 8),
                Expanded(
                  child: rows.isEmpty
                      ? const EmptyState(icon: Icons.check_circle_outline, title: 'The snapshots are identical')
                      : ListView.builder(
                          itemCount: rows.length,
                          itemBuilder: (_, i) {
                            final (sign, c, color) = rows[i];
                            return ListTile(
                              leading: Text(sign, style: TextStyle(color: color, fontSize: 18, fontWeight: FontWeight.bold)),
                              title: Text(c.relativePath),
                              subtitle: Text('${c.aSize != null ? formatBytes(c.aSize) : '—'} → ${c.bSize != null ? formatBytes(c.bSize) : '—'}'),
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
}

/// "Automatic snapshots: Every day at 09:00 · next …", with a button to change it in Settings.
class _ScheduleLine extends ConsumerWidget {
  const _ScheduleLine();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final s = ref.watch(snapshotScheduleProvider).value;
    if (s == null) return const SizedBox.shrink();
    final theme = Theme.of(context);
    final text = s.schedule == 'off'
        ? 'Automatic snapshots: off'
        : [
            'Automatic snapshots: ${s.summary}',
            if (!s.daemonRunning) 'only while the daemon runs'
            else if (s.nextRun != null) 'next ${formatDateTime(s.nextRun)}',
            'keep ${s.keep} per folder',
          ].join(' · ');
    return Padding(
      padding: const EdgeInsets.fromLTRB(24, 0, 24, 8),
      child: Wrap(crossAxisAlignment: WrapCrossAlignment.center, spacing: 8, children: [
        Icon(Icons.schedule, size: 18, color: theme.colorScheme.onSurfaceVariant),
        Text(text, style: theme.textTheme.bodyMedium?.copyWith(color: theme.colorScheme.onSurfaceVariant)),
        TextButton(
          onPressed: () => context.go('/settings'),
          child: Text(s.schedule == 'off' ? 'Set a schedule' : 'Change'),
        ),
      ]),
    );
  }
}
