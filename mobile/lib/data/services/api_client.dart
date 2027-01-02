import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;

import 'package:intellidesk_x/core/config/app_config.dart';
import 'package:intellidesk_x/core/utils/app_error.dart';

const Set<String> _loopbackHosts = {
  'localhost',
  '127.0.0.1',
  '0.0.0.0',
  '::1',
};

/// Centralized HTTP client with timeout, Bearer auth injection, and typed errors.
///
/// Never logs passwords, tokens, or Authorization headers.
class ApiClient {
  ApiClient({
    required String baseUrl,
    http.Client? httpClient,
    this.timeout = defaultTimeout,
    this.requireHttps = kReleaseMode,
  })  : _baseUrl = baseUrl.trim().replaceAll(RegExp(r'/+$'), ''),
        _httpClient = httpClient ?? http.Client();

  static const Duration defaultTimeout = AppConfig.defaultRequestTimeout;

  final String _baseUrl;
  final http.Client _httpClient;
  final Duration timeout;
  final bool requireHttps;

  Uri _buildUri(String path) {
    if (_baseUrl.isEmpty) {
      throw const ConfigurationFailure(
        'API_BASE_URL is not configured. Run with --dart-define=API_BASE_URL=<backend-url>.',
      );
    }
    final parsedBase = Uri.tryParse(_baseUrl);
    if (parsedBase == null ||
        !parsedBase.hasScheme ||
        !parsedBase.hasAuthority ||
        (parsedBase.scheme != 'http' && parsedBase.scheme != 'https')) {
      throw const ConfigurationFailure(
        'API_BASE_URL must be a valid http:// or https:// URL.',
      );
    }

    if (requireHttps) {
      if (parsedBase.scheme != 'https') {
        throw const ConfigurationFailure(
          'API_BASE_URL must use HTTPS in production/release builds.',
        );
      }
      final host = parsedBase.host.trim().toLowerCase();
      if (host.isEmpty ||
          _loopbackHosts.contains(host) ||
          host.endsWith('.localhost')) {
        throw const ConfigurationFailure(
          'API_BASE_URL must not target localhost or loopback hosts in production/release builds.',
        );
      }
    }

    final normalizedPath = path.startsWith('/') ? path : '/$path';
    return Uri.parse('$_baseUrl$normalizedPath');
  }

  Map<String, String> _buildHeaders({String? bearerToken}) {
    final headers = <String, String>{
      'Content-Type': 'application/json',
      'Accept': 'application/json',
    };
    if (bearerToken != null && bearerToken.isNotEmpty) {
      headers['Authorization'] = 'Bearer $bearerToken';
    }
    return headers;
  }

  Future<Map<String, dynamic>> getJson(
    String path, {
    String? bearerToken,
  }) async {
    final uri = _buildUri(path);
    final response = await _send(
      () => _httpClient
          .get(uri, headers: _buildHeaders(bearerToken: bearerToken))
          .timeout(timeout),
    );
    return _decodeObject(response);
  }

  Future<List<dynamic>> getJsonList(
    String path, {
    String? bearerToken,
  }) async {
    final uri = _buildUri(path);
    final response = await _send(
      () => _httpClient
          .get(uri, headers: _buildHeaders(bearerToken: bearerToken))
          .timeout(timeout),
    );
    return _decodeList(response);
  }

  Future<Map<String, dynamic>> postJson(
    String path, {
    required Map<String, dynamic> body,
    String? bearerToken,
  }) async {
    final uri = _buildUri(path);
    final response = await _send(
      () => _httpClient
          .post(
            uri,
            headers: _buildHeaders(bearerToken: bearerToken),
            body: jsonEncode(body),
          )
          .timeout(timeout),
    );
    return _decodeObject(response);
  }

  Future<Map<String, dynamic>> patchJson(
    String path, {
    required Map<String, dynamic> body,
    String? bearerToken,
  }) async {
    final uri = _buildUri(path);
    final response = await _send(
      () => _httpClient
          .patch(
            uri,
            headers: _buildHeaders(bearerToken: bearerToken),
            body: jsonEncode(body),
          )
          .timeout(timeout),
    );
    return _decodeObject(response);
  }

