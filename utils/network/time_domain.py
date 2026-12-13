"""Band-pass time-domain response and time gate of a frequency sweep."""

import numpy as np


class TimeDomain:
    """Band-pass time-domain response and time gate of a frequency sweep.

    To gate, the sweep is windowed, transformed into the time domain, gated, and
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

    def gate(self, frequencies: np.ndarray, data: np.ndarray) -> np.ndarray:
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
        times, response = self.response(frequencies, data)
        alias_free_time = 1 / (frequencies[1] - frequencies[0])
        if self.stop - self.start >= alias_free_time:
            raise ValueError(f"The gate must be shorter than the alias-free "
                             f"time range of {alias_free_time * 1e9:.1f} ns.")
        gate = np.mod(times - self.start,
                      alias_free_time) <= self.stop - self.start
        gate = gate.reshape((-1,) + (1,) * (data.ndim - 1))
        return (np.fft.fft(response * gate, axis=0) /
                self._window(len(frequencies), data.ndim))

    @staticmethod
    def response(
        frequencies: np.ndarray,
        data: np.ndarray,
        zero_padding: int = 1,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Transforms the windowed frequency response into the time domain.

        Args:
            frequencies: Equispaced frequencies in Hz.
            data: Frequency response.
            zero_padding: Zero-padding factor to interpolate the response.

        Returns:
            A 2-tuple consisting of the times in seconds in FFT order and the
            time-domain response along the first axis.

        Raises:
            ValueError: If the frequencies are not equispaced.
        """
        frequency_step = np.diff(frequencies)
        if len(frequencies) < 2 or not np.allclose(frequency_step,
                                                   frequency_step[0]):
            raise ValueError("The frequencies must be equispaced.")
        window = TimeDomain._window(len(frequencies), data.ndim)
        num_times = len(frequencies) * zero_padding
        times = np.fft.fftfreq(num_times, frequency_step[0])
        response = np.fft.ifft(data * window, num_times, axis=0) * zero_padding
        return times, response

    @staticmethod
    def _window(num_frequencies: int, ndim: int) -> np.ndarray:
        """Computes the Kaiser window normalized to a mean of one.

        Args:
            num_frequencies: Number of frequencies.
            ndim: Number of dimensions of the frequency response.

        Returns:
            The window along the first axis.
        """
        window = np.kaiser(num_frequencies, TimeDomain.KAISER_BETA)
        return (window / np.mean(window)).reshape((-1,) + (1,) * (ndim - 1))
