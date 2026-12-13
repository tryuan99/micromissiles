"""Plots the far-field radiation pattern from spherical wave coefficients."""

from enum import StrEnum

import matplotlib.pyplot as plt
import numpy as np
from matplotlib import colors

from analysis.spherical.simulated_radiation_pattern import \
    SimulatedRadiationPattern
from analysis.spherical.spherical_wave_coefficients import \
    SphericalWaveCoefficients
from utils import constants
from utils.visualization.color_maps import COLOR_MAPS


class Polarization(StrEnum):
    """Polarization enumeration."""
    VERTICAL = "vertical"
    HORIZONTAL = "horizontal"


class RadiationPatternSlice(StrEnum):
    """Radiation pattern slice enumeration."""
    AZIMUTH = "azimuth"
    ELEVATION = "elevation"


class RadiationPatternPlotter:
    """Plots the copolarized and cross-polarized realized gain of both slices
    and the 3D realized gain.

    The azimuth slice lies in the horizontal xz-plane with positive azimuth
    toward the -x-axis, i.e., to the right when looking from behind the antenna
    along its boresight. The elevation slice lies in the vertical yz-plane with
    positive elevation toward the +y-axis (up). The copolarization and the
    cross-polarization follow Ludwig's third definition.

    Attributes:
        polarization: Polarization of the test antenna, i.e., the
            copolarization along the +y-axis if vertical and along the +x-axis
            if horizontal.
        simulation: Optional simulated realized gain to plot with the total
            realized gain.
    """

    # Number of plotted angles from -180 to 180 degrees.
    NUM_ANGLES = 721

    # Plotted dynamic range in dB.
    DYNAMIC_RANGE = 50

    # Number of angles to plot in the 3D radiation pattern.
    NUM_3D_THETAS = 91
    NUM_3D_PHIS = 181

    def __init__(
        self,
        polarization: Polarization,
        simulation: SimulatedRadiationPattern | None = None,
    ) -> None:
        """Initializes the plotter.

        Args:
            polarization: Polarization of the test antenna.
            simulation: Optional simulated realized gain to plot with the total
                realized gain.
        """
        self.polarization = polarization
        self.simulation = simulation

    def plot(
        self,
        coefficients: list[SphericalWaveCoefficients],
        frequencies: np.ndarray,
        labels: list[str] | None,
        title: str,
    ) -> None:
        """Plots the realized gain of each slice in Cartesian and polar axes,
        followed by the 3D realized gain at each frequency.

        Args:
            coefficients: Transmitting coefficients for each frequency.
            frequencies: Frequencies in Hz.
            labels: Labels for each frequency, or None to label each frequency
                in GHz.
            title: Plot title.

        Raises:
            ValueError: If there is not one label for each frequency.
        """
        if labels is None:
            labels = [f"{frequency / 1e9:g} GHz" for frequency in frequencies]
        if len(labels) != len(coefficients):
            raise ValueError("One label is required for each frequency.")
        positions = np.linspace(-180, 180, self.NUM_ANGLES)
        gains = {
            pattern_slice:
                self._gains(
                    coefficients,
                    constants.deg2rad(positions),
                    pattern_slice,
                ) for pattern_slice in RadiationPatternSlice
        }
        peak_gain = max(
            np.max(copolarized_gains)
            for copolarized_gains, _ in gains.values())

        for pattern_slice in RadiationPatternSlice:
            copolarized_gains, cross_polarized_gains = gains[pattern_slice]
            simulated_gains = (self._simulated_gains(
                frequencies,
                constants.deg2rad(positions),
                pattern_slice,
            ) if self.simulation is not None else None)

            fig, ax = plt.subplots(figsize=(6, 6))
            self._plot_gains(
                ax,
                positions,
                copolarized_gains,
                cross_polarized_gains,
                simulated_gains,
                labels,
            )
            ax.set_xlabel(f"{pattern_slice.capitalize()} [deg]")
            ax.set_ylabel("Realized Gain [dBi]")
            ax.set_title(f"{title}: {pattern_slice.capitalize()} Cut")
            ax.legend()

            fig, ax = plt.subplots(
                figsize=(6, 6),
                subplot_kw={"projection": "polar"},
            )
            if pattern_slice == RadiationPatternSlice.AZIMUTH:
                ax.set_theta_zero_location("N")
                ax.set_theta_direction(-1)
            self._plot_gains(
                ax,
                constants.deg2rad(positions),
                copolarized_gains,
                cross_polarized_gains,
                simulated_gains,
                labels,
            )
            ax.set_rlim(peak_gain - self.DYNAMIC_RANGE, peak_gain + 5)
            ax.set_thetamin(-180)
            ax.set_thetamax(180)
            ax.set_title(f"{title}: {pattern_slice.capitalize()} Realized "
                         "Gain [dBi]")
            ax.legend()

        for frequency_coefficients, label in zip(coefficients, labels):
            self._plot_3d(frequency_coefficients, peak_gain,
                          f"{title}: 3D Realized Gain ({label})")
        plt.show()

    def _plot_3d(
        self,
        coefficients: SphericalWaveCoefficients,
        peak_gain: float,
        title: str,
    ) -> None:
        """Plots the 3D realized gain at one frequency.

        The radius is the realized gain above the bottom of the dynamic range.
        The boresight points up, the +x-axis points to the right, and the
        +y-axis points into the page.

        Args:
            coefficients: Transmitting coefficients.
            peak_gain: Peak copolarized realized gain in dBi.
            title: Plot title.
        """
        theta, phi = np.meshgrid(
            np.linspace(0, np.pi, self.NUM_3D_THETAS),
            np.linspace(0, 2 * np.pi, self.NUM_3D_PHIS),
            indexing="ij",
        )
        gain = constants.power2db(
            coefficients.realized_gain(theta.ravel(),
                                       phi.ravel())).reshape(theta.shape)
        min_gain = peak_gain - self.DYNAMIC_RANGE
        radius = np.clip(gain - min_gain, 0, None)
        x = radius * np.sin(theta) * np.cos(phi)
        y = radius * np.sin(theta) * np.sin(phi)
        z = radius * np.cos(theta)

        norm = colors.Normalize(min_gain, peak_gain)
        colormap = COLOR_MAPS["parula"]
        fig, ax = plt.subplots(
            figsize=(6, 6),
            subplot_kw={"projection": "3d"},
        )
        ax.plot_surface(
            x,
            y,
            z,
            facecolors=colormap(norm(gain)),
            rstride=1,
            cstride=1,
            shade=False,
        )
        ax.set_aspect("equal")
        ax.set_xticklabels([])
        ax.set_yticklabels([])
        ax.set_zticklabels([])
        ax.set_title(title)
        ax.view_init(elev=30, azim=-50)
        fig.colorbar(
            plt.cm.ScalarMappable(norm=norm, cmap=colormap),
            ax=ax,
            label="Realized Gain [dBi]",
        )

    def _gains(
        self,
        coefficients: list[SphericalWaveCoefficients],
        angles: np.ndarray,
        pattern_slice: RadiationPatternSlice,
    ) -> tuple[list[np.ndarray], list[np.ndarray]]:
        """Computes the copolarized and cross-polarized gains of a slice.

        Args:
            coefficients: Transmitting coefficients for each frequency.
            angles: Angles of the slice in radians from -pi to pi.
            pattern_slice: Radiation pattern slice.

        Returns:
            A 2-tuple consisting of the copolarized and the cross-polarized
            realized gain in dBi for each frequency.
        """
        theta, phi = self._slice_angles(angles, pattern_slice)
        copolarized_gains = []
        cross_polarized_gains = []
        for frequency_coefficients in coefficients:
            copolarized, cross_polarized = self._ludwig3_components(
                frequency_coefficients, theta, phi)
            copolarized_gains.append(constants.power2db(np.abs(copolarized)**2))
            cross_polarized_gains.append(
                constants.power2db(np.abs(cross_polarized)**2))
        return copolarized_gains, cross_polarized_gains

    def _simulated_gains(
        self,
        frequencies: np.ndarray,
        angles: np.ndarray,
        pattern_slice: RadiationPatternSlice,
    ) -> list[np.ndarray]:
        """Computes the simulated total realized gain of a slice.

        Args:
            frequencies: Frequencies in Hz.
            angles: Angles of the slice in radians from -pi to pi.
            pattern_slice: Radiation pattern slice.

        Returns:
            The simulated total realized gain in dBi for each frequency.
        """
        theta, phi = self._slice_angles(angles, pattern_slice)
        return [
            self.simulation.realized_gain(frequency, theta, phi)
            for frequency in frequencies
        ]

    @staticmethod
    def _plot_gains(
        ax: plt.Axes,
        positions: np.ndarray,
        copolarized_gains: list[np.ndarray],
        cross_polarized_gains: list[np.ndarray],
        simulated_gains: list[np.ndarray] | None,
        labels: list[str],
    ) -> None:
        """Plots the realized gains on the given axes.

        With a simulation, the reconstructed and the simulated total realized
        gains are plotted too.

        Args:
            ax: Axes to plot on.
            positions: Angles of the slice.
            copolarized_gains: Copolarized realized gain in dBi for each
                frequency.
            cross_polarized_gains: Cross-polarized realized gain in dBi for each
                frequency.
            simulated_gains: Simulated total realized gain in dBi for each
                frequency, or None without a simulation.
            labels: Labels for each frequency.
        """
        for frequency_index in range(len(copolarized_gains)):
            color = f"C{frequency_index}"
            label = labels[frequency_index]
            ax.plot(
                positions,
                copolarized_gains[frequency_index],
                color=color,
                label=f"{label} (copolarized)",
            )
            ax.plot(
                positions,
                cross_polarized_gains[frequency_index],
                color=color,
                linestyle="--",
                label=f"{label} (cross-polarized)",
            )
            ax.plot(
                positions,
                constants.power2db(
                    constants.db2power(copolarized_gains[frequency_index]) +
                    constants.db2power(cross_polarized_gains[frequency_index])),
                color=color,
                linestyle="-.",
                label=f"{label} (total)",
            )
            if simulated_gains is not None:
                ax.plot(
                    positions,
                    simulated_gains[frequency_index],
                    color=color,
                    linestyle=":",
                    label=f"{label} (simulated total)",
                )

    @staticmethod
    def _slice_angles(
        angles: np.ndarray,
        pattern_slice: RadiationPatternSlice,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Converts the angles of the slice into theta and phi.

        Args:
            angles: Angles in radians from -pi to pi.
            pattern_slice: Radiation pattern slice.

        Returns:
            A 2-tuple consisting of theta and phi in radians.
        """
        positive_phi = (np.pi if pattern_slice == RadiationPatternSlice.AZIMUTH
                        else np.pi / 2)
        theta = np.abs(angles)
        phi = np.where(angles >= 0, positive_phi, positive_phi + np.pi)
        return theta, phi

    def _ludwig3_components(
        self,
        coefficients: SphericalWaveCoefficients,
        theta: np.ndarray,
        phi: np.ndarray,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Decomposes the far field into copolarized and cross-polarized parts.

        Args:
            coefficients: Transmitting coefficients.
            theta: Theta in radians.
            phi: Phi in radians.

        Returns:
            A 2-tuple consisting of the copolarized and the cross-polarized
            far-field components.
        """
        k_theta, k_phi = coefficients.far_field(theta, phi)
        x_component = k_theta * np.cos(phi) - k_phi * np.sin(phi)
        y_component = k_theta * np.sin(phi) + k_phi * np.cos(phi)
        if self.polarization == Polarization.VERTICAL:
            return y_component, x_component
        return x_component, y_component
