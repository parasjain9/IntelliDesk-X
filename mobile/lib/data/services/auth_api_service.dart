import 'package:intellidesk_x/data/models/auth_requests.dart';
import 'package:intellidesk_x/data/models/token_response.dart';
import 'package:intellidesk_x/data/models/user_model.dart';
import 'package:intellidesk_x/data/services/api_client.dart';

/// Direct wrapper around the verified FastAPI authentication endpoints.
class AuthApiService {
  const AuthApiService({required this._apiClient});

  static const String registerPath = '/api/v1/auth/register';
  static const String loginPath = '/api/v1/auth/login';
  static const String mePath = '/api/v1/auth/me';

  final ApiClient _apiClient;

  Future<UserModel> register(RegisterRequest request) async {
    final json = await _apiClient.postJson(registerPath, body: request.toJson());
    return UserModel.fromJson(json);
  }

  Future<TokenResponse> login(LoginRequest request) async {
    final json = await _apiClient.postJson(loginPath, body: request.toJson());
    return TokenResponse.fromJson(json);
  }

  Future<UserModel> getCurrentUser(String accessToken) async {
    final json = await _apiClient.getJson(mePath, bearerToken: accessToken);
    return UserModel.fromJson(json);
  }
}
