# GestureMouse Google Play publishing

## Listing draft

- Developer display name: Digeesh Kumar R.S
- App name: GestureMouse
- Short description: Control your Android pointer with hand gestures and your front camera.
- Category suggestion: Tools
- Privacy policy: https://gesturemouse-mcrm.onrender.com/privacy.html

### Full description

GestureMouse lets you control your Android device with hand movements in front of the camera. Move the on-screen pointer with an open palm, pinch to tap, and use other gestures for long presses, dragging and scrolling.

Enable the GestureMouse Accessibility service in Android Settings and grant camera access when you start tracking. Accessibility is used to perform gestures where you point and display the pointer over other apps. GestureMouse does not retrieve screen content. Camera frames and hand landmarks are processed on your device.

Use the floating Stop button or notification to end tracking. You can disable the Accessibility service at any time in Android Settings.

## Before submitting

1. Create or sign in to your own [Play Console](https://play.google.com/console/). Set the public developer name in the account profile. Google may require your legal name and identity documents, a registration fee, and device verification.
2. Create the app in Play Console with the package name `com.gesturemouse.mobile`. Package names must be unique. If unavailable, change the application ID before the first upload.
3. Build the unsigned release bundle using the Android native release GitHub Actions run. Download the `GestureMouse-Play-unsigned` artifact. Sign the bundle with your own upload key using Android Studio's Generate Signed Bundle / APK wizard, or build a signed bundle directly from the Android project. Keep the key and passwords private and backed up. Enroll in Play App Signing as prompted.
4. Provide the store icon, feature graphic and real device screenshots. Complete the app access, ads, content rating, target audience, data safety, and accessibility API declarations based on the actual app. Review the privacy policy and provide a working support email in Play Console.
5. Test on physical Android devices, including camera permission, service consent, stop controls, rotation and gesture behavior. If your personal account is subject to the production access testing requirement, complete the required closed test and apply for production access.
6. Submit the signed AAB and listing for Google review. Approval is determined by Google.

The app uses AccessibilityService for user-directed gestures. It does not declare itself an accessibility tool. Explain the use in the Play declaration and listing, and provide the demonstration video or other evidence requested by Play Console. Review the current policy before submitting.

Official guidance

- https://support.google.com/googleplay/android-developer/answer/6112435
- https://support.google.com/googleplay/android-developer/answer/14151465
- https://support.google.com/googleplay/android-developer/answer/16558241
- https://support.google.com/googleplay/android-developer/answer/11926878
