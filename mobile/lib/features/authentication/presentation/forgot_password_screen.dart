import 'package:material_ui/material_ui.dart';

import 'package:intellidesk_x/app/router.dart';
import 'package:intellidesk_x/core/constants/app_constants.dart';
import 'package:intellidesk_x/core/theme/app_colors.dart';
import 'package:intellidesk_x/features/authentication/presentation/auth_banner.dart';
import 'package:intellidesk_x/features/authentication/presentation/auth_scope.dart';
import 'package:intellidesk_x/features/authentication/presentation/auth_shell.dart';
import 'package:intellidesk_x/features/authentication/utils/auth_validators.dart';

class ForgotPasswordScreen extends StatefulWidget {
  const ForgotPasswordScreen({super.key});

  @override
  State<ForgotPasswordScreen> createState() => _ForgotPasswordScreenState();
}

class _ForgotPasswordScreenState extends State<ForgotPasswordScreen> {
  final _formKey = GlobalKey<FormState>();
  final _emailController = TextEditingController();
  String? _submittedMessage;

  @override
  void dispose() {
    _emailController.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final controller = AuthScope.of(context);
    controller.clearMessages();
    if (!(_formKey.currentState?.validate() ?? false)) return;

    final message = await controller.forgotPassword(
      email: _emailController.text.trim(),
    );
    if (message != null && mounted) {
      setState(() => _submittedMessage = message);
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

              return Column(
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
                        Icons.mail_lock_outlined,
                        color: AppColors.indigo,
                        size: 22,
                      ),
                    ),
                  ),
                  const SizedBox(height: 16),
                  Text(
                    'Forgot your password?',
                    style: theme.textTheme.headlineMedium,
                  ),
                  const SizedBox(height: 6),
                  Text(
                    'Enter your email address and we will send you a single-use password reset link.',
                    style: theme.textTheme.bodyMedium,
                  ),
                  const SizedBox(height: 20),
                  if (_submittedMessage != null) ...[
                    AuthBanner(
                      message: _submittedMessage!,
                      tone: AuthBannerTone.success,
                    ),
                    const SizedBox(height: 12),
                    Text(
                      'Check your spam folder if you do not see the email soon. Open the link or paste it into the reset password screen.',
                      style: theme.textTheme.bodyMedium?.copyWith(fontSize: 12),
                    ),
                    const SizedBox(height: 18),
                    SizedBox(
                      height: 44,
                      child: OutlinedButton(
                        key: const Key('open_reset_password_button'),
                        onPressed: () {
                          controller.clearMessages();
                          Navigator.of(context).pushNamed(AppRoutes.resetPassword);
                        },
                        child: const Text('I have a reset token or link'),
                      ),
                    ),
                    const SizedBox(height: 10),
                    TextButton(
                      onPressed: () {
                        controller.clearMessages();
                        setState(() => _submittedMessage = null);
                      },
                      child: const Text('Send another link'),
                    ),
                  ] else ...[
                    if (error != null) ...[
                      AuthBanner(message: error, tone: AuthBannerTone.error),
                      const SizedBox(height: 16),
                    ],
                    Form(
                      key: _formKey,
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          Text('Email address', style: theme.textTheme.labelLarge),
                          const SizedBox(height: 6),
                          TextFormField(
                            key: const Key('forgot_email_field'),
                            controller: _emailController,
                            enabled: !busy,
                            keyboardType: TextInputType.emailAddress,
                            textInputAction: TextInputAction.done,
                            autofillHints: const [AutofillHints.email],
                            onFieldSubmitted: (_) => _submit(),
                            decoration: const InputDecoration(
                              hintText: 'you@company.com',
                              prefixIcon:
                                  Icon(Icons.mail_outline_rounded, size: 19),
                            ),
                            validator: AuthValidators.validateEmail,
                          ),
                          const SizedBox(height: 20),
                          SizedBox(
                            height: 46,
                            child: FilledButton(
                              key: const Key('forgot_submit_button'),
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
                                  : const Text('Send reset link'),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                  const SizedBox(height: AppConstants.spaceMd),
                  Center(
                    child: TextButton.icon(
                      key: const Key('forgot_back_to_login_button'),
                      onPressed: busy
                          ? null
                          : () {
                              controller.clearMessages();
                              Navigator.of(context).pop();
                            },
                      icon: const Icon(Icons.arrow_back_rounded, size: 16),
                      label: const Text('Back to sign in'),
                    ),
                  ),
                ],
              );
            },
          ),
        ),
      ),
    );
  }
}
