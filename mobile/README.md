# IntelliDesk X — Mobile Application

Flutter mobile client for **IntelliDesk X — Autonomous Customer Support Intelligence & Incident Discovery Platform**.

> **Milestone 1 Status:** Application foundation only. Authentication, live API integration, tickets, incidents, and AI/RAG features will be implemented in subsequent milestones.

## Requirements

- Flutter stable SDK (`>=3.50.x`, Dart `^3.14.4`)
- Android SDK (API 36) + OpenJDK 21 for Android builds
- Xcode 27.x for iOS Simulator builds (CocoaPods is not required until native CocoaPods plugins are added)

If `flutter` is not on your `PATH`, add it in your shell profile (e.g., `/Users/<you>/development/flutter/bin`).

## Architecture

```text
mobile/lib/
├── main.dart                     # Entry point, error handler initialization, config loading
├── app/
│   ├── app.dart                  # Root MaterialApp (Material 3, light/dark themes, routing)
│   └── router.dart               # Named route definitions and fallback error route
├── core/
│   ├── config/app_config.dart    # Compile-time --dart-define environment configuration
│   ├── constants/                # Brand copy, breakpoints, spacing, radii
│   ├── theme/                    # Color tokens, typography scale, Material 3 themes
│   ├── utils/                    # Typed failure classes and global error handler
│   └── widgets/                  # BrandMark, ErrorView, ResponsiveLayout
├── data/
│   ├── models/                   # Future DTOs / domain models
│   ├── repositories/             # Future repositories
│   └── services/                 # Future HTTP / storage services
└── features/
    ├── authentication/           # Milestone 2
    ├── dashboard/presentation/   # Milestone 1 foundation screen
    ├── tickets/                  # Upcoming milestone
    ├── incidents/                # Upcoming milestone
    └── intelligence/             # Upcoming milestone
```

## Environment Configuration

Pass environment settings at run/build time using `--dart-define` (never hardcode secrets or credentials):

| Flag | Default | Description |
| --- | --- | --- |
| `APP_ENV` | `development` | `development`, `staging`, or `production` |
| `API_BASE_URL` | `""` | Backend base URL (unused in Milestone 1; e.g., `http://10.0.2.2:8000` for Android emulator, `http://127.0.0.1:8000` for iOS Simulator) |

## Common Commands

From `mobile/`:

```bash
# Install dependencies
flutter pub get

# Static analysis
flutter analyze

# Widget & unit tests
flutter test

# Run on a connected device or simulator
flutter run \
  --dart-define=APP_ENV=development \
  --dart-define=API_BASE_URL=http://localhost:8000

# Build Android debug APK
flutter build apk --debug

# Build iOS Simulator debug app (macOS with Xcode)
flutter build ios --simulator --debug
```
