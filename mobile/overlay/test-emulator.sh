#!/usr/bin/env bash
# Run on a fresh GitHub Actions Linux VM only, never on a connected phone.
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" = true && "${RUNNER_OS:-}" = Linux ]]
export ANDROID_SERIAL=emulator-5554
./gradlew :app:assembleDebugAndroidTest
adb install app/build/outputs/apk/debug/app-debug.apk
adb install app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk
app=com.dreamakerl.littlerubberduck
adb shell appops set "$app" SYSTEM_ALERT_WINDOW allow
adb shell pm grant "$app" android.permission.POST_NOTIFICATIONS
adb shell am instrument -w -e class "$app.OverlayTest" "$app.test/androidx.test.runner.AndroidJUnitRunner" | tee /tmp/duck-result
grep -q 'OK (1 test)' /tmp/duck-result || { adb logcat -d -t 150; exit 1; }
