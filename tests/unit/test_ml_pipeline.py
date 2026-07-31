from src.ml.ml_pipeline import AeroNetML, get_pipeline

_VALID_LABELS = {"Normal", "Battery Anomaly", "Route Anomaly", "Sensor Spike"}


def test_get_pipeline_returns_singleton():
    assert get_pipeline() is get_pipeline()


def test_pipeline_trains_lazily_not_on_construction():
    ml = AeroNetML()
    assert ml._trained is False
    ml.ensure_trained()
    assert ml._trained is True


def test_detect_anomaly_returns_known_label():
    ml = get_pipeline()
    label = ml.detect_anomaly(battery_drop=0.9, speed=0.5, route_deviation=0.2)
    assert label in _VALID_LABELS


def test_detect_anomaly_normal_case():
    ml = get_pipeline()
    label = ml.detect_anomaly(battery_drop=0.1, speed=0.1, route_deviation=0.1)
    assert label == "Normal"


def test_predict_demand_is_non_negative_int():
    ml = get_pipeline()
    demand = ml.predict_demand(hour=12, temp=20.0, humidity=65.0)
    assert isinstance(demand, int)
    assert demand >= 0
