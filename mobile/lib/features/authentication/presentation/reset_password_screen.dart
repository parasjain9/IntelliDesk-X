import 'package:material_ui/material_ui.dart';

import 'package:intellidesk_x/app/router.dart';
import 'package:intellidesk_x/core/constants/app_constants.dart';
import 'package:intellidesk_x/core/theme/app_colors.dart';
import 'package:intellidesk_x/features/authentication/presentation/auth_banner.dart';
import 'package:intellidesk_x/features/authentication/presentation/auth_scope.dart';
import 'package:intellidesk_x/features/authentication/presentation/auth_shell.dart';
import 'package:intellidesk_x/features/authentication/utils/auth_validators.dart';
import 'package:intellidesk_x/features/authentication/utils/reset_link_parser.dart';

class ResetPasswordScreen extends StatefulWidget {
  const ResetPasswordScreen({
    super.key,
    this.initialToken,
  });

  final String? initialToken;

  @override
  State<ResetPasswordScreen> createState() => _ResetPasswordScreenState();
}

class _ResetPasswordScreenState extends State<ResetPasswordScreen> {
  final _formKey = GlobalKey<FormState>();
  late final TextEditingController _tokenController;
  final _newPasswordController = TextEditingController();
  final _confirmPasswordController = TextEditingController();
  bool _obscureNewPassword = true;
  bool _obscureConfirmPassword = true;

  @override
  void initState() {
    super.initState();
    _tokenController = TextEditingController(
      text: extractResetToken(widget.initialToken) ?? '',
    );
  }

