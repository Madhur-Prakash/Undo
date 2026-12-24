// Shared UI building blocks: async state handling, cards, chips, dialogs.
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/theme/theme.dart';

/// Renders loading / error / empty / data states of an AsyncValue consistently.
class AsyncView<T> extends StatelessWidget {
  const AsyncView({
    super.key,
    required this.value,
    required this.builder,
    this.onRetry,
    this.isEmpty,
    this.empty,
  });

  final AsyncValue<T> value;
  final Widget Function(T data) builder;
  final VoidCallback? onRetry;
  final bool Function(T data)? isEmpty;
  final Widget? empty;

  @override
  Widget build(BuildContext context) {
    return value.when(
      skipLoadingOnRefresh: true,
      data: (data) => (isEmpty?.call(data) ?? false) && empty != null ? empty! : builder(data),
      loading: () => const Center(child: Padding(padding: EdgeInsets.all(32), child: CircularProgressIndicator())),
      error: (e, _) => ErrorView(message: e.toString(), onRetry: onRetry),
    );
  }
}

class ErrorView extends StatelessWidget {
  const ErrorView({super.key, required this.message, this.onRetry});
  final String message;
  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          Icon(Icons.error_outline, color: scheme.error, size: 36),
          const SizedBox(height: 12),
          SelectableText(message, textAlign: TextAlign.center),
          if (onRetry != null) ...[
            const SizedBox(height: 12),
            OutlinedButton.icon(onPressed: onRetry, icon: const Icon(Icons.refresh), label: const Text('Retry')),
          ],
        ]),
      ),
    );
  }
}

class EmptyState extends StatelessWidget {
  const EmptyState({super.key, required this.icon, required this.title, this.message, this.action});
  final IconData icon;
  final String title;
  final String? message;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(32),
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          Icon(icon, size: 40, color: theme.colorScheme.outline),
          const SizedBox(height: 12),
          Text(title, style: theme.textTheme.titleMedium),
          if (message != null) ...[
            const SizedBox(height: 6),
            Text(message!, textAlign: TextAlign.center, style: theme.textTheme.bodyMedium),
          ],
          if (action != null) ...[const SizedBox(height: 16), action!],
        ]),
      ),
    );
  }
}

class PageHeader extends StatelessWidget {
  const PageHeader({super.key, required this.title, this.subtitle, this.actions = const []});
  final String title;
  final String? subtitle;
  final List<Widget> actions;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.fromLTRB(24, 20, 24, 12),
      // The actions wrap onto more lines when the window is narrow, so the title keeps its room
      // (it used to be squeezed until it wrapped letter by letter).
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Expanded(
          flex: 3,
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(title, style: theme.textTheme.headlineSmall),
            if (subtitle != null)
              Text(subtitle!, style: theme.textTheme.bodyMedium?.copyWith(color: theme.colorScheme.onSurfaceVariant)),
          ]),
        ),
        if (actions.isNotEmpty) ...[
          const SizedBox(width: 16),
          Flexible(
            flex: 4,
            child: Wrap(
              alignment: WrapAlignment.end,
              crossAxisAlignment: WrapCrossAlignment.center,
              spacing: 8,
              runSpacing: 8,
              children: actions,
            ),
          ),
        ],
      ]),
    );
  }
}

class StatCard extends StatelessWidget {
  const StatCard({super.key, required this.label, required this.value, this.note, this.icon, this.color, this.onTap});
  final String label;
  final String value;
  final String? note;
  final IconData? icon;
  final Color? color;
  final VoidCallback? onTap; // when set, the card opens details on click

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Card(
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: [
          Row(children: [
            if (icon != null) ...[Icon(icon, size: 18, color: color ?? theme.colorScheme.primary), const SizedBox(width: 8)],
            Expanded(
              child: Text(label,
                  style: theme.textTheme.labelLarge?.copyWith(color: theme.colorScheme.onSurfaceVariant)),
            ),
          ]),
          const SizedBox(height: 8),
          Text(value, style: theme.textTheme.headlineSmall?.copyWith(color: color)),
          if (note != null) Text(note!, style: theme.textTheme.bodySmall),
        ]),
        ),
      ),
    );
  }
}

class SectionCard extends StatelessWidget {
  const SectionCard({super.key, required this.title, required this.child, this.trailing, this.padding = const EdgeInsets.all(16)});
  final String title;
  final Widget child;
  final Widget? trailing;
  final EdgeInsets padding;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 12, 8, 8),
          child: Row(children: [
            Expanded(child: Text(title, style: Theme.of(context).textTheme.titleMedium)),
            ?trailing,
          ]),
        ),
        const Divider(),
        Padding(padding: padding, child: child),
      ]),
    );
  }
}

