from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_chat_script_defines_requested_defaults_and_loop_helpers():
    source = (ROOT / "chat.py").read_text(encoding="utf-8")
    assert 'default="checkpoints/russian_python_10m.pt"' in source
    assert 'default="checkpoints/tokenizer_10m.json"' in source
    assert 'default=80' in source
    assert 'default=0.8' in source
    assert 'default=40' in source
    assert "while True:" in source
    assert "if not prompt:" in source


def test_chat_script_uses_device_detection_and_shared_generation():
    source = (ROOT / "chat.py").read_text(encoding="utf-8")
    assert "torch.cuda.is_available()" in source
    assert "load_model" in source
    assert "generate_text" in source
