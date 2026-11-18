from app import app


def test_default_asgi_entrypoint_serves_fusion_analysis_routes():
    paths = {route.path for route in app.routes}

    assert app.title == "Fusion Analysis API"
    assert "/v1/analyses" in paths
    assert "/detect" not in paths
