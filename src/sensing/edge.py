"""Edge feature extraction reusing existing bearing feature code."""
from time import perf_counter
try:
    from common import features as existing_features
except ModuleNotFoundError:
    from ..common import features as existing_features
from .schema import FeatureMessage
try:
    from twin.stream import OUTER_RACE_ORDER
except ModuleNotFoundError:
    from ..twin.stream import OUTER_RACE_ORDER
try:
    from gearbox.features import gear_features
except ModuleNotFoundError:
    from ..gearbox.features import gear_features


def compute_features(message, fs=20000, rpm=2000.0, load=1.0):
    """Compute existing vibration features and return message plus elapsed seconds."""
    start = perf_counter()
    values = existing_features(message.samples, fs, OUTER_RACE_ORDER * rpm / 60.0)
    elapsed = perf_counter() - start
    return FeatureMessage(1, message.sensor_id, message.component_id, message.t_start,
                          ["rms", "peak", "kurtosis", "crest_factor", "skewness", "envelope_energy"],
                          values.tolist(), len(message.samples)/fs,
                          quality_flags=["SIMULATED"], rpm=rpm, load=load), elapsed


def compute_gear_features(message, rpm=2000.0):
    """Emit existing gear indicators as an edge FeatureMessage."""
    start = perf_counter(); details = gear_features(message.samples, rpm)
    names = list(details); values = [float(details[name]) for name in names]
    result = FeatureMessage(1, message.sensor_id, message.component_id, message.t_start,
                            names, values, len(message.samples)/20000,
                            quality_flags=["SIMULATED"], rpm=rpm, load=message.load if hasattr(message,"load") else 1.0)
    return result, perf_counter()-start
