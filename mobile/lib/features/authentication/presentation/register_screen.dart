import 'package:material_ui/material_ui.dart';

import 'package:intellidesk_x/core/constants/app_constants.dart';
import 'package:intellidesk_x/core/theme/app_colors.dart';
import 'package:intellidesk_x/features/authentication/presentation/auth_scope.dart';
import 'package:intellidesk_x/features/authentication/presentation/auth_shell.dart';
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

    final success = await controller.register(
      fullName: _fullNameController.text.trim(),
      email: _emailController.text.trim(),
      password: _passwordController.text,
    );

    if (success && mounted) {
      // Pop back to root so the AuthGate cleanly renders the protected workspace.
      Navigator.of(context).popUntil((route) => route.isFirst);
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
                      _StatusBanner(message: error, isError: true),
                      const SizedBox(height: 16),
                    ] else if (success != null) ...[
                      _StatusBanner(message: success, isError: false),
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
                        prefixIcon: Icon(Icons.person_outline_rounded, size: 19),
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
                        prefixIcon: const Icon(Icons.lock_outline_rounded, size: 19),
                        suffixIcon: IconButton(
                          key: const Key('register_toggle_password'),
                          tooltip: _obscurePassword ? 'Show password' : 'Hide password',
                          onPressed: () {
                            setState(() => _obscurePassword = !_obscurePassword);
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

class _StatusBanner extends StatelessWidget {
  const _StatusBanner({required this.message, required this.isError});

  final String message;
  final bool isError;

  @override
  Widget build(BuildContext context) {
    final bg = isError ? AppColors.dangerSoft : AppColors.successSoft;
    final fg = isError ? AppColors.danger : AppColors.success;
    final border = isError ? const Color(0xFFFECDD3) : const Color(0xFF99F6E4);
    final icon = isError ? Icons.error_outline_rounded : Icons.check_circle_outline_rounded;

    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(AppConstants.radiusSm),
        border: Border.all(color: border),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, color: fg, size: 18),
          const SizedBox(width: 8),
          Expanded(
            child: Text(
              message,
              style: TextStyle(fontSize: 12.5, fontWeight: FontWeight.w500, color: fg),
            ),
          ),
        ],
      ),
    );
  }
}
