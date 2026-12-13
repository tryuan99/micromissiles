"""Plots the time-domain response of the S-parameters in Touchstone files."""

import matplotlib.pyplot as plt
import numpy as np
from absl import app, flags

import utils.visualization.mpl_config
from utils import constants
from utils.devices.fieldfox_calibration import FieldFoxCalibration
from utils.network.sparam_viewer import SParamViewer
from utils.network.time_domain import TimeDomain

FLAGS = flags.FLAGS

# Zero-padding factor.
ZERO_PADDING = 16


def main(argv):
    assert len(argv) == 1

    networks = []
    for file in FLAGS.files:
        viewer = SParamViewer(file)
        sparams = viewer.s_matrix()
        if FLAGS.vna_calibration:
            calibration = FieldFoxCalibration(FLAGS.vna_calibration)
            sparams = calibration.correct_two_port(viewer.frequency(), sparams)
        networks.append((viewer.frequency(), sparams))

    for i in (1, 2):
        for j in (1, 2):
            fig, ax = plt.subplots(figsize=(6, 6))
            for frequencies, sparams in networks:
                times, response = TimeDomain.response(
                    frequencies,
                    sparams[:, i - 1, j - 1],
                    ZERO_PADDING,
                )
                ax.plot(
                    np.fft.fftshift(times) * 1e9,
                    constants.mag2db(np.abs(np.fft.fftshift(response))),
                )
            if FLAGS.time_gating_start is not None:
                ax.axvspan(
                    FLAGS.time_gating_start * 1e9,
                    FLAGS.time_gating_stop * 1e9,
                    alpha=0.2,
                )
            ax.set_xlabel("Time [ns]")
            ax.set_ylabel(f"S{i}{j} [dB]")
            ax.set_xlim(
                None if FLAGS.tmin is None else FLAGS.tmin * 1e9,
                None if FLAGS.tmax is None else FLAGS.tmax * 1e9,
            )
    plt.show()


if __name__ == "__main__":
    flags.DEFINE_multi_string("files", None, "Touchstone files.")
    flags.DEFINE_string(
        "vna_calibration", None,
        "Optional FieldFox state file (.sta) whose user calibration is "
        "applied to the S-parameters.")
    flags.DEFINE_float("tmin", None,
                       "Optional minimum time in seconds to plot.")
    flags.DEFINE_float("tmax", None,
                       "Optional maximum time in seconds to plot.")
    flags.DEFINE_float("time_gating_start", None,
                       "Optional time gate start in seconds to show.")
    flags.DEFINE_float("time_gating_stop", None,
                       "Optional time gate stop in seconds to show.")
    flags.mark_flag_as_required("files")

    app.run(main)
