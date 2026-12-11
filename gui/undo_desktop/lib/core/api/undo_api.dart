// Typed client for the Undo local API (/api/v1). All business logic lives in the backend.
import 'package:dio/dio.dart';

import '../models/models.dart';
import 'discovery.dart';

class ApiException implements Exception {
  ApiException(this.code, this.message, {this.status});
  final String code;
  final String message;
  final int? status;

  bool get isConnection => code == 'connection';

  @override
  String toString() => message;
}

class UndoApi {
  UndoApi(this.endpoint)
      : _dio = Dio(BaseOptions(
          baseUrl: endpoint.baseUrl,
          headers: {'Authorization': 'Bearer ${endpoint.token}'},
          connectTimeout: const Duration(seconds: 5),
          receiveTimeout: const Duration(minutes: 30),
        ));

  final DaemonEndpoint endpoint;
  final Dio _dio;

  Future<T> _req<T>(String method, String path, {Map<String, dynamic>? query, Object? body}) async {
    try {
      final resp = await _dio.request<T>(
        path,
        data: body,
        queryParameters: query?..removeWhere((_, v) => v == null),
        options: Options(method: method),
      );
      return resp.data as T;
    } on DioException catch (e) {
      final data = e.response?.data;
      if (data is Map && data['error'] is Map) {
        final err = data['error'] as Map;
        throw ApiException(err['code'] as String? ?? 'error', err['message'] as String? ?? 'Request failed',
            status: e.response?.statusCode);
      }
      if (e.response == null) {
        throw ApiException('connection', 'Cannot reach the Undo daemon (${e.message ?? e.type.name})');
      }
      throw ApiException('http_${e.response?.statusCode}', 'Request failed: ${e.response?.statusCode}',
          status: e.response?.statusCode);
    }
  }

  Map<String, dynamic> _m(Object? v) => v as Map<String, dynamic>;
  List<Map<String, dynamic>> _l(Object? v) => (v as List).cast<Map<String, dynamic>>();

  // ----------------------------------------------------------------- status
  Future<StatusInfo> status() async => StatusInfo.fromJson(_m(await _req<Object>('GET', '/status')));
  Future<void> shutdown() => _req<Object>('POST', '/daemon/shutdown');

  // ----------------------------------------------------------------- roots
  Future<List<RootInfo>> roots() async => _l(await _req<Object>('GET', '/roots')).map(RootInfo.fromJson).toList();
  Future<RootInfo> addRoot(String path, {bool scan = true}) async =>
      RootInfo.fromJson(_m(_m(await _req<Object>('POST', '/roots', body: {'path': path, 'scan': scan}))['root']));
  Future<RootInfo> setRootEnabled(int id, bool enabled) async =>
      RootInfo.fromJson(_m(await _req<Object>('PATCH', '/roots/$id', body: {'enabled': enabled})));
  Future<void> removeRoot(int id, {bool purge = false}) =>
      _req<Object>('DELETE', '/roots/$id', query: {'purge': purge});
  Future<List<ReconcileReport>> scan({Object? target, bool deep = false}) async =>
      _l(await _req<Object>('POST', '/scan', body: {'target': target, 'deep': deep}))
          .map(ReconcileReport.fromJson)
          .toList();

  // ----------------------------------------------------------------- files & history
  Future<FilePage> files({
    String? query,
    bool includeDeleted = false,
    int? rootId,
    String sort = 'path',
    bool descending = false,
    int limit = 500,
    int offset = 0,
  }) async =>
      FilePage.fromJson(_m(await _req<Object>('GET', '/files', query: {
        'query': (query == null || query.isEmpty) ? null : query,
        'include_deleted': includeDeleted,
        'root_id': rootId,
        'sort': sort,
        'descending': descending,
        'limit': limit,
        'offset': offset,
      })));
  Future<FileHistory> fileHistory(int fileId) async =>
      FileHistory.fromJson(_m(await _req<Object>('GET', '/history/files/$fileId')));
  Future<List<VersionInfo>> activity({int limit = 200}) async =>
      _l(await _req<Object>('GET', '/history/log', query: {'limit': limit})).map(VersionInfo.fromJson).toList();
  Future<VersionDetail> version(int id) async => VersionDetail.fromJson(_m(await _req<Object>('GET', '/versions/$id')));
  Future<VersionContent> preview(int id) async =>
      VersionContent.fromJson(_m(await _req<Object>('GET', '/versions/$id/preview')));
  /// Temporary read-only copy of a version to open in its app (`undo open`).
  Future<OpenedVersion> openVersion(int id) async =>
      OpenedVersion.fromJson(_m(await _req<Object>('POST', '/versions/$id/open')));

