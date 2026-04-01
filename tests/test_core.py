"""
Basic tests for Expert-in-a-Box core components.
"""

import json
from pathlib import Path
from src.core.policy import Policy, Mode, PolicyEvaluation
from src.core.keys import KeyRegistry, KeyValidation
from src.core.audit import AuditLogger, EventType
from src.core.profile import ProfileManager, ProfileEnvelope
from src.core.packs import PackLoader, PackManifest


def test_policy_validation():
    """Test policy loading and validation."""
    policy = Policy()
    
    valid_config = {
        "device_id": "test-001",
        "mode": {
            "current": "education",
            "allowed": ["education", "emergency"]
        },
        "modules": {
            "education": {"enabled": True, "loaded": True}
        },
        "safety": {
            "require_auditor": True,
            "redaction_level": "standard"
        },
        "output": {
            "default_reading_level": "general"
        },
        "audit": {
            "log_queries": True
        }
    }
    
    assert policy.load_dict(valid_config) == True
    assert policy.device_id == "test-001"
    assert policy.current_mode == Mode.EDUCATION
    print("✓ Policy validation passed")


def test_key_hashing():
    """Test key hashing and validation."""
    plaintext = "test-secret-key"
    hash1 = KeyRegistry.hash_key(plaintext)
    hash2 = KeyRegistry.hash_key(plaintext)
    
    assert hash1 == hash2, "Same input should produce same hash"
    assert hash1 != plaintext, "Hash should differ from plaintext"
    print("✓ Key hashing passed")


def test_key_validation():
    """Test key validation with scopes."""
    registry = KeyRegistry()
    
    test_key = "my-secret-key"
    test_hash = KeyRegistry.hash_key(test_key)
    
    registry.load_dict({
        "keys": [
            {
                "id": "test-key",
                "hash": test_hash,
                "scopes": ["mode_control", "safety_override"]
            }
        ]
    })
    
    # Valid key, valid scope
    result = registry.validate(test_key, "mode_control")
    assert result.valid == True
    
    # Valid key, invalid scope
    result = registry.validate(test_key, "admin_override")
    assert result.valid == False
    
    # Invalid key
    result = registry.validate("wrong-key", "mode_control")
    assert result.valid == False
    
    print("✓ Key validation passed")


def test_profile_envelope():
    """Test profile creation and validation."""
    profile = ProfileEnvelope(
        profile_id="user-001",
        reading_level="teen",
        format_preference="conversational",
        language="en"
    )
    
    assert profile.reading_level == "teen"
    
    # Test serialization
    json_str = profile.to_json()
    loaded = ProfileEnvelope.from_json(json_str)
    assert loaded.reading_level == "teen"
    
    print("✓ Profile envelope passed")


def test_profile_manager():
    """Test profile manager."""
    manager = ProfileManager()
    
    result = manager.load({
        "reading_level": "child",
        "format_preference": "step_by_step"
    })
    
    assert result.valid == True
    assert manager.current_profile.reading_level == "child"
    
    print("✓ Profile manager passed")


def test_pack_manifest():
    """Test pack manifest parsing."""
    manifest_data = {
        "id": "test-pack",
        "name": "Test Pack",
        "version": "1.0.0",
        "description": "A test pack",
        "modes": ["education"],
        "safety_profile": "standard"
    }
    
    manifest = PackManifest.from_dict(manifest_data)
    assert manifest.id == "test-pack"
    assert manifest.safety_profile == "standard"
    
    print("✓ Pack manifest passed")


def run_all_tests():
    """Run all tests."""
    print("\n=== Expert-in-a-Box Core Tests ===\n")
    
    test_policy_validation()
    test_key_hashing()
    test_key_validation()
    test_profile_envelope()
    test_profile_manager()
    test_pack_manifest()
    
    print("\n=== All tests passed! ===\n")


if __name__ == "__main__":
    run_all_tests()


def test_battlefield_pack_prompt_rendering():
    """Battlefield pack prompts should render without choking on JSON braces."""
    from src.core.packs import PackLoader

    loader = PackLoader(Path('packs'))
    loader.discover()
    pack = loader.load('battlefield')
    worker = pack.get_worker_system('emergency', 'general')
    auditor = pack.get_auditor_system('emergency', 'general')

    assert 'Battlefield Pack' in worker
    assert 'suggested_revision' in auditor


