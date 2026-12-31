#!/usr/bin/env bash
# Run on a fresh GitHub Actions Linux VM only, never on a connected phone.
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" = true && "${RUNNER_OS:-}" = Linux ]]
export PATH="$ANDROID_HOME/emulator:$ANDROID_HOME/platform-tools:$ANDROID_HOME/cmdline-tools/latest/bin:$PATH"
export ANDROID_SERIAL=emulator-5554
image="system-images;android-34;default;x86_64"
sdkmanager --install "emulator" "$image" > /dev/null
echo no | avdmanager create avd -n ducktest -k "$image"
sudo chown "$(id -u)" /dev/kvm
emulator -avd ducktest -port 5554 -no-window -no-audio -no-boot-anim -no-snapshot -gpu swiftshader_indirect > /tmp/duck-emulator.log 2>&1 &
trap 'adb emu kill || true' EXIT
./gradlew :app:assembleDebugAndroidTest
timeout 240 adb wait-for-device
for i in {1..90}; do
  if adb shell getprop sys.boot_completed | grep -q 1; then break; fi
  sleep 2
done
adb shell input keyevent 82
adb install app/build/outputs/apk/debug/app-debug.apk
adb install app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk
app=com.dreamakerl.littlerubberduck
adb shell appops set "$app" SYSTEM_ALERT_WINDOW allow
adb shell pm grant "$app" android.permission.POST_NOTIFICATIONS
adb shell am instrument -w -e class "$app.OverlayTest" "$app.test/androidx.test.runner.AndroidJUnitRunner" | tee /tmp/duck-result
grep -q 'OK (1 test)' /tmp/duck-result || { adb logcat -d -t 150; exit 1; }
