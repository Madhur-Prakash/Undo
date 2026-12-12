// Widget tests for the 2.2.0 screens: snapshot compare picker, export as .zip, automatic
// snapshot badge, update banner and check, and the settings sections. They render the real
// pages against a fake API that returns responses recorded from the backend, and fail on any
// layout overflow (text running out of its box).
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:undo_desktop/core/api/discovery.dart';
import 'package:undo_desktop/core/api/undo_api.dart';
import 'package:undo_desktop/core/models/models.dart';
import 'package:undo_desktop/core/providers/providers.dart';
import 'package:undo_desktop/features/dashboard/overview_page.dart';
import 'package:undo_desktop/features/history/version_details_dialog.dart';
import 'package:undo_desktop/features/settings/settings_page.dart';
import 'package:undo_desktop/features/snapshots/snapshots_page.dart';
import 'package:undo_desktop/shared/widgets.dart';

const _picked = r'D:\Backups';

/// Backend responses (recorded with a long folder path, a manual and an automatic snapshot,
/// and an update check that found 9.9.9).
final Map<String, dynamic> _fx = jsonDecode(_fixture) as Map<String, dynamic>;
Map<String, dynamic> _m(String k) => Map<String, dynamic>.from(_fx[k] as Map);
List<Map<String, dynamic>> _l(String k) => (_fx[k] as List).cast<Map<String, dynamic>>();

class FakeApi implements UndoApi {
  final exports = <String>[];
  int conflicts = 0; // export calls that answer "already exists" before succeeding
  int updateChecks = 0;
  final saved = <Map<String, dynamic>>[];

  @override
  DaemonEndpoint get endpoint => const DaemonEndpoint(baseUrl: 'http://127.0.0.1:1', token: 't', pid: 1);
  @override
  Future<StatusInfo> status() async => StatusInfo.fromJson(_m('status'));
  @override
  Future<List<RootInfo>> roots() async => _l('roots').map(RootInfo.fromJson).toList();
  @override
  Future<List<SnapshotInfo>> snapshots() async => _l('snapshots').map(SnapshotInfo.fromJson).toList();
  @override
  Future<SnapshotDiff> diffSnapshots(int a, int b) async => SnapshotDiff.fromJson(_m('diff'));
  @override
  Future<Map<String, dynamic>> settings() async => _m('settings');
  @override
  Future<List<ExclusionInfo>> exclusions() async => _l('exclusions').map(ExclusionInfo.fromJson).toList();
  @override
  Future<List<VersionInfo>> activity({int limit = 200}) async => _l('activity').map(VersionInfo.fromJson).toList();
  @override
  Future<List<MergeDraft>> mergeDrafts() async => [];
  @override
  Future<VersionDetail> version(int id) async => VersionDetail.fromJson(_m('version'));
  @override
  Future<Map<String, dynamic>> updateSettings(Map<String, dynamic> values) async {
    saved.add(values);
    return _m('settings');
  }
  @override
  Future<SnapshotSchedule> snapshotSchedule() async => SnapshotSchedule.fromJson({
        'schedule': 'daily',
        'every': '6h',
        'at': '09:00',
        'weekday': 'mon',
        'keep': 7,
        'summary': 'Every day at 09:00',
        'next_run': '2030-01-02T09:00:00Z',
        'last_run': '2030-01-01T09:00:00Z',
        'automatic_count': 1,
        'folder_count': 1,
        'daemon_running': true,
      });
  @override
  Future<UpdateInfo> checkUpdate({bool force = false}) async {
    updateChecks++;
    return UpdateInfo.fromJson(_m('update'));
  }

  ExportResult _export(String what, String folder, bool overwrite) {
    if (!overwrite && conflicts > 0) {
      conflicts--;
      throw ApiException('conflict', '$folder\\$what.zip already exists; choose another name or overwrite it',
          status: 409);
    }
    exports.add('$what|$folder|$overwrite');
    return ExportResult.fromJson({'path': '$folder\\$what.zip', 'file_count': 2, 'total_size': 10, 'zip_size': 5});
  }