def test_battlefield_app_smoke(tmp_path):
    """Integrated battlefield app should set up and answer a sensor-driven query."""
    from src.battlefield.app import BattlefieldApp

    app = BattlefieldApp(
        config_dir=Path('config'),
        data_dir=tmp_path / 'data',
        roster_path='config/unit_roster.example.json',
    )

    assert app.setup() is True
    app.identify_helper('soldier_001')
    app.identify_casualty('casualty_001')

    result = app.battlefield_query(
        message='He is bleeding really bad what do I do',
        raw_sensors={
            'casualty_wearable': {'hr': 120, 'spo2': 94, 'sys_bp': 88, 'orientation': 'prone', 'responsiveness': 'semi_conscious'},
            'helper_wearable': {'hr': 145, 'voice_stress': 0.8, 'response_latency_ms': 4500},
            'audio': {'frequencies': [7500, 8200], 'pattern': 'continuous_high', 'amplitude_db': 65},
            'visual': {'wound_visible': True, 'wound_location': 'upper left thigh', 'bleeding_severity': 'severe', 'available_materials': ['clothing', 'belt'], 'helper_hands_occupied': True},
        },
    )

    assert result['action'] in {'send', 'send_with_caveat', 'reject', 'escalate'}
    assert result['output_mode'] == 'silent'
    assert result['drone_active'] is True
    assert result['clam_complexity'] == 'minimal'
    assert isinstance(result['response'], str)
    assert app.get_battlefield_status()['battlefield']['output_mode'] == 'silent'


def test_sensor_fusion_uncertainty_rollup():
    """Sensor fusion should expose missing inputs and explicit confidence."""
    from src.battlefield.sensor_fusion import BattlefieldSensorFusion
    import json

    policy = json.loads(Path('config/policy.json').read_text())
    fusion = BattlefieldSensorFusion(policy)
    fusion.ingest({
        'helper_wearable': {'hr': 110, 'voice_stress': 0.6},
        'audio': {'frequencies': [8200], 'pattern': 'continuous_high', 'amplitude_db': 62},
    })
    ctx = fusion.read()

    assert 'uncertainty' in ctx
    assert 'casualty_wearable' in ctx['uncertainty']['missing_inputs']
    assert 'visual' in ctx['uncertainty']['missing_inputs']
    assert ctx['uncertainty']['overall_confidence'] >= 0
    assert ctx['uncertainty']['is_low_confidence'] is True
    assert ctx['threat']['drone_detected'] is True


def test_battlefield_result_contains_uncertainty_metadata(tmp_path):
    """Battlefield query results should surface uncertainty metadata for downstream callers."""
    from src.battlefield.app import BattlefieldApp

    app = BattlefieldApp(
        config_dir=Path('config'),
        data_dir=tmp_path / 'data',
        roster_path='config/unit_roster.example.json',
    )

    assert app.setup() is True
    result = app.battlefield_query(
        message='Need help now',
        raw_sensors={
            'helper_wearable': {'hr': 120, 'voice_stress': 0.7},
        },
    )

    assert 'sensor_confidence' in result
    assert 'missing_inputs' in result
    assert 'limitations' in result
    assert 'Low-confidence state' in ' '.join(result['limitations'])


def test_status_exposes_fallback_backend(tmp_path):
    """Status should expose when the app is running in deterministic fallback mode."""
    from src.main import ExpertInABox

    app = ExpertInABox(config_dir=Path('config'), data_dir=tmp_path / 'data')
    assert app.setup() is True

    status = app.get_status()
    assert status['llm_backend'] in {'ollama', 'mock'}
    if status['llm_backend'] == 'mock':
        assert status['llm_available'] is False


def test_switch_mode_persists_policy(tmp_path):
    """Mode switches should persist back to policy.json for local prototype use."""
    from src.main import ExpertInABox

    config_dir = tmp_path / 'config'
    data_dir = tmp_path / 'data'
    config_dir.mkdir()

    policy = {
        "device_id": "persist-test",
        "mode": {
            "current": "education",
            "allowed": ["education", "emergency"],
            "switch_requires_key": False,
            "switch_key_scope": "mode_control"
        },
        "modules": {
            "education": {"enabled": True, "loaded": True}
        },
        "safety": {
            "require_auditor": True,
            "redaction_level": "standard"
        },
        "output": {
            "default_reading_level": "general"
        },
        "audit": {
            "log_queries": True
        }
    }

    (config_dir / 'policy.json').write_text(json.dumps(policy))
    (config_dir / 'keys.json').write_text(json.dumps({"keys": []}))

    app = ExpertInABox(config_dir=config_dir, data_dir=data_dir)
    assert app.setup() is True

    result = app.switch_mode('emergency')
    assert result['success'] is True

    persisted = json.loads((config_dir / 'policy.json').read_text())
    assert persisted['mode']['current'] == 'emergency'


