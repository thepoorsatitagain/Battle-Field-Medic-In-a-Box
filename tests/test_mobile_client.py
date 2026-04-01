from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_mobile_client_files_exist():
    base = ROOT / 'mobile_client'
    expected = [
        'index.html',
        'styles.css',
        'app.js',
        'offline_demo_data.js',
        'manifest.webmanifest',
        'sw.js',
        'icon.svg',
        'README.md',
    ]
    for name in expected:
        assert (base / name).exists(), name


def test_mobile_client_readme_mentions_battlefield_api_and_offline_demo():
    readme = (ROOT / 'mobile_client' / 'README.md').read_text()
    assert '/api/v1/battlefield/query' in readme
    assert 'offline demo' in readme.lower()
    assert 'fallback' in readme.lower()


def test_mobile_client_index_has_offline_demo_script_and_mode():
    index_html = (ROOT / 'mobile_client' / 'index.html').read_text()
    assert 'offline_demo_data.js' in index_html
    assert 'Remote auto + offline demo' in index_html


def test_mobile_wrapper_files_exist():
    base = ROOT / 'mobile_wrapper'
    expected = [
        'README.md',
        'package.json',
        'capacitor.config.json',
        'www/index.html',
        'www/app.js',
        'www/offline_demo_data.js',
        'assets/icon-only.png',
        'assets/splash.png',
        '.gitignore',
    ]
    for name in expected:
        assert (base / name).exists(), name


def test_mobile_wrapper_readme_mentions_capacitor_and_sync():
    readme = (ROOT / 'mobile_wrapper' / 'README.md').read_text()
    assert 'Capacitor' in readme
    assert 'sync_mobile_wrapper.py' in readme


def test_mobile_wrapper_config_enables_native_http_and_android_docs_exist():
    config = (ROOT / 'mobile_wrapper' / 'capacitor.config.json').read_text()
    assert 'CapacitorHttp' in config
    assert 'enabled' in config
    android_doc = (ROOT / 'docs' / 'MOBILE_ANDROID.md').read_text()
    assert 'npx cap add android' in android_doc
    assert 'android_doctor.py' in android_doc


def test_android_helper_scripts_exist():
    for name in ['android_doctor.py', 'prepare_android_wrapper.py', 'sync_mobile_wrapper.py']:
        assert (ROOT / 'scripts' / name).exists(), name
