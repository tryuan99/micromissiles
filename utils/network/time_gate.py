"""Band-pass time gate applied to a frequency sweep."""

import numpy as np


class TimeGate:
    """Band-pass time gate applied to a frequency sweep.

    The sweep is windowed, transformed into the time domain, gated, and
    transformed back. The window is then divided out, so the gated response is
    accurate away from the band edges.

    Attributes:
        start: Gate start time in seconds.
        stop: Gate stop time in seconds.
    """

    KAISER_BETA = 6

    def __init__(self, start: float, stop: float) -> None:
        """Initializes the time gate.

        Args:
            start: Gate start time in seconds.
            stop: Gate stop time in seconds.

        Raises:
            ValueError: If the gate stop time is not after the start time.
        """
        if stop <= start:
            raise ValueError("The gate stop time must be after the start time.")
        self.start = start
        self.stop = stop

    def apply(self, frequencies: np.ndarray, data: np.ndarray) -> np.ndarray:
        """Gates the frequency response.

        Args:
            frequencies: Equispaced frequencies in Hz.
            data: Frequency response.

        Returns:
            The gated frequency response with the same shape as the data.

        Raises:
            ValueError: If the frequencies are not equispaced or the gate is
                longer than the alias-free time range.
        """
        frequency_step = np.diff(frequencies)
        if len(frequencies) < 2 or not np.allclose(frequency_step,
                                                   frequency_step[0]):
            raise ValueError("The frequencies must be equispaced.")
        alias_free_time = 1 / frequency_step[0]
        if self.stop - self.start >= alias_free_time:
            raise ValueError(f"The gate must be shorter than the alias-free "
                             f"time range of {alias_free_time * 1e9:.1f} ns.")

        shape = (-1,) + (1,) * (data.ndim - 1)
        window = np.kaiser(len(frequencies), self.KAISER_BETA).reshape(shape)
        time = np.fft.fftfreq(len(frequencies), frequency_step[0])
        gate = np.mod(time - self.start,
                      alias_free_time) <= self.stop - self.start
        response = np.fft.ifft(data * window, axis=0)
        return np.fft.fft(response * gate.reshape(shape), axis=0) / window