def test_verified_reference_library_matches_alias_typo():
    """Reference library should match common typos and aliases like 'narkan' and 'heimlick'."""
    from src.battlefield.verified_reference import BattlefieldVerifiedReferenceLibrary

    library = BattlefieldVerifiedReferenceLibrary(Path('packs/battlefield/verified_reference'))
    cards = library.load()

    assert 'naloxone_nasal_spray' in cards
    assert library.match('Need narkan instructions now').id == 'naloxone_nasal_spray'
    assert library.match('Need heimlick steps').id == 'choking_adult_child'



def test_battlefield_query_returns_verified_reference_card(tmp_path):
    """Battlefield query should return a deterministic verified reference card for matched topics."""
    from src.battlefield.app import BattlefieldApp

    app = BattlefieldApp(
        config_dir=Path('config'),
        data_dir=tmp_path / 'data',
        roster_path='config/unit_roster.example.json',
    )

    assert app.setup() is True
    result = app.battlefield_query(
        message='I found narcan in the bag. Give me the overdose steps.',
        raw_sensors={
            'helper_wearable': {'hr': 132, 'voice_stress': 0.85},
            'audio': {'frequencies': [8200], 'pattern': 'continuous_high', 'amplitude_db': 62},
        },
    )

    assert result['action'] == 'send_with_caveat'
    assert result['uncertainty_state'] in {'inferred', 'low_confidence'}
    assert result['module'] == 'battlefield'
    assert result['reference_card']['id'] == 'naloxone_nasal_spray'
    assert result['citations']
    assert any('single-use' in caveat.lower() for caveat in result['caveats'])
    assert result['output_mode'] == 'silent'



def test_battlefield_status_exposes_verified_reference_topics(tmp_path):
    """Battlefield status should advertise the available deterministic reference topics."""
    from src.battlefield.app import BattlefieldApp

    app = BattlefieldApp(
        config_dir=Path('config'),
        data_dir=tmp_path / 'data',
        roster_path='config/unit_roster.example.json',
    )

    assert app.setup() is True
    status = app.get_battlefield_status()
    topics = status['battlefield']['verified_reference_topics']

    assert len(topics) >= 4
    assert {topic['id'] for topic in topics} >= {
        'cpr_hands_only',
        'aed_basics',
        'naloxone_nasal_spray',
        'choking_adult_child',
    }


def test_remote_api_config_loads_from_file_and_hash(tmp_path):
    """Remote API config should support file loading and hashed token auth."""
    import hashlib
    import json
    from src.api_security import load_remote_api_config

    config_dir = tmp_path / 'config'
    config_dir.mkdir()
    token = 'demo-token'
    api_cfg = {
        'remote_api_enabled': True,
        'api_token_hash': hashlib.sha256(token.encode('utf-8')).hexdigest(),
        'allowed_origins': ['https://phone.example'],
    }
    (config_dir / 'api.json').write_text(json.dumps(api_cfg))

    loaded = load_remote_api_config(config_dir)
    assert loaded.enabled is True
    assert loaded.auth_required is True
    assert loaded.allowed_origins == ['https://phone.example']
    assert loaded.is_authorized(token) is True
    assert loaded.is_authorized('wrong-token') is False


def test_remote_api_token_extraction_supports_bearer_and_header():
    """Remote API token extraction should support Bearer and X-API-Key inputs."""
    from src.api_security import extract_api_token

    assert extract_api_token({'Authorization': 'Bearer abc123'}) == 'abc123'
    assert extract_api_token({'X-API-Key': 'xyz789'}) == 'xyz789'
    assert extract_api_token({}) is None


