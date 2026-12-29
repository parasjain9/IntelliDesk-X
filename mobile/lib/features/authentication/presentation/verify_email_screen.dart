import 'dart:async';

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import 'package:intellidesk_x/app/router.dart';
import 'package:intellidesk_x/core/constants/app_constants.dart';
import 'package:intellidesk_x/core/theme/app_colors.dart';
import 'package:intellidesk_x/features/authentication/presentation/auth_banner.dart';
import 'package:intellidesk_x/features/authentication/presentation/auth_scope.dart';
import 'package:intellidesk_x/features/authentication/presentation/auth_shell.dart';
import 'package:intellidesk_x/features/authentication/utils/auth_validators.dart';

class VerifyEmailScreen extends StatefulWidget {
  const VerifyEmailScreen({
    super.key,
    this.initialEmail,
    this.initialCooldownSeconds = 0,
  });

  final String? initialEmail;
  final int initialCooldownSeconds;

  @override
  State<VerifyEmailScreen> createState() => _VerifyEmailScreenState();
}

class _VerifyEmailScreenState extends State<VerifyEmailScreen> {
  final _formKey = GlobalKey<FormState>();
  late final TextEditingController _emailController;
  final _otpController = TextEditingController();
  Timer? _cooldownTimer;
  int _cooldownSeconds = 0;

  @override
  void initState() {
    super.initState();
    _emailController = TextEditingController(text: widget.initialEmail ?? '');
    if (widget.initialCooldownSeconds > 0) {
      _startCooldown(widget.initialCooldownSeconds);
    }
  }

  @override
  void dispose() {
    _cooldownTimer?.cancel();
    _emailController.dispose();
    _otpController.dispose();
    super.dispose();
  }

  void _startCooldown(int seconds) {
    _cooldownTimer?.cancel();
    final safeSeconds = seconds > 0 ? seconds : 30;
    setState(() => _cooldownSeconds = safeSeconds);
    _cooldownTimer = Timer.periodic(const Duration(seconds: 1), (timer) {
      if (!mounted) {
        timer.cancel();
        return;
      }
      if (_cooldownSeconds <= 1) {
        timer.cancel();
        setState(() => _cooldownSeconds = 0);
      } else {
        setState(() => _cooldownSeconds -= 1);
      }
    });
  }

  Future<void> _submit() async {
    final controller = AuthScope.of(context);
    controller.clearMessages();
    if (!(_formKey.currentState?.validate() ?? false)) return;

    final verified = await controller.verifyEmail(
      email: _emailController.text.trim(),
      otpCode: _otpController.text.trim(),
    );

    if (verified && mounted) {
      controller.setSuccessNotice(
        'Your email address has been verified. You can now sign in.',
      );
      Navigator.of(context).pushNamedAndRemoveUntil(
        AppRoutes.login,
        (_) => false,
      );
    }
  }

  Future<void> _resend() async {
    if (_cooldownSeconds > 0) return;
    final controller = AuthScope.of(context);
    controller.clearMessages();

    final emailError = AuthValidators.validateEmail(_emailController.text);
    if (emailError != null) {
      _formKey.currentState?.validate();
      return;
    }

    final result = await controller.resendVerificationOtp(
      email: _emailController.text.trim(),
    );
    if (!mounted) return;

    if (result.success) {
      _otpController.clear();
      _startCooldown(result.cooldownSeconds ?? 30);
    } else if (result.cooldownSeconds != null && result.cooldownSeconds! > 0) {
      _startCooldown(result.cooldownSeconds!);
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
                        width: 42,
                        height: 42,
                        decoration: BoxDecoration(
                          color: AppColors.indigoSoft,
                          borderRadius: BorderRadius.circular(10),
                        ),
                        child: const Icon(
                          Icons.verified_user_outlined,
                          color: AppColors.indigo,
                          size: 22,
                        ),
                      ),
                    ),
                    const SizedBox(height: 16),
                    Text(
                      'Verify your email',
                      style: theme.textTheme.headlineMedium,
                    ),
                    const SizedBox(height: 6),
                    Text(
                      'Enter the 6-digit verification code sent to your inbox.',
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
                    Text('Email address', style: theme.textTheme.labelLarge),
                    const SizedBox(height: 6),
                    TextFormField(
                      key: const Key('verify_email_field'),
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
                    Text(
                      '6-digit verification code',
                      style: theme.textTheme.labelLarge,
                    ),
                    const SizedBox(height: 6),
                    TextFormField(
                      key: const Key('verify_otp_field'),
                      controller: _otpController,
                      enabled: !busy,
                      keyboardType: TextInputType.number,
                      textInputAction: TextInputAction.done,
                      autofillHints: const [AutofillHints.oneTimeCode],
                      textAlign: TextAlign.center,
                      style: const TextStyle(
                        fontSize: 20,
                        fontWeight: FontWeight.w600,
                        letterSpacing: 8,
                        fontFamily: 'monospace',
                      ),
                      inputFormatters: [
                        FilteringTextInputFormatter.digitsOnly,
                        LengthLimitingTextInputFormatter(6),
                      ],
                      onFieldSubmitted: (_) => _submit(),
                      decoration: const InputDecoration(
                        hintText: '000000',
                        hintStyle: TextStyle(
                          letterSpacing: 8,
                          color: AppColors.inkSubtle,
                        ),
                      ),
                      validator: AuthValidators.validateOtpCode,
                    ),
                    const SizedBox(height: 20),
                    SizedBox(
                      height: 46,
                      child: FilledButton(
                        key: const Key('verify_submit_button'),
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
                            : const Text('Verify email'),
                      ),
                    ),
                    const SizedBox(height: 12),
                    SizedBox(
                      height: 42,
                      child: OutlinedButton.icon(
                        key: const Key('resend_otp_button'),
                        onPressed: busy || _cooldownSeconds > 0 ? null : _resend,
                        icon: const Icon(Icons.refresh_rounded, size: 17),
                        label: Text(
                          _cooldownSeconds > 0
                              ? 'Resend code in ${_cooldownSeconds}s'
                              : 'Resend verification code',
                        ),
                      ),
                    ),
                    const SizedBox(height: AppConstants.spaceMd),
                    Center(
                      child: TextButton.icon(
                        key: const Key('verify_back_to_login_button'),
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
