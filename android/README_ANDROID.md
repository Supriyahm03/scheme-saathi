# SchemeSaathi Android Build Guide (Capacitor)

## Prerequisites
- Node.js 18+ and npm
- Android Studio (with Android SDK & Platform Tools)
- Java JDK 17+

## Required Android Permissions (`android/app/src/main/AndroidManifest.xml`)
When generating the native Android project, ensure these permissions are declared:
```xml
<uses-permission android:name="android.permission.INTERNET" />
<uses-permission android:name="android.permission.RECORD_AUDIO" />
<uses-permission android:name="android.permission.CAMERA" />
<uses-permission android:name="android.permission.READ_MEDIA_IMAGES" />
<uses-permission android:name="android.permission.READ_EXTERNAL_STORAGE" android:maxSdkVersion="32" />
```

## Build Steps
```bash
cd frontend
npm install
npm run build

# Initialize Capacitor Android platform (first time only):
npx cap add android

# Sync web bundle and Capacitor plugins (Camera, App):
npx cap sync android

# Open in Android Studio to build debug/release APK:
npx cap open android
```

In Android Studio:
1. Wait for Gradle sync to finish.
2. Select **Build -> Build Bundle(s) / APK(s) -> Build APK(s)**.
3. Point `VITE_API_BASE_URL` in `frontend/.env` to your reachable backend HTTPS/LAN URL before running `npm run build`.
4. Test on an Android emulator or physical device, verifying microphone permission prompt, camera capture, and first-question Kannada/English TTS playback.