  /// Write one version into a .zip: [destination] is a folder (the .zip is named for you) or a
  /// path ending in .zip (`undo export`).
  Future<ExportResult> exportVersion(int id, String destination, {bool overwrite = false}) async =>
      ExportResult.fromJson(_m(await _req<Object>('POST', '/versions/$id/export',
          body: {'destination': destination, 'overwrite': overwrite})));

  /// Delete all temporary copies made by [openVersion] (`undo open --clean`).
  Future<OpenedCleanup> clearOpened() async =>
      OpenedCleanup.fromJson(_m(await _req<Object>('DELETE', '/opened')));
  Future<VersionDiff> diff(int a, int b) async =>
      VersionDiff.fromJson(_m(await _req<Object>('GET', '/versions/diff', query: {'a': a, 'b': b})));

  /// A stored version compared with the file on disk ([path], default: the file's location).
  Future<VersionDiff> diffWithFile(int versionId, {String? path}) async => VersionDiff.fromFileJson(
      _m(await _req<Object>('GET', '/versions/$versionId/diff-file', query: {'path': ?path})));

  // ----------------------------------------------------------------- merge (resolve a restore)
  Future<MergeSource> mergeSource(int versionId, {String? path}) async => MergeSource.fromJson(
      _m(await _req<Object>('GET', '/versions/$versionId/merge-source', query: {'path': ?path})));

  /// Write the merged [text]; the file's current content is saved as a version first.
  Future<MergeWriteResult> mergeWrite(String path, String text, {required int versionId, String? expectedHash}) async =>
      MergeWriteResult.fromJson(_m(await _req<Object>('POST', '/merge/write', body: {
        'path': path,
        'text': text,
        'version_id': versionId,
        'expected_hash': expectedHash,
      })));

  Future<List<MergeDraft>> mergeDrafts() async => [
        for (final d in (await _req<Object>('GET', '/merge/drafts')) as List)
          MergeDraft.fromJson((d as Map).cast<String, dynamic>()),
      ];

  Future<MergeDraft> saveMergeDraft(String path,
          {required int versionId, required String text, required Map<String, String> choices, required bool edited}) async =>
      MergeDraft.fromJson(_m(await _req<Object>('PUT', '/merge/draft', body: {
        'path': path,
        'version_id': versionId,
        'text': text,
        'choices': choices,
        'edited': edited,
      })));

  /// Keep a finished merge with Undo without touching the file; the next restore of
  /// [versionId] to [path] writes it.
  Future<MergeDraft> saveMergeResolution(String path,
          {required int versionId,
          required String text,
          required Map<String, String> choices,
          required bool edited,
          String? expectedHash}) async =>
      MergeDraft.fromJson(_m(await _req<Object>('PUT', '/merge/resolution', body: {
        'path': path,
        'version_id': versionId,
        'text': text,
        'choices': choices,
        'edited': edited,
        'expected_hash': expectedHash,
      })));

  Future<void> deleteMergeDraft(String path) => _req<Object>('DELETE', '/merge/draft', query: {'path': path});

  // ----------------------------------------------------------------- restore
  Future<RestoreResult> restoreVersion(int versionId, {String? destination, bool overwrite = false, bool dryRun = true}) async =>
      RestoreResult.fromJson(_m(await _req<Object>('POST', '/restore/version', body: {
        'version_id': versionId,
        'destination': destination,
        'overwrite': overwrite,
        'dry_run': dryRun,
      })));
  /// A file or a whole folder as it was at [at] (a folder restore only touches files that existed
  /// in it then; nothing is deleted). Same as `undo restore PATH --at TIME`.
  Future<RestoreResult> restoreAt(String path, DateTime at, {String? destination, bool overwrite = false, bool dryRun = true}) async =>
      RestoreResult.fromJson(_m(await _req<Object>('POST', '/restore', body: {
        'path': path,
        'at': at.toUtc().toIso8601String(),
        'destination': destination,
        'overwrite': overwrite,
        'dry_run': dryRun,
      })));
  Future<RestoreResult> recover(String path, {String? destination, bool overwrite = false, bool dryRun = true}) async =>
      RestoreResult.fromJson(_m(await _req<Object>('POST', '/restore/recover', body: {
        'path': path,
        'destination': destination,
        'overwrite': overwrite,
        'dry_run': dryRun,
      })));

  // ----------------------------------------------------------------- removing history
  /// Remove the history of a file or folder; with [before], only versions older than that
  /// (each file's latest version is kept). Same as `undo forget PATH [--before]`.
  Future<ForgetResult> forget(String path, {DateTime? before, bool dryRun = true}) async =>
      ForgetResult.fromJson(_m(await _req<Object>('POST', '/history/forget', body: {
        'path': path,
        'before': before?.toUtc().toIso8601String(),
        'dry_run': dryRun,
      })));

