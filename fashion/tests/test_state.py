from fashion_agent.state import FaceStyleContext,PersonState,SceneState

def test_person_state():
    p=PersonState(7,(1,2,30,60),.9,10,selected=True,face_context=FaceStyleContext(True))
    assert p.selected and p.face_context.face_detected

def test_official_insight_config_schema():
    from pathlib import Path
    from fashion_agent.config import load_settings
    settings=load_settings(Path('config/app.yaml'))
    assert settings.insight_host == '192.168.1.10'
    assert settings.video_port == 9000

def test_live_source_codec_selection():
    from fashion_agent.camera import neat_source_transport
    assert neat_source_transport('rtsp://host/camera') == ('rtsp','h264')
    assert neat_source_transport('http://host/camera.mjpg') == ('http','mjpeg')
