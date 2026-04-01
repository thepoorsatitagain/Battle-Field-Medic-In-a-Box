# Android-First Mobile Wrapper

This is a thin Capacitor wrapper around the standalone `mobile_client/` battlefield app.

## Purpose

- reuse the existing mobile-first battlefield client
- provide a practical Android install path first
- keep the native shell thin while the product shape is still changing

## Included

- `package.json` with Android-first helper scripts
- `capacitor.config.json` with Capacitor HTTP enabled
- `assets/` source images for icon/splash generation
- `www/` populated from the current `mobile_client/`
- `../scripts/sync_mobile_wrapper.py` to refresh bundled web assets
- `../scripts/prepare_android_wrapper.py` to sync assets and verify the wrapper layout
- `../scripts/android_doctor.py` for local environment checks

## Quick path

From `mobile_wrapper/`:

```bash
npm install
python ../scripts/android_doctor.py
python ../scripts/prepare_android_wrapper.py
npx cap add android
npx cap sync android
npx cap open android
```

Then build or run from Android Studio.

## Notes

- The wrapper is intentionally thin.
- The useful work remains in `mobile_client/`.
- Refresh `www/` any time you change the web client.
- `CapacitorHttp` is enabled so native builds can use native-backed HTTP when the wrapper is running on device.
- For the current prototype, the offline behavior is still the built-in canned demo mode unless you later add a true on-device runtime.