class OperationChip extends StatelessWidget {
  const OperationChip(this.operation, {super.key});
  final String operation;

  @override
  Widget build(BuildContext context) {
    final color = operationColor(context, operation);
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(6),
        border: Border.all(color: color.withValues(alpha: 0.5)),
      ),
      child: Text(operation, style: TextStyle(color: color, fontSize: 11, fontWeight: FontWeight.w600)),
    );
  }
}

/// A toolbar dropdown in an outlined box, like the search fields.
///
/// Built from a plain bordered box, not an InputDecorator: that needs a fixed width and breaks the
/// layout of a toolbar Row. No focus colour, and focus is released after a choice, so it does not
/// stay highlighted.
///
/// [maxWidth] caps the width, for items that can be long (folder paths). Text is never cut: a
/// longer item wraps onto more lines, in the open list and in the closed box, which grows taller.
/// Without it the box is as wide as its longest item.
class AppDropdown<T> extends StatelessWidget {
  const AppDropdown(
      {super.key, required this.value, required this.items, required this.onChanged, this.hint, this.maxWidth});
  final T value;
  final List<DropdownMenuItem<T>> items;
  final ValueChanged<T?> onChanged;
  final Widget? hint;
  final double? maxWidth;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final box = _box(scheme);
    return maxWidth == null ? box : ConstrainedBox(constraints: BoxConstraints(maxWidth: maxWidth!), child: box);
  }

  Widget _box(ColorScheme scheme) {
    final capped = maxWidth != null;
    return Container(
      constraints: const BoxConstraints(minHeight: 40),
      padding: const EdgeInsets.symmetric(horizontal: 12),
      decoration: BoxDecoration(
        border: Border.all(color: scheme.outline),
        borderRadius: BorderRadius.circular(4),
      ),
      // As wide as the chosen item (not the whole row when the parent allows more, e.g. in a
      // Wrap), vertically centred in the box.
      child: Align(
        alignment: AlignmentDirectional.centerStart,
        widthFactor: 1,
        heightFactor: 1,
        child: DropdownButtonHideUnderline(
        child: DropdownButton<T>(
          value: value,
          hint: hint,
          items: items,
          // Dense keeps a short toolbar box, but it is a fixed 24 px tall: with long items
          // ([maxWidth]) it is off, and items are as tall as their text, so a long path wraps.
          isDense: !capped,
          isExpanded: capped,
          itemHeight: capped ? null : kMinInteractiveDimension,
          focusColor: Colors.transparent,
          borderRadius: BorderRadius.circular(8),
          onChanged: (v) {
            FocusManager.instance.primaryFocus?.unfocus();
            onChanged(v);
          },
        ),
        ),
      ),
    );
  }
}

/// One way to sort a list. [descendingFirst] is the natural direction picked when the
/// option is chosen: names A to Z, times newest first, sizes and counts largest first.
/// The keys match the CLI's `--sort` values (cli/undo_cli/sorting.py).
class SortOption {
  const SortOption(
    this.key,
    this.label, {
    this.descendingFirst = false,
    this.ascendingHint = 'ascending',
    this.descendingHint = 'descending',
  });
  final String key;
  final String label;
  final bool descendingFirst;
  final String ascendingHint;
  final String descendingHint;
}

/// The chosen sort: an option key and a direction.
typedef SortState = ({String key, bool descending});

/// A "Sort: ..." button that opens the list of sort options, and an arrow that flips direction.
class SortControl extends StatelessWidget {
  const SortControl({super.key, required this.options, required this.value, required this.onChanged});
  final List<SortOption> options;
  final SortState value;
  final ValueChanged<SortState> onChanged;

  @override
  Widget build(BuildContext context) {
    final current = options.firstWhere((o) => o.key == value.key, orElse: () => options.first);
    final hint = value.descending ? current.descendingHint : current.ascendingHint;
    return Row(mainAxisSize: MainAxisSize.min, children: [
      MenuAnchor(
        menuChildren: [
          for (final o in options)
            MenuItemButton(
              leadingIcon: SizedBox(width: 18, child: o.key == current.key ? const Icon(Icons.check, size: 18) : null),
              onPressed: () => onChanged((key: o.key, descending: o.descendingFirst)),
              child: Text(o.label),
            ),
        ],
        builder: (context, controller, _) => OutlinedButton.icon(
          onPressed: () => controller.isOpen ? controller.close() : controller.open(),
          icon: const Icon(Icons.sort, size: 18),
          label: Text('Sort: ${current.label}'),
        ),
      ),
      const SizedBox(width: 4),
      IconButton(
        tooltip: 'Sorted $hint; click to reverse',
        icon: Icon(value.descending ? Icons.arrow_downward : Icons.arrow_upward, size: 20),
        onPressed: () => onChanged((key: value.key, descending: !value.descending)),
      ),
    ]);
  }
}

