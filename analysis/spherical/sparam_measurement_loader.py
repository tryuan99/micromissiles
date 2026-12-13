"""Loads the S2P files of a spherical near-field measurement."""

import re
from pathlib import Path

import numpy as np

from analysis.spherical.measurement_loader import MeasurementLoader
from analysis.spherical.positioner_geometry import PositionerGeometry
from utils.devices.vna_calibration import VnaCalibration
from utils.network.sparam_viewer import SParamViewer
from utils.network.time_domain import TimeDomain


class SParamMeasurementLoader(MeasurementLoader):
    """Loads the S2P files of a spherical near-field measurement.

    Each probe polarization is stored in its own directory, and the S2P files
    are named {data_prefix}_azimuth_{azimuth}deg_roll_{roll}deg.s2p. Samples
    beyond the measured yaws, e.g., behind the test antenna if the yaw is only
    swept over +-90 degrees, are set to zero.

    Attributes:
        data_prefix: Data file prefix.
        time_gate: Optional time gate applied to the transmission coefficient.
    """

    NUM_PORTS = 2

    def __init__(
        self,
        data_dirs: list[str],
        data_prefix: str,
        geometry: PositionerGeometry,
        distance: float,
        probe_angles: list[float],
        sparam: tuple[int, int] = (2, 1),
        calibration: VnaCalibration | None = None,
        time_gate: TimeDomain | None = None,
    ) -> None:
        """Initializes the loader.

        Args:
            data_dirs: Data directories, one for each probe polarization.
            data_prefix: Data file prefix.
            geometry: Positioner geometry.
            distance: Measurement distance in meters.
            probe_angles: Probe polarization angles from vertical in degrees,
                one for each data directory.
            sparam: S-parameter indices (i, j) of the transmission coefficient.
            calibration: Optional VNA calibration applied to the S-parameters.
            time_gate: Optional time gate applied to the transmission
                coefficient.

        Raises:
            ValueError: If the inputs do not describe a valid measurement.
        """
        super().__init__(
            data_dirs,
            geometry,
            distance,
            probe_angles,
            sparam,
            calibration,
        )
        self.data_prefix = data_prefix
        self.time_gate = time_gate

    def _load_polarization(
        self,
        data_source: str,
        frequencies: np.ndarray,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Loads the calibrated transmission coefficient from one data directory.

        With a calibration, all four S-parameters are corrected with the 12-term
        error model before the transmission coefficient is selected. With a time
        gate, the whole sweep is gated before the frequencies are selected.

        Args:
            data_source: Data directory.
            frequencies: Frequencies in Hz.

        Returns:
            A 3-tuple consisting of the transmission coefficient with shape
            (num_frequencies, num_yaws, num_rolls), the yaws in degrees in
            ascending order, and the rolls in degrees in ascending order.

        Raises:
            ValueError: If the S2P files are missing, do not form a grid, or
                have different frequencies.
        """
        pattern = re.compile(rf"{re.escape(self.data_prefix)}"
                             r"_azimuth_(-?\d+(?:\.\d+)?)deg"
                             r"_roll_(-?\d+(?:\.\d+)?)deg\.s2p")
        data_paths: dict[tuple[float, float], Path] = {}
        for data_path in Path(data_source).iterdir():
            match = pattern.fullmatch(data_path.name)
            if match is not None:
                data_paths[float(match[1]), float(match[2])] = data_path
        if not data_paths:
            raise ValueError(f"No S2P files were found in {data_source}.")
        yaws = np.unique([yaw for yaw, _ in data_paths])
        rolls = np.unique([roll for _, roll in data_paths])
        if len(data_paths) != len(yaws) * len(rolls):
            raise ValueError("The yaw and the roll must form a grid.")

        first_data_path = data_paths[yaws[0], rolls[0]]
        sweep_frequencies = SParamViewer(str(first_data_path)).frequency()
        indices = np.abs(sweep_frequencies[:, np.newaxis] -
                         frequencies).argmin(axis=0)
        loaded_indices = (np.arange(len(sweep_frequencies))
                          if self.time_gate is not None else indices)
        sparams = np.zeros(
            (len(loaded_indices), len(yaws), len(rolls), self.NUM_PORTS,
             self.NUM_PORTS),
            dtype=np.complex128,
        )
        for (yaw, roll), data_path in data_paths.items():
            sparam_data = SParamViewer(str(data_path))
            if not np.array_equal(sparam_data.frequency(), sweep_frequencies):
                raise ValueError("The S2P files must have the same "
                                 "frequencies.")
            sparams[
                :,
                np.searchsorted(yaws, yaw),
                np.searchsorted(rolls, roll),
            ] = sparam_data.s_matrix()[loaded_indices]
        if self.calibration is not None:
            sparams = self.calibration.correct_two_port(
                sweep_frequencies[loaded_indices, np.newaxis, np.newaxis],
                sparams,
            )
        receiver_port, source_port = self.sparam
        transmission = sparams[..., receiver_port - 1, source_port - 1]
        if self.time_gate is not None:
            transmission = self.time_gate.gate(sweep_frequencies,
                                               transmission)[indices]
        return transmission, yaws, rolls
