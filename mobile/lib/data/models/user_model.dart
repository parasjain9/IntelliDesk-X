/// Matches backend `app.schemas.auth.UserResponse`.
class UserModel {
  const UserModel({
    required this.id,
    required this.fullName,
    required this.email,
    required this.role,
    required this.isActive,
    this.isEmailVerified = false,
    this.emailVerifiedAt,
    required this.createdAt,
    required this.updatedAt,
  });

  final int id;
  final String fullName;
  final String email;
  final String role;
  final bool isActive;
  final bool isEmailVerified;
  final DateTime? emailVerifiedAt;
  final DateTime createdAt;
  final DateTime updatedAt;

  String get displayRole => switch (role.toLowerCase()) {
        'admin' => 'Admin',
        'agent' => 'Agent',
        'customer' => 'Customer',
        _ => role,
      };

  String get initials {
    final parts = fullName.trim().split(RegExp(r'\s+')).where((p) => p.isNotEmpty).toList();
    if (parts.isEmpty) return 'U';
    if (parts.length == 1) {
      return parts.first.length >= 2
          ? parts.first.substring(0, 2).toUpperCase()
          : parts.first.toUpperCase();
    }
    return '${parts.first[0]}${parts.last[0]}'.toUpperCase();
  }

  factory UserModel.fromJson(Map<String, dynamic> json) {
    final id = json['id'];
    final fullName = json['full_name'];
    final email = json['email'];
    final role = json['role'];
    final isActive = json['is_active'];
    final createdAt = json['created_at'];
    final updatedAt = json['updated_at'];

    if (id is! int ||
        fullName is! String ||
        email is! String ||
        role is! String ||
        isActive is! bool ||
        createdAt is! String ||
        updatedAt is! String) {
      throw const FormatException('Invalid UserResponse payload.');
    }

    final isEmailVerified = json['is_email_verified'];
    final emailVerifiedAt = json['email_verified_at'];

    return UserModel(
      id: id,
      fullName: fullName,
      email: email,
      role: role,
      isActive: isActive,
      isEmailVerified: isEmailVerified is bool ? isEmailVerified : false,
      emailVerifiedAt:
          emailVerifiedAt is String ? DateTime.tryParse(emailVerifiedAt) : null,
      createdAt: DateTime.parse(createdAt),
      updatedAt: DateTime.parse(updatedAt),
    );
  }
}