def test_status_exposes_remote_api_config(tmp_path):
    """App status should tell a client whether remote API mode is enabled."""
    import json
    from src.main import ExpertInABox

    config_dir = tmp_path / 'config'
    data_dir = tmp_path / 'data'
    config_dir.mkdir()

    policy = {
        'device_id': 'status-api-test',
        'mode': {
            'current': 'education',
            'allowed': ['education', 'emergency'],
            'switch_requires_key': False,
            'switch_key_scope': 'mode_control'
        },
        'modules': {
            'education': {'enabled': True, 'loaded': True}
        },
        'safety': {
            'require_auditor': True,
            'redaction_level': 'standard'
        },
        'output': {
            'default_reading_level': 'general'
        },
        'audit': {
            'log_queries': True
        }
    }

    (config_dir / 'policy.json').write_text(json.dumps(policy))
    (config_dir / 'keys.json').write_text(json.dumps({'keys': []}))
    (config_dir / 'api.json').write_text(json.dumps({
        'remote_api_enabled': True,
        'api_token': 'demo-token',
        'allowed_origins': ['*']
    }))

    app = ExpertInABox(config_dir=config_dir, data_dir=data_dir)
    assert app.setup() is True

    status = app.get_status()
    assert status['remote_api']['enabled'] is True
    assert status['remote_api']['auth_required'] is True
    assert status['remote_api']['allowed_origins'] == ['*']


def test_remote_client_config_loading(tmp_path, monkeypatch):
    """Remote client config should load from file and be overridable by env."""
    from src.remote_client import load_remote_client_config

    config_dir = tmp_path / 'config'
    config_dir.mkdir()
    (config_dir / 'api_client.json').write_text(json.dumps({
        'remote_client_enabled': True,
        'base_url': 'https://field-gateway.example',
        'api_token': 'file-token',
        'default_backend': 'remote',
        'timeout_seconds': 5,
        'verify_tls': False,
    }))

    monkeypatch.setenv('EXPERT_REMOTE_CLIENT_DEFAULT_BACKEND', 'auto')
    monkeypatch.setenv('EXPERT_REMOTE_CLIENT_TIMEOUT', '12')

    config = load_remote_client_config(config_dir)
    assert config.enabled is True
    assert config.normalized_base_url == 'https://field-gateway.example'
    assert config.api_token == 'file-token'
    assert config.resolved_default_backend == 'auto'
    assert config.timeout_seconds == 12.0
    assert config.verify_tls is False



def test_choose_backend_prefers_remote_only_when_ready():
    """Auto mode should use remote only when it is configured and healthy."""
    from src.remote_client import RemoteClientConfig, choose_backend

    config = RemoteClientConfig(enabled=True, base_url='https://field-gateway.example', default_backend='auto')

    assert choose_backend('auto', config, remote_ready=True) == 'remote'
    assert choose_backend('auto', config, remote_ready=False) == 'local'
    assert choose_backend('remote', config, remote_ready=False) == 'remote'
    assert choose_backend('local', config, remote_ready=True) == 'local'


class _FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self._payload = payload or {}
        self.ok = 200 <= status_code < 300

    def json(self):
        return self._payload


class _FakeSession:
    def __init__(self, response):
        self.response = response
        self.last_request = None

    def request(self, **kwargs):
        self.last_request = kwargs
        return self.response



def test_remote_api_client_sends_bearer_token_and_unwraps_json():
    """Remote API client should send auth and return parsed JSON."""
    from src.remote_client import RemoteAPIClient, RemoteClientConfig

    session = _FakeSession(_FakeResponse(payload={'ok': True, 'transport': 'remote_http'}))
    client = RemoteAPIClient(
        RemoteClientConfig(
            enabled=True,
            base_url='https://field-gateway.example',
            api_token='demo-token',
            timeout_seconds=3,
            verify_tls=False,
        ),
        session=session,
    )

    result = client.query({'message': 'test'}, battlefield=True)

    assert result.ok is True
    assert result.payload['ok'] is True
    assert session.last_request['url'] == 'https://field-gateway.example/api/v1/battlefield/query'
    assert session.last_request['headers']['Authorization'] == 'Bearer demo-token'
    assert session.last_request['verify'] is False



def test_demo_scenarios_include_degraded_missing_sensor_case():
    """Named demo scenarios should include a degraded case that visibly exercises uncertainty."""
    from src.battlefield.demo_scenarios import list_scenario_summaries

    scenarios = list_scenario_summaries(Path('.'))
    by_id = {scenario['id']: scenario for scenario in scenarios}

    assert 'degraded_missing_sensors' in by_id
    degraded = by_id['degraded_missing_sensors']
    assert 'audio' in degraded['sensor_sources']
    assert 'helper_wearable' in degraded['sensor_sources']
    assert 'casualty_wearable' in degraded['missing_sensor_sources']
    assert 'visual' in degraded['missing_sensor_sources']