  /// Delete individual versions (not a file's latest version, not snapshot versions).
  Future<ForgetResult> deleteVersions(List<int> ids, {bool dryRun = false}) async =>
      ForgetResult.fromJson(_m(await _req<Object>('POST', '/versions/delete', body: {
        'version_ids': ids,
        'dry_run': dryRun,
      })));

  // ----------------------------------------------------------------- snapshots
  Future<List<SnapshotInfo>> snapshots() async =>
      _l(await _req<Object>('GET', '/snapshots')).map(SnapshotInfo.fromJson).toList();
  Future<SnapshotInfo> createSnapshot(String name, {String? description, int? rootId}) async =>
      SnapshotInfo.fromJson(_m(await _req<Object>('POST', '/snapshots',
          body: {'name': name, 'description': description, 'root': rootId, 'scan': true})));
  Future<SnapshotDiff> diffSnapshots(int a, int b) async =>
      SnapshotDiff.fromJson(_m(await _req<Object>('GET', '/snapshots/$a/diff/$b')));
  Future<RestoreResult> restoreSnapshot(int id, {String? destination, bool overwrite = false, bool dryRun = true}) async =>
      RestoreResult.fromJson(_m(await _req<Object>('POST', '/snapshots/$id/restore',
          body: {'destination': destination, 'overwrite': overwrite, 'dry_run': dryRun})));
  Future<void> deleteSnapshot(int id) => _req<Object>('DELETE', '/snapshots/$id');

  /// The automatic-snapshot schedule and when the next one is due (`undo snapshot schedule`).
  Future<SnapshotSchedule> snapshotSchedule() async =>
      SnapshotSchedule.fromJson(_m(await _req<Object>('GET', '/snapshots/schedule')));

  /// Write every file of a snapshot into a .zip (`undo snapshot export`).
  Future<ExportResult> exportSnapshot(int id, String destination, {bool overwrite = false}) async =>
      ExportResult.fromJson(_m(await _req<Object>('POST', '/snapshots/$id/export',
          body: {'destination': destination, 'overwrite': overwrite})));

  /// The newest release on GitHub; [force] asks now instead of reusing a recent check.
  Future<UpdateInfo> checkUpdate({bool force = false}) async =>
      UpdateInfo.fromJson(_m(await _req<Object>('GET', '/updates', query: {'force': force})));

  /// Rename a snapshot and/or change its description (an empty description clears it).
  Future<SnapshotInfo> renameSnapshot(int id, {String? name, String? description}) async =>
      SnapshotInfo.fromJson(_m(await _req<Object>('PATCH', '/snapshots/$id', body: {
        'name': ?name,
        'description': ?description,
      })));

  // ----------------------------------------------------------------- storage
  Future<StorageStats> storageStats() async => StorageStats.fromJson(_m(await _req<Object>('GET', '/storage/stats')));
  Future<VerifyReport> verify({bool full = true}) async =>
      VerifyReport.fromJson(_m(await _req<Object>('POST', '/storage/verify', body: {'full': full, 'repair': true})));
  Future<GcReport> gc({required bool dryRun}) async =>
      GcReport.fromJson(_m(await _req<Object>('POST', '/storage/gc', body: {'dry_run': dryRun})));
  Future<RetentionReport> retention({required bool dryRun}) async =>
      RetentionReport.fromJson(_m(await _req<Object>('POST', '/storage/retention', body: {'dry_run': dryRun})));

  /// Health checks, like `undo doctor`.
  Future<List<DoctorCheck>> doctor() async =>
      _l(await _req<Object>('GET', '/doctor')).map(DoctorCheck.fromJson).toList();

  /// Files not captured, and why, like `undo skipped [--root ID]`.
  Future<List<SkipInfo>> skippedFiles({int? rootId, int limit = 1000}) async =>
      _l(await _req<Object>('GET', '/files/skipped', query: {'root_id': rootId, 'limit': limit}))
          .map(SkipInfo.fromJson)
          .toList();

  // ----------------------------------------------------------------- settings
  Future<Map<String, dynamic>> settings() async => _m(await _req<Object>('GET', '/settings'));
  Future<Map<String, dynamic>> updateSettings(Map<String, dynamic> values) async =>
      _m(await _req<Object>('PATCH', '/settings', body: values));
  Future<List<ExclusionInfo>> exclusions() async =>
      _l(await _req<Object>('GET', '/exclusions')).map(ExclusionInfo.fromJson).toList();
  Future<void> addExclusion(String pattern) => _req<Object>('POST', '/exclusions', body: {'pattern': pattern});
  Future<void> removeExclusion(String pattern, {int? rootId}) =>
      _req<Object>('POST', '/exclusions/remove', body: {'pattern': pattern, 'root': rootId});
}
