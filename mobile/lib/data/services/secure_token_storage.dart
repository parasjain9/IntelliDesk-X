import 'package:flutter_secure_storage/flutter_secure_storage.dart';

/// Abstraction over encrypted token storage (easy to fake in tests).
abstract interface class TokenStorage {
  Future<void> saveSession({
    required String accessToken,
    required int expiresInSeconds,
  });

  Future<String?> readAccessToken();

  Future<DateTime?> readExpiresAt();

  Future<bool> isTokenExpired({DateTime? now, Duration clockSkew});

  Future<void> clear();
}

/// Encrypted Keychain/Keystore-backed JWT persistence using flutter_secure_storage.
///
/// Never stores tokens in plain SharedPreferences and never logs token values.
class SecureTokenStorage implements TokenStorage {
  SecureTokenStorage({FlutterSecureStorage? storage})
      : _storage = storage ?? const FlutterSecureStorage();

  static const String _tokenKey = 'intellidesk_access_token';
  static const String _expiresAtKey = 'intellidesk_token_expires_at';

  final FlutterSecureStorage _storage;

  @override
  Future<void> saveSession({
    required String accessToken,
    required int expiresInSeconds,
  }) async {
    final expiresAt = DateTime.now()
        .toUtc()
        .add(Duration(seconds: expiresInSeconds > 0 ? expiresInSeconds : 0));

    await _storage.write(key: _tokenKey, value: accessToken);
    await _storage.write(key: _expiresAtKey, value: expiresAt.toIso8601String());
  }

  @override
  Future<String?> readAccessToken() async {
    final token = await _storage.read(key: _tokenKey);
    if (token == null || token.trim().isEmpty) return null;
    return token;
  }

  @override
  Future<DateTime?> readExpiresAt() async {
    final raw = await _storage.read(key: _expiresAtKey);
    if (raw == null || raw.trim().isEmpty) return null;
    return DateTime.tryParse(raw)?.toUtc();
  }

  @override
  Future<bool> isTokenExpired({
    DateTime? now,
    Duration clockSkew = const Duration(seconds: 10),
  }) async {
    final expiresAt = await readExpiresAt();
    if (expiresAt == null) return false;
    final reference = (now ?? DateTime.now().toUtc()).add(clockSkew);
    return !expiresAt.isAfter(reference);
  }

  @override
  Future<void> clear() async {
    await _storage.delete(key: _tokenKey);
    await _storage.delete(key: _expiresAtKey);
  }
}
