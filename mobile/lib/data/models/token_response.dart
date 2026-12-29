import 'package:intellidesk_x/data/models/user_model.dart';

/// Matches backend `app.schemas.auth.TokenResponse`.
class TokenResponse {
  const TokenResponse({
    required this.accessToken,
    required this.tokenType,
    required this.expiresIn,
    required this.user,
  });

  final String accessToken;
  final String tokenType;
  final int expiresIn;
  final UserModel user;

  factory TokenResponse.fromJson(Map<String, dynamic> json) {
    final accessToken = json['access_token'];
    final tokenType = json['token_type'];
    final expiresIn = json['expires_in'];
    final userJson = json['user'];

    if (accessToken is! String ||
        accessToken.trim().isEmpty ||
        tokenType is! String ||
        expiresIn is! int ||
        userJson is! Map<String, dynamic>) {
      throw const FormatException('Invalid TokenResponse payload.');
    }

    return TokenResponse(
      accessToken: accessToken,
      tokenType: tokenType,
      expiresIn: expiresIn,
      user: UserModel.fromJson(userJson),
    );
  }
}
