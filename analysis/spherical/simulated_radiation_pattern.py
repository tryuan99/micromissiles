"""Simulated realized gain exported from HFSS."""

import numpy as np
import pandas as pd

from utils import constants


class SimulatedRadiationPattern:
    """Simulated total realized gain on constant-phi planes exported from HFSS.

    The CSV file has the columns Freq [GHz], Phi [deg], Theta [deg], and the
    total realized gain in dB, with one row per sample.

    Attributes:
        frequencies: Simulated frequencies in Hz.
        planes: Dictionary mapping the frequency and phi to theta and realized
            gain.
    """

    def __init__(self, path: str) -> None:
        """Loads the simulated realized gain.

        Args:
            path: HFSS CSV file.
        """
        df = pd.read_csv(path)
        frequency_column, phi_column, theta_column, gain_column = df.columns
        df[phi_column] = np.round(np.mod(df[phi_column], 360), 6)
        df = df.drop_duplicates([frequency_column, phi_column, theta_column])
        self.frequencies = np.unique(df[frequency_column]) * 1e9
        self.planes = {}
        for plane, plane_df in df.groupby([frequency_column, phi_column]):
            frequency, phi = plane
            plane_df = plane_df.sort_values(theta_column)
            self.planes[frequency * 1e9, phi] = (
                constants.deg2rad(plane_df[theta_column].to_numpy()),
                plane_df[gain_column].to_numpy(),
            )

    def realized_gain(
        self,
        frequency: float,
        theta: np.ndarray,
        phi: np.ndarray,
    ) -> np.ndarray:
        """Interpolates the realized gain along theta on the simulated planes.

        Args:
            frequency: Frequency in Hz.
            theta: Theta in radians.
            phi: Phi in radians on the simulated planes.

        Returns:
            The realized gain in dBi, which is NaN beyond the simulated thetas.

        Raises:
            ValueError: If the frequency or a phi plane was not simulated.
        """
        matches = self.frequencies[np.isclose(self.frequencies, frequency)]
        if len(matches) == 0:
            raise ValueError(f"{frequency / 1e9:g} GHz was not simulated.")
        phi_degrees = np.round(np.mod(constants.rad2deg(phi), 360), 6)
        gain = np.full(np.shape(theta), np.nan)
        for plane_phi in np.unique(phi_degrees):
            if (matches[0], plane_phi) not in self.planes:
                raise ValueError(f"Phi = {plane_phi:g} deg was not simulated.")
            plane_theta, plane_gain = self.planes[matches[0], plane_phi]
            mask = phi_degrees == plane_phi
            gain[mask] = np.interp(
                theta[mask],
                plane_theta,
                plane_gain,
                left=np.nan,
                right=np.nan,
            )
        return gain
