import 'package:material_ui/material_ui.dart';

import 'package:intellidesk_x/app/router.dart';
import 'package:intellidesk_x/core/constants/app_constants.dart';
import 'package:intellidesk_x/core/theme/app_colors.dart';
import 'package:intellidesk_x/features/authentication/presentation/auth_banner.dart';
import 'package:intellidesk_x/features/authentication/presentation/auth_scope.dart';
import 'package:intellidesk_x/features/authentication/presentation/auth_shell.dart';
import 'package:intellidesk_x/features/authentication/utils/auth_validators.dart';

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _formKey = GlobalKey<FormState>();
  final _emailController = TextEditingController();
  final _passwordController = TextEditingController();
  bool _obscurePassword = true;

  @override
  void dispose() {
    _emailController.dispose();
    _passwordController.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final controller = AuthScope.of(context);
    controller.clearMessages();
    if (!(_formKey.currentState?.validate() ?? false)) return;

    await controller.login(
      email: _emailController.text.trim(),
      password: _passwordController.text,
    );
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
              final unverifiedEmail = controller.needsVerificationEmail;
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
                          color: AppColors.indigoSoft,
                          borderRadius: BorderRadius.circular(10),
                        ),
                        child: const Icon(
                          Icons.lock_person_outlined,
                          color: AppColors.indigo,
                          size: 20,
                        ),
                      ),
                    ),
                    const SizedBox(height: 14),
                    Text(
                      'Sign in to IntelliDesk X',
                      style: theme.textTheme.headlineMedium,
                    ),
                    const SizedBox(height: 6),
                    Text(
                      'Enter your account credentials to continue.',
                      style: theme.textTheme.bodyMedium,
                    ),
                    const SizedBox(height: 20),
                    if (error != null) ...[
                      AuthBanner(
                        message: error,
                        tone: unverifiedEmail != null
                            ? AuthBannerTone.warning
                            : AuthBannerTone.error,
                        actionLabel:
                            unverifiedEmail != null ? 'Verify your email' : null,
                        actionKey: const Key('login_verify_email_button'),
                        onAction: unverifiedEmail == null
                            ? null
                            : () {
                                controller.clearMessages();
                                Navigator.of(context).pushNamed(
                                  AppRoutes.verifyEmail,
                                  arguments: VerifyEmailRouteArgs(
                                    email: unverifiedEmail,
                                  ),
                                );
                              },
                      ),
                      const SizedBox(height: 16),
                    ] else if (success != null) ...[
                      AuthBanner(message: success, tone: AuthBannerTone.success),
                      const SizedBox(height: 16),
                    ],
                    Text('Email address', style: theme.textTheme.labelLarge),
                    const SizedBox(height: 6),
                    TextFormField(
                      key: const Key('login_email_field'),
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
                      key: const Key('login_password_field'),
                      controller: _passwordController,
                      enabled: !busy,
                      obscureText: _obscurePassword,
                      textInputAction: TextInputAction.done,
                      autofillHints: const [AutofillHints.password],
                      onFieldSubmitted: (_) => _submit(),
                      decoration: InputDecoration(
                        hintText: 'Enter your password',
                        prefixIcon:
                            const Icon(Icons.lock_outline_rounded, size: 19),
                        suffixIcon: IconButton(
                          key: const Key('login_toggle_password'),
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
                      validator: AuthValidators.validateLoginPassword,
                    ),
                    const SizedBox(height: 4),
                    Align(
                      alignment: Alignment.centerRight,
                      child: TextButton(
                        key: const Key('go_to_forgot_password_button'),
                        onPressed: busy
                            ? null
                            : () {
                                controller.clearMessages();
                                Navigator.of(context)
                                    .pushNamed(AppRoutes.forgotPassword);
                              },
                        child: const Text('Forgot password?'),
                      ),
                    ),
                    const SizedBox(height: 8),
                    SizedBox(
                      height: 46,
                      child: FilledButton(
                        key: const Key('login_submit_button'),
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
                            : const Text('Sign in'),
                      ),
                    ),
                    const SizedBox(height: AppConstants.spaceMd),
                    Wrap(
                      alignment: WrapAlignment.center,
                      crossAxisAlignment: WrapCrossAlignment.center,
                      spacing: 4,
                      children: [
                        Text(
                          'New to IntelliDesk X?',
                          style: theme.textTheme.bodyMedium,
                        ),
                        TextButton(
                          key: const Key('go_to_register_button'),
                          onPressed: busy
                              ? null
                              : () {
                                  controller.clearMessages();
                                  Navigator.of(context)
                                      .pushNamed(AppRoutes.register);
                                },
                          child: const Text('Create account'),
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
