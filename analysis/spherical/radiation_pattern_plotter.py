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
    """Plots the copolarized and cross-polarized realized gain of both slices,
    the total against the simulated realized gain and the 3D realized gain.

    The azimuth slice lies in the horizontal xz-plane with positive azimuth
    toward the -x-axis, i.e., to the right when looking from behind the antenna
    along its boresight. The elevation slice lies in the vertical yz-plane with
    positive elevation toward the +y-axis (up). The copolarization and the
    cross-polarization follow Ludwig's third definition.

    Attributes:
        polarization: Polarization of the test antenna, i.e., the
            copolarization along the +y-axis if vertical and along the +x-axis
            if horizontal.
        simulation: Optional simulated realized gain.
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
            simulation: Optional simulated realized gain.
        """
        self.polarization = polarization
        self.simulation = simulation

    def plot(
        self,
        coefficients: list[SphericalWaveCoefficients],
        frequencies: np.ndarray,
        labels: list[str] | None,
    ) -> None:
        """Plots the power of each coefficient, the realized gain of each slice
        in Cartesian and polar axes, the total against the simulated realized
        gain, and the 3D realized gain.

        Args:
            coefficients: Transmission coefficients for each frequency.
            frequencies: Frequencies in Hz.
            labels: Labels for each frequency, or None to label each frequency
                in GHz.

        Raises:
            ValueError: If there is not one label for each frequency.
        """
        if labels is None:
            labels = [f"{frequency / 1e9:g} GHz" for frequency in frequencies]
        if len(labels) != len(coefficients):
            raise ValueError("One label is required for each frequency.")

        for frequency_coefficients, label in zip(coefficients, labels):
            self._plot_coefficient_powers(frequency_coefficients, label)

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
            self._plot_cartesian_and_polar(
                positions,
                {
                    "copolarized": copolarized_gains,
                    "cross-polarized": cross_polarized_gains,
                },
                labels,
                pattern_slice,
                peak_gain,
            )
            if self.simulation is not None:
                theta, phi = self._slice_angles(
                    constants.deg2rad(positions),
                    pattern_slice,
                )
                total_gains = [
                    constants.power2db(
                        frequency_coefficients.realized_gain(theta, phi))
                    for frequency_coefficients in coefficients
                ]
                simulated_gains = [
                    self.simulation.realized_gain(frequency, theta, phi)
                    for frequency in frequencies
                ]
                self._plot_cartesian_and_polar(
                    positions,
                    {
                        "measured": total_gains,
                        "simulated": simulated_gains,
                    },
                    labels,
                    pattern_slice,
                    np.nanmax(total_gains + simulated_gains),
                )

        for frequency_coefficients in coefficients:
            self._plot_3d(frequency_coefficients, peak_gain)
        plt.show()

    @staticmethod
    def _plot_coefficient_powers(
        coefficients: SphericalWaveCoefficients,
        label: str,
    ) -> None:
        """Plots the power of the coefficients of each degree n.

        Args:
            coefficients: Transmission coefficients.
            label: Label of the frequency.
        """
        power = constants.power2db(
            np.sum(np.abs(coefficients.values[:, 1:])**2, axis=(0, 2)))
        min_power = np.max(power) - RadiationPatternPlotter.DYNAMIC_RANGE

        fig, ax = plt.subplots(figsize=(6, 6))
        ax.bar(
            np.arange(1, coefficients.max_degree + 1),
            np.clip(power - min_power, 0, None),
            bottom=min_power,
            label=label,
        )
        ax.set_xlabel(r"Degree $n$")
        ax.set_ylabel("Power [dB]")
        ax.legend()

    def _plot_cartesian_and_polar(
        self,
        positions: np.ndarray,
        gains: dict[str, list[np.ndarray]],
        labels: list[str],
        pattern_slice: RadiationPatternSlice,
        peak_gain: float,
    ) -> None:
        """Plots the realized gains of a slice in Cartesian and polar axes.

        Args:
            positions: Angles of the slice in degrees.
            gains: Realized gain in dBi for each frequency by curve name.
            labels: Labels for each frequency.
            pattern_slice: Radiation pattern slice.
            peak_gain: Peak realized gain in dBi.
        """
        fig, ax = plt.subplots(figsize=(6, 6))
        self._plot_gains(ax, positions, gains, labels)
        ax.set_xlabel(f"{pattern_slice.capitalize()} [deg]")
        ax.set_ylabel("Realized Gain [dBi]")
        ax.legend()

        fig, ax = plt.subplots(
            figsize=(6, 6),
            subplot_kw={"projection": "polar"},
        )
        if pattern_slice == RadiationPatternSlice.AZIMUTH:
            ax.set_theta_zero_location("N")
            ax.set_theta_direction(-1)
        self._plot_gains(ax, constants.deg2rad(positions), gains, labels)
        ax.set_rlim(peak_gain - self.DYNAMIC_RANGE, peak_gain + 5)
        ax.set_thetamin(-180)
        ax.set_thetamax(180)
        ax.set_xlabel(f"{pattern_slice.capitalize()} [deg]")
        ax.legend()

    @staticmethod
    def _plot_gains(
        ax: plt.Axes,
        positions: np.ndarray,
        gains: dict[str, list[np.ndarray]],
        labels: list[str],
    ) -> None:
        """Plots the realized gains on the given axes.

        Each curve has its own line style. Each curve has its own color with one
        frequency and each frequency has its own color otherwise.

        Args:
            ax: Axes to plot on.
            positions: Angles of the slice.
            gains: Realized gain in dBi for each frequency by curve name.
            labels: Labels for each frequency.
        """
        for frequency_index, label in enumerate(labels):
            for trace_index, (name, trace_gains) in enumerate(gains.items()):
                color_index = (trace_index
                               if len(labels) == 1 else frequency_index)
                ax.plot(
                    positions,
                    trace_gains[frequency_index],
                    color=f"C{color_index}",
                    linestyle=("-", "--")[trace_index],
                    label=f"{label} ({name})",
                )

    def _plot_3d(
        self,
        coefficients: SphericalWaveCoefficients,
        peak_gain: float,
    ) -> None:
        """Plots the 3D realized gain at one frequency.

        The radius is the realized gain above the bottom of the dynamic range.
        The boresight points up, the +x-axis points to the right, and the
        +y-axis points into the page.

        Args:
            coefficients: Transmission coefficients.
            peak_gain: Peak copolarized realized gain in dBi.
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
            coefficients: Transmission coefficients for each frequency.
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
            coefficients: Transmission coefficients.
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
