from sage_core.m09_results_metrics.metrics import summarize


def test_rates_leave_out_invalid_executions():
    result = summarize(["PREVENTED", "DETECTED", "LOGGED_ONLY", "NOT_LOGGED", None], [2.0, 4.0])
    assert result["valid"] == 4
    assert result["detection_rate"] == 50.0
    assert result["visibility_rate"] == 75.0
    assert result["counts"]["INVALID"] == 1
    assert (result["mean_detection_s"], result["max_detection_s"]) == (3.0, 4.0)


def test_no_valid_execution_gives_no_rate():
    result = summarize([None], [])
    assert result["detection_rate"] is None and result["mean_detection_s"] is None