def test_verified_reference_payload_contains_steps_and_cautions():
    """Verified reference payloads should expose structured steps for the battlefield UI."""
    from src.battlefield.verified_reference import BattlefieldVerifiedReferenceLibrary

    library = BattlefieldVerifiedReferenceLibrary(Path('packs/battlefield/verified_reference'))
    library.load()
    card = library.match('Need CPR steps now')
    rendered = library.render_card(card, output_mode='verbal', battlefield_context={})

    assert rendered['reference_card']['steps']
    assert rendered['reference_card']['cautions']



def test_degraded_demo_scenario_surfaces_missing_inputs(tmp_path):
    """The degraded named scenario should produce low-confidence output with explicit missing inputs."""
    from src.battlefield.app import BattlefieldApp
    from src.battlefield.demo_scenarios import load_scenario

    app = BattlefieldApp(
        config_dir=Path('config'),
        data_dir=tmp_path / 'data',
        roster_path='config/unit_roster.example.json',
    )
    assert app.setup() is True

    payload = load_scenario(Path('.'), 'degraded_missing_sensors')
    result = app.battlefield_query(
        message=payload['message'],
        raw_sensors=payload['raw_sensors'],
    )

    assert result['sensor_confidence'] >= 0.0
    assert 'casualty_wearable' in result['missing_inputs']
    assert 'visual' in result['missing_inputs']
    assert result['uncertainty_state'] in {'inferred', 'low_confidence'}
    assert any(('Low-confidence state' in item) or ('Partial-input state' in item) for item in result['limitations'])



def test_sensor_fusion_uncertainty_states():
    """Sensor fusion should expose named uncertainty states for downstream control surfaces."""
    from src.battlefield.sensor_fusion import BattlefieldSensorFusion
    import json

    policy = json.loads(Path('config/policy.json').read_text())

    fusion = BattlefieldSensorFusion(policy)
    fusion.ingest({
        'casualty_wearable': {'hr': 118, 'spo2': 95, 'sys_bp': 102, 'resp_rate': 18, 'responsiveness': 'alert'},
        'helper_wearable': {'hr': 98, 'voice_stress': 0.2, 'response_latency_ms': 900, 'skin_conductance': 0.4},
        'audio': {'frequencies': [400], 'pattern': 'none', 'amplitude_db': 20},
        'visual': {'wound_visible': True, 'wound_location': 'forearm', 'bleeding_severity': 'minor', 'available_materials': ['bandage']},
    })
    high = fusion.read()['uncertainty']
    assert high['state'] == 'high_confidence'
    assert high['guidance_posture'] == 'normal_guidance'

    fusion = BattlefieldSensorFusion(policy)
    fusion.ingest({
        'helper_wearable': {'hr': 110, 'voice_stress': 0.6},
        'audio': {'frequencies': [8200], 'pattern': 'continuous_high', 'amplitude_db': 62},
    })
    inferred = fusion.read()['uncertainty']
    assert inferred['state'] == 'inferred'
    assert inferred['guidance_posture'] == 'partial_input_guidance'

    empty = BattlefieldSensorFusion(policy).read()['uncertainty']
    assert empty['state'] == 'insufficient_data'
    assert empty['guidance_posture'] == 'minimal_only'


def test_battlefield_query_applies_uncertainty_controls(tmp_path):
    """Battlefield responses should tighten delivery as uncertainty worsens."""
    from src.battlefield.app import BattlefieldApp

    app = BattlefieldApp(
        config_dir=Path('config'),
        data_dir=tmp_path / 'data',
        roster_path='config/unit_roster.example.json',
    )

    assert app.setup() is True

    insufficient = app.battlefield_query(message='Need help now')
    assert insufficient['uncertainty_state'] == 'insufficient_data'
    assert insufficient['guidance_posture'] == 'minimal_only'
    assert insufficient['action'] == 'send_with_caveat'
    assert 'scene safety' in insufficient['response'].lower()

    inferred = app.battlefield_query(
        message='Need help now',
        raw_sensors={
            'helper_wearable': {'hr': 120, 'voice_stress': 0.7},
        },
    )
    assert inferred['uncertainty_state'] in {'inferred', 'low_confidence'}
    assert inferred['action'] == 'send_with_caveat'
    assert any('confirm' in item.lower() or 'partial-input' in item.lower() for item in inferred['caveats'])
