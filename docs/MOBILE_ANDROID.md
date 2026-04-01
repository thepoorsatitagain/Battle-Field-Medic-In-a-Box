# Android Wrapper Path

This project uses a thin Capacitor wrapper around the standalone `mobile_client/` app so the battlefield client can be installed on Android without rewriting the interface.

## What this adds

- Android-first `mobile_wrapper/` workflow
- Capacitor native HTTP enabled in `capacitor.config.json`
- generated app/splash asset source files under `mobile_wrapper/assets/`
- helper scripts for environment checks and wrapper prep

## Fast path

From `mobile_wrapper/`:

```bash
npm install
python ../scripts/android_doctor.py
python ../scripts/prepare_android_wrapper.py
npx cap add android
npx cap sync android
npx cap open android
```

After that, build and run from Android Studio, or use:

```bash
npm run android:run
```

## Files to care about

- `mobile_wrapper/package.json`
- `mobile_wrapper/capacitor.config.json`
- `mobile_wrapper/assets/`
- `scripts/sync_mobile_wrapper.py`
- `scripts/prepare_android_wrapper.py`
- `scripts/android_doctor.py`

## Notes

- The wrapper stays thin; the real app logic remains in `mobile_client/`.
- The current offline behavior is still demo/offline preset mode, not local on-device inference.
- Remote API use is still the primary connected path.
- Use HTTPS for remote API targets in native builds.
