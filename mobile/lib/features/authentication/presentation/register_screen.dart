import 'package:material_ui/material_ui.dart';

import 'package:intellidesk_x/app/router.dart';
import 'package:intellidesk_x/core/constants/app_constants.dart';
import 'package:intellidesk_x/core/theme/app_colors.dart';
import 'package:intellidesk_x/features/authentication/presentation/auth_banner.dart';
import 'package:intellidesk_x/features/authentication/presentation/auth_scope.dart';
import 'package:intellidesk_x/features/authentication/presentation/auth_shell.dart';
import 'package:intellidesk_x/features/authentication/state/auth_controller.dart';
import 'package:intellidesk_x/features/authentication/utils/auth_validators.dart';

class RegisterScreen extends StatefulWidget {
  const RegisterScreen({super.key});

  @override
  State<RegisterScreen> createState() => _RegisterScreenState();
}

class _RegisterScreenState extends State<RegisterScreen> {
  final _formKey = GlobalKey<FormState>();
  final _fullNameController = TextEditingController();
  final _emailController = TextEditingController();
  final _passwordController = TextEditingController();
  bool _obscurePassword = true;

  @override
  void dispose() {
    _fullNameController.dispose();
    _emailController.dispose();
    _passwordController.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final controller = AuthScope.of(context);
    controller.clearMessages();
    if (!(_formKey.currentState?.validate() ?? false)) return;

    final outcome = await controller.register(
      fullName: _fullNameController.text.trim(),
      email: _emailController.text.trim(),
      password: _passwordController.text,
    );

    if (!mounted) return;
    switch (outcome) {
      case RegisterOutcome.verificationRequired:
        Navigator.of(context).pushReplacementNamed(
          AppRoutes.verifyEmail,
          arguments: VerifyEmailRouteArgs(
            email: controller.pendingVerificationEmail ??
                _emailController.text.trim().toLowerCase(),
            cooldownSeconds: controller.pendingResendCooldownSeconds,
          ),
        );
      case RegisterOutcome.authenticated:
        // Pop back to root so the AuthGate cleanly renders the protected workspace.
        Navigator.of(context).popUntil((route) => route.isFirst);
      case RegisterOutcome.failed:
        break;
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
              final success = controller.successMessage;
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
                        width: 40,
                        height: 40,
                        decoration: BoxDecoration(
                          color: AppColors.cyanSoft,
                          borderRadius: BorderRadius.circular(10),
                        ),
                        child: const Icon(
                          Icons.person_add_alt_1_outlined,
                          color: AppColors.cyan,
                          size: 20,
                        ),
                      ),
                    ),
                    const SizedBox(height: 14),
                    Text(
                      'Create your account',
                      style: theme.textTheme.headlineMedium,
                    ),
                    const SizedBox(height: 6),
                    Text(
                      'Public registration creates a standard customer account.',
                      style: theme.textTheme.bodyMedium,
                    ),
                    const SizedBox(height: 20),
                    if (error != null) ...[
                      AuthBanner(message: error, tone: AuthBannerTone.error),
                      const SizedBox(height: 16),
                    ] else if (success != null) ...[
                      AuthBanner(message: success, tone: AuthBannerTone.success),
                      const SizedBox(height: 16),
                    ],
                    Text('Full name', style: theme.textTheme.labelLarge),
                    const SizedBox(height: 6),
                    TextFormField(
                      key: const Key('register_name_field'),
                      controller: _fullNameController,
                      enabled: !busy,
                      textInputAction: TextInputAction.next,
                      autofillHints: const [AutofillHints.name],
                      decoration: const InputDecoration(
                        hintText: 'Jordan Taylor',
                        prefixIcon:
                            Icon(Icons.person_outline_rounded, size: 19),
                      ),
                      validator: AuthValidators.validateFullName,
                    ),
                    const SizedBox(height: 14),
                    Text('Email address', style: theme.textTheme.labelLarge),
                    const SizedBox(height: 6),
                    TextFormField(
                      key: const Key('register_email_field'),
                      controller: _emailController,
                      enabled: !busy,
                      keyboardType: TextInputType.emailAddress,
                      textInputAction: TextInputAction.next,
                      autofillHints: const [AutofillHints.email],
                      decoration: const InputDecoration(
                        hintText: 'you@company.com',
                        prefixIcon: Icon(Icons.mail_outline_rounded, size: 19),
                      ),
                      validator: AuthValidators.validateEmail,
                    ),
                    const SizedBox(height: 14),
                    Text('Password', style: theme.textTheme.labelLarge),
                    const SizedBox(height: 6),
                    TextFormField(
                      key: const Key('register_password_field'),
                      controller: _passwordController,
                      enabled: !busy,
                      obscureText: _obscurePassword,
                      textInputAction: TextInputAction.done,
                      autofillHints: const [AutofillHints.newPassword],
                      onFieldSubmitted: (_) => _submit(),
                      decoration: InputDecoration(
                        hintText: 'Minimum 8 characters',
                        prefixIcon:
                            const Icon(Icons.lock_outline_rounded, size: 19),
                        suffixIcon: IconButton(
                          key: const Key('register_toggle_password'),
                          tooltip: _obscurePassword
                              ? 'Show password'
                              : 'Hide password',
                          onPressed: () {
                            setState(
                              () => _obscurePassword = !_obscurePassword,
                            );
                          },
                          icon: Icon(
                            _obscurePassword
                                ? Icons.visibility_outlined
                                : Icons.visibility_off_outlined,
                            size: 19,
                          ),
                        ),
                      ),
                      validator: AuthValidators.validateRegisterPassword,
                    ),
                    const SizedBox(height: 6),
                    Text(
                      'Passwords are hashed securely with Argon2 on the backend.',
                      style: theme.textTheme.bodyMedium?.copyWith(fontSize: 11.5),
                    ),
                    const SizedBox(height: 20),
                    SizedBox(
                      height: 46,
                      child: FilledButton(
                        key: const Key('register_submit_button'),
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
                            : const Text('Create account'),
                      ),
                    ),
                    const SizedBox(height: AppConstants.spaceMd),
                    Wrap(
                      alignment: WrapAlignment.center,
                      crossAxisAlignment: WrapCrossAlignment.center,
                      spacing: 4,
                      children: [
                        Text(
                          'Already have an account?',
                          style: theme.textTheme.bodyMedium,
                        ),
                        TextButton(
                          key: const Key('go_to_login_button'),
                          onPressed: busy
                              ? null
                              : () {
                                  controller.clearMessages();
                                  Navigator.of(context).pop();
                                },
                          child: const Text('Sign in'),
                        ),
                      ],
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