  Future<http.Response> _send(Future<http.Response> Function() request) async {
    try {
      return await request();
    } on TimeoutException catch (err) {
      throw NetworkFailure(
        'The request timed out. Please check your connection and try again.',
        cause: err,
      );
    } on SocketException catch (err) {
      throw NetworkFailure(
        'Unable to reach the IntelliDesk X server. Please check your connection.',
        cause: err,
      );
    } on http.ClientException catch (err) {
      throw NetworkFailure(
        'A network error occurred while contacting the server.',
        cause: err,
      );
    }
  }

  Map<String, dynamic> _decodeObject(http.Response response) {
    final statusCode = response.statusCode;
    final dynamic parsed = _tryDecodeJson(response.body);

    if (statusCode >= 200 && statusCode < 300) {
      if (parsed is Map<String, dynamic>) {
        return parsed;
      }
      throw ApiFailure(
        'Received an unexpected response format from the server.',
        statusCode: statusCode,
      );
    }

    throw _buildError(response, parsed);
  }

  List<dynamic> _decodeList(http.Response response) {
    final statusCode = response.statusCode;
    final dynamic parsed = _tryDecodeJson(response.body);

    if (statusCode >= 200 && statusCode < 300) {
      if (parsed is List<dynamic>) {
        return parsed;
      }
      throw ApiFailure(
        'Received an unexpected response format from the server.',
        statusCode: statusCode,
      );
    }

    throw _buildError(response, parsed);
  }

  AppFailure _buildError(http.Response response, dynamic parsed) {
    final statusCode = response.statusCode;
    final message = _extractErrorMessage(parsed, statusCode);
    final code = _extractErrorCode(parsed);
    final retryAfterSeconds = _extractRetryAfter(response.headers);
    if (statusCode == 401 || statusCode == 403 || statusCode == 409) {
      return AuthFailure(
        message,
        statusCode: statusCode,
        code: code,
        retryAfterSeconds: retryAfterSeconds,
      );
    }
    if (statusCode == 422) {
      return ValidationFailure(message);
    }
    return ApiFailure(
      message,
      statusCode: statusCode,
      retryAfterSeconds: retryAfterSeconds,
    );
  }

  String? _extractErrorCode(dynamic parsed) {
    if (parsed is Map<String, dynamic>) {
      final code = parsed['code'];
      if (code is String && code.trim().isNotEmpty) {
        return code.trim();
      }
    }
    return null;
  }

  int? _extractRetryAfter(Map<String, String> headers) {
    for (final entry in headers.entries) {
      if (entry.key.toLowerCase() == 'retry-after') {
        final parsed = int.tryParse(entry.value.trim());
        if (parsed != null && parsed > 0) {
          return parsed;
        }
      }
    }
    return null;
  }

  dynamic _tryDecodeJson(String body) {
    if (body.trim().isEmpty) return null;
    try {
      return jsonDecode(body);
    } on FormatException {
      return null;
    }
  }

  String _extractErrorMessage(dynamic parsed, int statusCode) {
    // Never echo backend error payloads for 5xx responses.
    if (statusCode >= 500) {
      return 'A server error occurred. Please try again later.';
    }

    if (parsed is Map<String, dynamic>) {
      final detail = parsed['detail'];
      if (detail is String && detail.trim().isNotEmpty) {
        return detail.trim();
      }
      if (detail is List && detail.isNotEmpty) {
        final first = detail.first;
        if (first is Map<String, dynamic> && first['msg'] is String) {
          return (first['msg'] as String).trim();
        }
      }
    }

    if (statusCode == 401) {
      return 'Incorrect email or password.';
    }
    if (statusCode == 403) {
      return 'You do not have permission to perform this action.';
    }
    return 'Request failed (HTTP $statusCode).';
  }
}