/// A table column header that sorts by [sortKey] when clicked, with an arrow when active.
/// Clicking the active column again reverses the direction.
class SortableHeader extends StatelessWidget {
  const SortableHeader({
    super.key,
    required this.label,
    required this.sortKey,
    required this.options,
    required this.value,
    required this.onChanged,
    this.alignRight = false,
  });
  final String label;
  final String sortKey;
  final List<SortOption> options;
  final SortState value;
  final ValueChanged<SortState> onChanged;
  final bool alignRight;

  @override
  Widget build(BuildContext context) {
    final active = value.key == sortKey;
    final option = options.firstWhere((o) => o.key == sortKey);
    return InkWell(
      borderRadius: BorderRadius.circular(4),
      onTap: () => onChanged((key: sortKey, descending: active ? !value.descending : option.descendingFirst)),
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 4, horizontal: 2),
        child: Row(
          mainAxisAlignment: alignRight ? MainAxisAlignment.end : MainAxisAlignment.start,
          children: [
            Flexible(
              child: Text(
                label,
                style: active ? const TextStyle(fontWeight: FontWeight.w700) : null,
              ),
            ),
            if (active) ...[
              const SizedBox(width: 4),
              Icon(value.descending ? Icons.arrow_downward : Icons.arrow_upward, size: 14),
            ],
          ],
        ),
      ),
    );
  }
}

class StatusDot extends StatelessWidget {
  const StatusDot({super.key, required this.ok, this.size = 10});
  final bool ok;
  final double size;

  @override
  Widget build(BuildContext context) => Container(
        width: size,
        height: size,
        decoration: BoxDecoration(shape: BoxShape.circle, color: ok ? Colors.green.shade500 : Colors.orange.shade600),
      );
}

Future<bool> confirmDialog(BuildContext context,
    {required String title, required String message, String confirm = 'Confirm', bool destructive = false}) async {
  final result = await showDialog<bool>(
    context: context,
    builder: (ctx) => AlertDialog(
      title: Text(title),
      content: Text(message),
      actions: [
        TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
        FilledButton(
          style: destructive ? FilledButton.styleFrom(backgroundColor: Theme.of(ctx).colorScheme.error) : null,
          onPressed: () => Navigator.pop(ctx, true),
          child: Text(confirm),
        ),
      ],
    ),
  );
  return result ?? false;
}

void showMessage(BuildContext context, String message, {bool error = false}) {
  final scheme = Theme.of(context).colorScheme;
  ScaffoldMessenger.of(context).showSnackBar(SnackBar(
    content: Text(message),
    backgroundColor: error ? scheme.error : null,
    behavior: SnackBarBehavior.floating,
    width: 520,
  ));
}

/// Runs an async backend action with success/error feedback.
Future<T?> runAction<T>(BuildContext context, Future<T> Function() action, {String? success}) async {
  try {
    final result = await action();
    if (context.mounted && success != null) showMessage(context, success);
    return result;
  } catch (e) {
    if (context.mounted) showMessage(context, e.toString(), error: true);
    return null;
  }
}

const _native = MethodChannel('undo/native');

/// Native folder picker returning a filesystem path, or null when cancelled.
///
/// Windows: the system folder dialog, through the runner's "undo/native" channel.
/// Linux: zenity, then kdialog, whichever is installed; the channel remains mockable in tests.
Future<String?> pickFolder(String title) async {
  if (Platform.isWindows) {
    return _native.invokeMethod<String>('pickFolder', {'title': title});
  }
  if (Platform.isLinux) {
    try {
      return await _native.invokeMethod<String>('pickFolder', {'title': title});
    } on MissingPluginException {
      // The Linux runner has no native handler; fall back to the installed desktop tools.
    }
  }
  final tools = <List<String>>[
    ['zenity', '--file-selection', '--directory', '--title=$title'],
    ['kdialog', '--getexistingdirectory', Platform.environment['HOME'] ?? '/', '--title', title],
  ];
  for (final cmd in tools) {
    try {
      final result = await Process.run(cmd.first, cmd.sublist(1));
      final out = (result.stdout as String).trim();
      return result.exitCode == 0 && out.isNotEmpty ? out : null;
    } on ProcessException {
      continue; // not installed: try the next one
    }
  }
  throw Exception('No folder picker found: install zenity or kdialog, or type the path.');
}