  @override
  Future<ExportResult> exportSnapshot(int id, String destination, {bool overwrite = false}) async =>
      _export('snapshot$id', destination, overwrite);
  @override
  Future<ExportResult> exportVersion(int id, String destination, {bool overwrite = false}) async =>
      _export('version$id', destination, overwrite);

  @override
  dynamic noSuchMethod(Invocation invocation) =>
      Future<Never>.error(ApiException('test', 'not faked: ${invocation.memberName}'));
}

Future<FakeApi> _pump(WidgetTester tester, Widget page, {Size size = const Size(1280, 800)}) async {
  tester.view.physicalSize = size;
  tester.view.devicePixelRatio = 1.0;
  addTearDown(tester.view.reset);
  TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
      .setMockMethodCallHandler(const MethodChannel('undo/native'), (call) async => _picked);
  final api = FakeApi();
  await tester.pumpWidget(ProviderScope(
    overrides: [apiProvider.overrideWithValue(api)],
    child: MaterialApp(home: Scaffold(body: page)),
  ));
  await _settle(tester);
  return api;
}

/// Lets futures and animations finish (pumpAndSettle can wait forever on a spinner).
Future<void> _settle(WidgetTester tester) async {
  for (var i = 0; i < 12; i++) {
    await tester.pump(const Duration(milliseconds: 100));
  }
}

String get _rootPath => _l('roots').first['path'] as String;