  @override
  void dispose() {
    _tokenController.dispose();
    _newPasswordController.dispose();
    _confirmPasswordController.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final controller = AuthScope.of(context);
    controller.clearMessages();
    if (!(_formKey.currentState?.validate() ?? false)) return;

    final token = extractResetToken(_tokenController.text);
    if (token == null) return;

    final ok = await controller.resetPassword(
      token: token,
      newPassword: _newPasswordController.text,
    );

    if (ok && mounted) {
      controller.setSuccessNotice(
        'Your password has been reset successfully. Sign in with your new password.',
      );
      Navigator.of(context).pushNamedAndRemoveUntil(
        AppRoutes.login,
        (_) => false,
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final controller = AuthScope.of(context);
    final theme = Theme.of(context);

    return AuthShell(
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: ListenableBuilder(
            listenable: controller,
            builder: (context, _) {
              final error = controller.errorMessage;
              final busy = controller.isBusy;

              return Form(
                key: _formKey,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Align(
                      alignment: Alignment.centerLeft,
                      child: Container(
                        width: 42,
                        height: 42,
                        decoration: BoxDecoration(
                          color: AppColors.indigoSoft,
                          borderRadius: BorderRadius.circular(10),
                        ),
                        child: const Icon(
                          Icons.key_rounded,
                          color: AppColors.indigo,
                          size: 22,
                        ),
                      ),
                    ),
                    const SizedBox(height: 16),
                    Text(
                      'Set a new password',
                      style: theme.textTheme.headlineMedium,
                    ),
                    const SizedBox(height: 6),
                    Text(
                      'Paste your reset link or token and choose a strong password.',
                      style: theme.textTheme.bodyMedium,
                    ),
                    const SizedBox(height: 20),
                    if (error != null) ...[
                      AuthBanner(
                        message: error,
                        tone: AuthBannerTone.error,
                        actionLabel: 'Request a new reset link',
                        onAction: () {
                          controller.clearMessages();
                          Navigator.of(context)
                              .pushReplacementNamed(AppRoutes.forgotPassword);
                        },
                      ),
                      const SizedBox(height: 16),
                    ],
                    Text(
                      'Reset token or link',
                      style: theme.textTheme.labelLarge,
                    ),
                    const SizedBox(height: 6),
                    TextFormField(
                      key: const Key('reset_token_field'),
                      controller: _tokenController,
                      enabled: !busy,
                      textInputAction: TextInputAction.next,
                      decoration: const InputDecoration(
                        hintText: 'Paste reset token or email link',
                        prefixIcon: Icon(Icons.link_rounded, size: 19),
                      ),
                      validator: AuthValidators.validateResetToken,
                    ),
                    const SizedBox(height: 14),
                    Text('New password', style: theme.textTheme.labelLarge),
                    const SizedBox(height: 6),
                    TextFormField(
                      key: const Key('reset_new_password_field'),
                      controller: _newPasswordController,
                      enabled: !busy,
                      obscureText: _obscureNewPassword,
                      textInputAction: TextInputAction.next,
                      autofillHints: const [AutofillHints.newPassword],
                      decoration: InputDecoration(
                        hintText: 'Minimum 8 characters',
                        prefixIcon:
                            const Icon(Icons.lock_outline_rounded, size: 19),
                        suffixIcon: IconButton(
                          key: const Key('reset_toggle_new_password'),
                          tooltip: _obscureNewPassword
                              ? 'Show new password'
                              : 'Hide new password',
                          onPressed: () {
                            setState(
                              () => _obscureNewPassword = !_obscureNewPassword,
                            );
                          },
                          icon: Icon(
                            _obscureNewPassword
                                ? Icons.visibility_outlined
                                : Icons.visibility_off_outlined,
                            size: 19,
                          ),
                        ),
                      ),
                      validator: AuthValidators.validateRegisterPassword,
                    ),
                    const SizedBox(height: 14),
                    Text(
                      'Confirm new password',
                      style: theme.textTheme.labelLarge,
                    ),
                    const SizedBox(height: 6),
                    TextFormField(
                      key: const Key('reset_confirm_password_field'),
                      controller: _confirmPasswordController,
                      enabled: !busy,
                      obscureText: _obscureConfirmPassword,
                      textInputAction: TextInputAction.done,
                      autofillHints: const [AutofillHints.newPassword],
                      onFieldSubmitted: (_) => _submit(),
                      decoration: InputDecoration(
                        hintText: 'Re-enter your new password',
                        prefixIcon:
                            const Icon(Icons.lock_outline_rounded, size: 19),
                        suffixIcon: IconButton(
                          key: const Key('reset_toggle_confirm_password'),
                          tooltip: _obscureConfirmPassword
                              ? 'Show confirm password'
                              : 'Hide confirm password',
                          onPressed: () {
                            setState(
                              () => _obscureConfirmPassword =
                                  !_obscureConfirmPassword,
                            );
                          },
                          icon: Icon(
                            _obscureConfirmPassword
                                ? Icons.visibility_outlined
                                : Icons.visibility_off_outlined,
                            size: 19,
                          ),
                        ),
                      ),
                      validator: (value) => AuthValidators.validateConfirmPassword(
                        value,
                        _newPasswordController.text,
                      ),
                    ),
                    const SizedBox(height: 22),
                    SizedBox(
                      height: 46,
                      child: FilledButton(
                        key: const Key('reset_submit_button'),
                        onPressed: busy ? null : _submit,
                        child: busy
                            ? const SizedBox(
                                width: 18,
                                height: 18,
                                child: CircularProgressIndicator(
                                  strokeWidth: 2,
                                  color: Colors.white,
                                ),
                              )
                            : const Text('Reset password'),
                      ),
                    ),
                    const SizedBox(height: AppConstants.spaceMd),
                    Center(
                      child: TextButton.icon(
                        key: const Key('reset_back_to_login_button'),
                        onPressed: busy
                            ? null
                            : () {
                                controller.clearMessages();
                                Navigator.of(context).pushNamedAndRemoveUntil(
                                  AppRoutes.login,
                                  (_) => false,
                                );
                              },
                        icon: const Icon(Icons.arrow_back_rounded, size: 16),
                        label: const Text('Back to sign in'),
                      ),
                    ),
                  ],
                ),
              );
            },
          ),
        ),
      ),
    );
  }
}
