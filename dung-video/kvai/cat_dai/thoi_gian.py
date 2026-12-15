"""Chuyển đổi thời gian và chỉ số mẫu mà không làm tròn trung gian."""


def seconds_to_sample(seconds: float, sample_rate: int) -> float:
    if sample_rate <= 0:
        raise ValueError("Tần số lấy mẫu phải lớn hơn 0")
    return float(seconds) * sample_rate


def sample_to_seconds(sample: float, sample_rate: int) -> float:
    if sample_rate <= 0:
        raise ValueError("Tần số lấy mẫu phải lớn hơn 0")
    return float(sample) / sample_rate