void main() {
  testWidgets('snapshots: auto badge, compare picker, diff', (tester) async {
    await _pump(tester, const SnapshotsPage());
    expect(tester.takeException(), isNull);
    expect(find.text('auto'), findsOneWidget, reason: 'one automatic snapshot carries the badge');

    await tester.tap(find.widgetWithText(OutlinedButton, 'Compare'));
    await _settle(tester);
    expect(find.text('Compare snapshots'), findsOneWidget);
    expect(find.byType(DropdownButtonFormField<int>), findsNWidgets(2));
    expect(tester.takeException(), isNull, reason: 'long labels in the picker must not overflow');

    await tester.tap(find.widgetWithText(FilledButton, 'Compare'));
    await _settle(tester);
    expect(find.textContaining(' → '), findsWidgets);
    expect(find.textContaining('added'), findsWidgets);
    expect(tester.takeException(), isNull);
  });

  testWidgets('snapshots: export asks before overwriting, then reports the .zip', (tester) async {
    final api = await _pump(tester, const SnapshotsPage());
    api.conflicts = 1;
    await tester.tap(find.byTooltip('Export as .zip').first);
    await _settle(tester);
    expect(find.text('Overwrite the .zip?'), findsOneWidget);
    await tester.tap(find.widgetWithText(FilledButton, 'Overwrite'));
    await _settle(tester);
    expect(api.exports.single, endsWith('|$_picked|true'));
    expect(find.textContaining('Exported 2 files'), findsOneWidget);
    expect(find.text('Show folder'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('snapshots: create dialog wraps a long root path inside the field', (tester) async {
    await _pump(tester, const SnapshotsPage());
    await tester.tap(find.widgetWithText(FilledButton, 'Create snapshot'));
    await _settle(tester);
    expect(tester.takeException(), isNull, reason: 'no overflow');
    final field = find.byType(DropdownButtonFormField<int>);
    expect(field, findsOneWidget);
    final pathText = find.descendant(of: field, matching: find.text(_rootPath));
    final textBox = tester.getRect(pathText.first);
    final fieldBox = tester.getRect(field);
    expect(textBox.right, lessThanOrEqualTo(fieldBox.right), reason: 'path stays inside the field');
    expect(textBox.height, greaterThan(30), reason: 'long path wraps onto more lines');
  });

  testWidgets('overview: update banner', (tester) async {
    await _pump(tester, const OverviewPage(), size: const Size(1400, 1000));
    expect(find.textContaining('Undo 9.9.9 is available'), findsOneWidget);
    expect(find.widgetWithText(FilledButton, 'Download'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('settings: automatic snapshots and update check', (tester) async {
    final api = await _pump(tester, const SettingsPage(), size: const Size(1280, 900));
    final scrollable = find.byType(Scrollable).first;
    await tester.scrollUntilVisible(find.text('Automatic snapshots'), 400, scrollable: scrollable);
    expect(find.text('Every day'), findsOneWidget, reason: 'schedule from the settings: daily');
    await tester.scrollUntilVisible(find.text('Check now'), 300, scrollable: scrollable);
    await tester.tap(find.text('Check now'));
    await _settle(tester);
    expect(api.updateChecks, 1);
    expect(find.textContaining('Undo 9.9.9 is available'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('settings: schedule controls follow the chosen schedule', (tester) async {
    await _pump(tester, const SettingsPage(), size: const Size(1280, 900));
    final scrollable = find.byType(Scrollable).first;
    await tester.scrollUntilVisible(find.text('Automatic snapshots'), 400, scrollable: scrollable);
    // daily: a time, no interval or day
    expect(find.text('Time'), findsOneWidget);
    expect(find.textContaining('Saved: Every day at 09:00'), findsOneWidget);
    // the time: a button that opens a 24-hour time picker (starts at 09:00); Clear removes it
    expect(find.text('No fixed time'), findsOneWidget);
    await tester.tap(find.text('No fixed time'));
    await _settle(tester);
    expect(find.byType(TimePickerDialog), findsOneWidget);
    await tester.tap(find.text('OK'));
    await _settle(tester);
    expect(find.textContaining('every day at 09:00'), findsOneWidget);
    expect(find.widgetWithText(TextButton, 'Clear'), findsOneWidget);
    await tester.tap(find.widgetWithText(TextButton, 'Clear'));
    await _settle(tester);
    expect(find.text('No fixed time'), findsOneWidget);
    expect(find.text('Every'), findsNothing);
    expect(find.text('Day'), findsNothing);
    expect(find.textContaining('Keep 7: each folder keeps its newest 7'), findsOneWidget);

    Future<void> choose(String label) async {
      await tester.tap(find.text('Every day').first);
      await _settle(tester);
      await tester.tap(find.text(label).last);
      await _settle(tester);
    }

    await choose('Custom interval');
    expect(find.textContaining('Not saved yet'), findsOneWidget, reason: 'changed but not saved');
    expect(find.widgetWithText(FilledButton, 'Save'), findsOneWidget);
    expect(find.text('Every'), findsOneWidget);
    expect(find.text('hours'), findsOneWidget, reason: 'default every = 6h');
    expect(find.text('Time'), findsNothing);
    expect(find.textContaining('every 6 hours'), findsOneWidget);
    expect(tester.takeException(), isNull);

    await tester.tap(find.text('Custom interval').first);
    await _settle(tester);
    await tester.tap(find.text('Every week').last);
    await _settle(tester);
    expect(find.text('Day'), findsOneWidget);
    expect(find.text('Time'), findsOneWidget);
    expect(find.textContaining('every Monday at'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('settings: saving keeps the page where it was', (tester) async {
    final api = await _pump(tester, const SettingsPage(), size: const Size(1280, 900));
    final scrollable = find.byType(Scrollable).first;
    await tester.scrollUntilVisible(find.text('Automatic snapshots'), 400, scrollable: scrollable);
    final before = tester.state<ScrollableState>(scrollable).position.pixels;
    expect(before, greaterThan(200), reason: 'scrolled down to the schedule card');

    await tester.tap(find.text('Every day').first);
    await _settle(tester);
    await tester.tap(find.text('Every hour').last);
    await _settle(tester);
    await tester.tap(find.widgetWithText(FilledButton, 'Save'));
    await _settle(tester);
    expect(api.saved.single, {'snapshots': {'schedule': 'hourly'}});

    final after = tester.state<ScrollableState>(find.byType(Scrollable).first).position.pixels;
    expect(after, before, reason: 'the page did not jump to the top after saving');
    expect(tester.takeException(), isNull);
  });

  testWidgets('snapshots page shows the schedule line', (tester) async {
    await _pump(tester, const SnapshotsPage());
    expect(find.textContaining('Automatic snapshots: Every day at 09:00'), findsOneWidget);
    expect(find.widgetWithText(TextButton, 'Change'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('version details: export as .zip', (tester) async {
    final versionId = (_m('version')['version'] as Map)['id'] as int;
    final api = await _pump(tester, VersionDetailsDialog(versionId: versionId), size: const Size(1400, 900));
    await tester.tap(find.text('Export .zip'));
    await _settle(tester);
    expect(api.exports.single, 'version$versionId|$_picked|false');
    expect(tester.takeException(), isNull);
  });

  testWidgets('toolbar dropdown with maxWidth wraps a long path instead of cutting it', (tester) async {
    tester.view.physicalSize = const Size(1280, 800);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(MaterialApp(
      home: Scaffold(
        body: Row(children: [
          const Expanded(child: TextField()),
          AppDropdown<int>(
            value: 1,
            maxWidth: 320,
            items: [DropdownMenuItem(value: 1, child: Text(_rootPath))],
            onChanged: (_) {},
          ),
        ]),
      ),
    ));
    expect(tester.takeException(), isNull);
    final box = tester.getRect(find.byType(AppDropdown<int>));
    expect(box.width, lessThanOrEqualTo(320));
    final text = tester.getRect(find.text(_rootPath).first);
    expect(text.right, lessThanOrEqualTo(box.right));
    expect(text.height, greaterThan(30), reason: 'the long path wraps');
  });

  testWidgets('snapshots page fits a narrow window', (tester) async {
    await _pump(tester, const SnapshotsPage(), size: const Size(900, 700));
    expect(tester.takeException(), isNull);
  });
}

const _fixture = r'''{"status":{"initialized":true,"data_dir":"C:\\Users\\me\\Documents\\data","daemon_running":false,"daemon":null,"root_count":1,"file_count":2,"deleted_file_count":0,"version_count":3,"snapshot_count":2,"skipped_count":0,"stored_bytes":5,"logical_bytes":5,"update":{"current":"2.2.0","latest":"9.9.9","update_available":true,"url":"https://github.com/Madhur-Prakash/Undo/releases/tag/v9.9.9","checked_at":"2026-12-11T16:52:43.246438Z","error":null}},"roots":[{"id":1,"path":"C:\\Users\\me\\Documents\\college\\minor project\\codebase\\a very long folder name so that the path does not fit a very long folder name so that the path does not fit","platform":"windows","enabled":true,"created_at":"2026-12-11T16:52:42.142944Z","last_scan_at":"2026-12-11T16:52:43.242438Z","file_count":2,"deleted_file_count":0,"version_count":3,"watch_mode":null,"configuration":{}}],"snapshots":[{"id":2,"name":"auto 2026-12-11 22:22","description":"Taken automatically (daily)","created_at":"2026-12-11T16:52:43.242438Z","root_id":1,"root_path":"C:\\Users\\me\\Documents\\college\\minor project\\codebase\\a very long folder name so that the path does not fit a very long folder name so that the path does not fit","file_count":2,"total_size":3,"automatic":true},{"id":1,"name":"before cleanup","description":"manual snapshot","created_at":"2026-12-11T16:52:43.226891Z","root_id":1,"root_path":"C:\\Users\\me\\Documents\\college\\minor project\\codebase\\a very long folder name so that the path does not fit a very long folder name so that the path does not fit","file_count":2,"total_size":3,"automatic":false}],"diff":{"a":{"id":1,"name":"before cleanup","description":"manual snapshot","created_at":"2026-12-11T16:52:43.226891Z","root_id":1,"root_path":"C:\\Users\\me\\Documents\\college\\minor project\\codebase\\a very long folder name so that the path does not fit a very long folder name so that the path does not fit","file_count":2,"total_size":3,"automatic":false},"b":{"id":2,"name":"auto 2026-12-11 22:22","description":"Taken automatically (daily)","created_at":"2026-12-11T16:52:43.242438Z","root_id":1,"root_path":"C:\\Users\\me\\Documents\\college\\minor project\\codebase\\a very long folder name so that the path does not fit a very long folder name so that the path does not fit","file_count":2,"total_size":3,"automatic":true},"added":[],"removed":[],"modified":[],"unchanged":2},"settings":{"compression":{"enabled":true,"level":3,"min_size":64,"skip_extensions":[".7z",".aac",".apk",".avi",".avif",".br",".bz2",".docx",".epub",".flac",".gif",".gz",".heic",".jar",".jpeg",".jpg",".lz4",".m4a",".m4v",".mkv",".mov",".mp3",".mp4",".odp",".ods",".odt",".ogg",".opus",".png",".pptx",".rar",".tgz",".webm",".webp",".woff",".woff2",".xlsx",".xz",".zip",".zst"]},"chunking":{"enabled":false,"chunk_size":4194304,"min_file_size":16777216},"capture":{"max_file_size":4294967296,"debounce_seconds":1.0,"stable_seconds":0.5,"retry_seconds":2.0,"max_retries":5,"max_concurrent":2},"monitor":{"reconcile_interval_seconds":3600,"initial_scan":true,"force_polling":false,"polling_interval_seconds":10.0,"event_queue_size":10000,"follow_symlinks":false,"exclude_hidden":false},"retention":{"keep_all":true,"keep_last":null,"keep_days":null,"daily_days":null,"weekly_weeks":null,"max_storage_bytes":null,"interval_seconds":86400},"exclusions":{"defaults":[".git/",".hg/",".svn/","node_modules/","__pycache__/",".venv/",".mypy_cache/",".pytest_cache/",".ruff_cache/",".tox/","*.tmp","*.temp","*.swp","*.swx","*~","~$*",".~lock.*#",".DS_Store","Thumbs.db","*.whl","*.egg","*.egg-info/",".eggs/","pip-wheel-metadata/","site-packages/","__pypackages__/","venv/",".nox/","*.pyc","*.pyo",".npm/",".pnpm-store/",".yarn/","bower_components/","jspm_packages/","target/",".cargo/",".rustup/","*.crate","*.log"],"defaults_version":3},"api":{"host":"127.0.0.1","port":47821,"allow_remote":false},"daemon":{"autostart":true,"gc_interval_seconds":86400,"gc_grace_seconds":3600,"verify_interval_seconds":0,"log_level":"INFO"},"ui":{"theme":"system"},"snapshots":{"schedule":"daily","keep":7},"updates":{"check":true},"_info":{"data_dir":"C:\\Users\\me\\Documents\\data","config_path":"C:\\Users\\me\\Documents\\data\\config.json","version":"2.2.0","api_version":"v1"}},"exclusions":[{"id":null,"pattern":".undo-restore-*","root_id":null,"source":"builtin","created_at":null},{"id":null,"pattern":".git/","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":".hg/","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":".svn/","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":"node_modules/","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":"__pycache__/","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":".venv/","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":".mypy_cache/","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":".pytest_cache/","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":".ruff_cache/","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":".tox/","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":"*.tmp","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":"*.temp","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":"*.swp","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":"*.swx","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":"*~","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":"~$*","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":".~lock.*#","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":".DS_Store","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":"Thumbs.db","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":"*.whl","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":"*.egg","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":"*.egg-info/","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":".eggs/","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":"pip-wheel-metadata/","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":"site-packages/","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":"__pypackages__/","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":"venv/","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":".nox/","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":"*.pyc","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":"*.pyo","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":".npm/","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":".pnpm-store/","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":".yarn/","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":"bower_components/","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":"jspm_packages/","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":"target/","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":".cargo/","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":".rustup/","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":"*.crate","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":"*.log","root_id":null,"source":"default","created_at":null},{"id":null,"pattern":"C:\\Users\\me\\Documents\\data","root_id":null,"source":"builtin","created_at":null}],"activity":[{"id":3,"file_id":2,"root_id":1,"relative_path":"report.txt","absolute_path":"C:\\Users\\me\\Documents\\college\\minor project\\codebase\\a very long folder name so that the path does not fit a very long folder name so that the path does not fit\\report.txt","operation":"MODIFY","timestamp":"2026-12-11T16:52:43.219864Z","file_size":2,"blob_hash":"a32d57bd283850e7341c48c7a1aba245654d189aa5711cc3b44965af9cfe3b06","parent_version_id":2,"snapshot_id":null,"metadata":{"mtime_ns":1797007962706248000,"atime_ns":1797007962706248000,"mode":438,"uid":null,"gid":null,"attributes":32}},{"id":2,"file_id":2,"root_id":1,"relative_path":"report.txt","absolute_path":"C:\\Users\\me\\Documents\\college\\minor project\\codebase\\a very long folder name so that the path does not fit a very long folder name so that the path does not fit\\report.txt","operation":"CREATE","timestamp":"2026-12-11T16:52:42.698215Z","file_size":2,"blob_hash":"2a84887509a92ed4c5f4f4acb4aec1232da18970cef84558c77fe0f78336fb82","parent_version_id":null,"snapshot_id":null,"metadata":{"mtime_ns":1797007962063717700,"atime_ns":1797007962063717700,"mode":438,"uid":null,"gid":null,"attributes":32}},{"id":1,"file_id":1,"root_id":1,"relative_path":"sub/b.txt","absolute_path":"C:\\Users\\me\\Documents\\college\\minor project\\codebase\\a very long folder name so that the path does not fit a very long folder name so that the path does not fit\\sub\\b.txt","operation":"CREATE","timestamp":"2026-12-11T16:52:42.693207Z","file_size":1,"blob_hash":"10e5cf3d3c8a4f9f3468c8cc58eea84892a22fdadbc1acb22410190044c1d553","parent_version_id":null,"snapshot_id":null,"metadata":{"mtime_ns":1797007962063717700,"atime_ns":1797007962063717700,"mode":438,"uid":null,"gid":null,"attributes":32}}],"version":{"version":{"id":2,"file_id":2,"root_id":1,"relative_path":"report.txt","absolute_path":"C:\\Users\\me\\Documents\\college\\minor project\\codebase\\a very long folder name so that the path does not fit a very long folder name so that the path does not fit\\report.txt","operation":"CREATE","timestamp":"2026-12-11T16:52:42.698215Z","file_size":2,"blob_hash":"2a84887509a92ed4c5f4f4acb4aec1232da18970cef84558c77fe0f78336fb82","parent_version_id":null,"snapshot_id":null,"metadata":{"mtime_ns":1797007962063717700,"atime_ns":1797007962063717700,"mode":438,"uid":null,"gid":null,"attributes":32}},"file":{"id":2,"root_id":1,"root_path":"C:\\Users\\me\\Documents\\college\\minor project\\codebase\\a very long folder name so that the path does not fit a very long folder name so that the path does not fit","relative_path":"report.txt","absolute_path":"C:\\Users\\me\\Documents\\college\\minor project\\codebase\\a very long folder name so that the path does not fit a very long folder name so that the path does not fit\\report.txt","name":"report.txt","file_type":"file","size":2,"created_at":"2026-12-11T16:52:42.698215Z","last_seen_at":"2026-12-11T16:52:43.219864Z","deleted_at":null,"is_deleted":false,"latest_version_id":3,"version_count":2,"last_modified":"2026-12-11T16:52:42.706248Z","latest_operation":"MODIFY","latest_timestamp":"2026-12-11T16:52:43.219864Z"},"blob":{"hash":"2a84887509a92ed4c5f4f4acb4aec1232da18970cef84558c77fe0f78336fb82","original_size":2,"compressed_size":2,"compression_algorithm":"none","compression_level":null,"storage_kind":"whole","storage_path":"blobs/2a/2a84887509a92ed4c5f4f4acb4aec1232da18970cef84558c77fe0f78336fb82.raw","status":"ok","verified_at":"2026-12-11T16:52:42.691184Z","created_at":"2026-12-11T16:52:42.691184Z","chunk_count":0,"reference_count":1},"previous_version_id":null,"next_version_id":3,"is_text":true},"update":{"current":"2.2.0","latest":"9.9.9","update_available":true,"url":"https://github.com/Madhur-Prakash/Undo/releases/tag/v9.9.9","checked_at":"2026-12-11T16:52:43.246438Z","error":null}}''';
