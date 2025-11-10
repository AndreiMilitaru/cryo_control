# -*- coding: utf-8 -*-
from __future__ import print_function
import pickle
import os
import numpy as np
import scipy as sp
from math import ceil
from scipy.optimize import curve_fit
import matplotlib.pyplot as plt
from ..visualization.set_axes import set_ax

def ellipse_covariance(cm, n=100, thr=1e-10):
    _, eigvec = np.linalg.eig(cm)
    D = (eigvec.T @ cm @ eigvec)
    D[D < thr] = 0
    t = np.linspace(0, 2*np.pi, n)
    x = np.zeros((2, len(t)))
    for j in range(len(t)):
        x[:, j] = np.array([[np.cos(t[j]), np.sin(t[j])]]
                           ) @ np.sqrt(D) @ eigvec.T
    return x


def lor(f, fc, g, a, n):
    """
    Lorentzian function
    :param f: frequency
    :param fc: center frequency
    :param g: FWHM
    :param a: area
    :param n: background noise
    """
    return a / np.pi * g / 2. / ((f - fc)**2 + (g / 2.)**2) + n


def find_ind(tar, tval):
    """
    Find index in axfrray
    :param tar: array
    :param tval: value for which the index has to be found
    """
    return np.where(abs(tar - tval) == np.min(abs(tar - tval)))[0][0]


def bin_array(arr, wnd):
    """
    Reshape 1D array.
    """
    N = int(int(arr.shape[0] / wnd) * wnd)
    if np.mod(arr.shape[0], wnd) != 0:
        pass
#         print("WARNING: input array size not multiple of window size")
    return arr[:N].reshape(int(N / wnd), wnd).mean(axis=1)


def unwrap(y):
    counter_p = 0
    counter_m = 0
    y_tmp = np.zeros(len(y))
    y_tmp[0] = y[0]
    for i in range(len(y) - 1):
        if (y[i] - y[i - 1]) > 0.9 * np.pi:
            counter_p += 1
        elif (y[i] - y[i - 1]) < -0.9 * np.pi:
            counter_m += 1
        y_tmp[i] = y[i] - (counter_p - counter_m) * np.pi
    return y_tmp


def exp_dec(t, tc, a, n):
    return a * np.exp(-t / tc) + n


def exp_heat(t, tc, a, n):
    return a * (1.0 - np.exp(-t / tc)) + n


def print_dict(v, prefix=''):
    if isinstance(v, dict):
        for k, v2 in v.items():
            p2 = "{}['{}']".format(prefix, k)
            print_dict(v2, p2)
    elif isinstance(v, list):
        for i, v2 in enumerate(v):
            p2 = "{}[{}]".format(prefix, i)
            print_dict(v2, p2)
    else:
        print('{}'.format(prefix))


def demod_filter(freq, TC, order):
    return 1/(np.abs(1+1j*2*np.pi*freq*TC)**2)**order


def demod_filter_tf(freq, TC, order):
    return 1/((1+1j*2*np.pi*freq*TC))**order


def compute_psd(y, dt, n_seg=1, estimator='mean', fast=True):
    N = len(y)
    pt_seg = N//n_seg
    N_fft = int(pt_seg*n_seg)
    if fast:
        pt_seg = 2**int(np.log2(N/n_seg))
        n_seg = N//pt_seg
        N_fft = int(pt_seg*n_seg)
    wnd = sp.signal.windows.hann(pt_seg)
    wnd /= np.sqrt(np.mean(wnd**2))
    wnd = np.repeat(wnd[np.newaxis, :], n_seg, axis=0)
    if estimator == 'mean':
        psd = np.mean(abs(sp.fftpack.fftshift(sp.fftpack.fft(
            wnd * y[(N-N_fft)//2:(N+N_fft)//2].reshape((n_seg, pt_seg)), axis=1)/pt_seg))**2, axis=0)
    elif estimator == 'median':
        psd = np.median(abs(sp.fftpack.fftshift(sp.fftpack.fft(
            wnd * y[(N-N_fft)//2:(N+N_fft)//2].reshape((n_seg, pt_seg)), axis=1)/pt_seg))**2, axis=0)
    f = sp.fftpack.fftshift(sp.fftpack.fftfreq(pt_seg, d=dt))
    return f, psd


def derive_psd(data, sampling_rate, method='welch',
               subdivision_factor=1, nfft_factor=None,
               pad_zeros_pow2=False, return_onesided=True,
               detrend=None, cut_to_power2=False):
    """Derive the power spectral density from a time trace.

    There are two methods available for deriving the PSD: standard FFT
    and the Welch method that offers windowing to avoid spectral
    leakage.

    Note
    ----
    The Welch method uses the function `scipy.signal.welch and does
    not include the DC component of the signal.

    Parameters
    ----------
    data : numpy.ndarray
        1D array of equally spaced time trace data.
    sampling_rate : float
        sampling rate of the equally spaced time trace data
    method : {'fft', 'welch'}, optional
        Method used for derivation of power spectral density. Either
        'fft' for using standard FFT, or 'welch' for Welch's
        windowing method.
    subdivision_factor : int, optional
        The subdivision factor used for deriving the size of the
        window for the 'welch' method. For the 'fft' method, the time
        trace will be devided into this number of segments.
    nfft_factor : float, optional
        Factor of how much longer the spectrum vector should be
        compared to the data vector. For values >1 the data vector
        is zero-padded. Defaults to None (no change in vector length).
    detrend : optional
        When using the 'welch' method, this argument is used there.
    cut_to_power2: bool, optional
        The required frequency resolution fixes the number of points per segment
        in the Welch estimation of the power spectral density. It is computationally
        advantageous, however, to have the number of points given by a power of two.
        It cut_to_power2 is True, then the segment size is adjusted accordingly.
        Defaults to False.
    Returns
    -------
    numpy.ndarray
        power spectral density for the time trace data
    numpy.ndarray
        frequency array of the PSD

    To see the effect of the method, try subdivision factor of 10
    and 16 for both methods ('fft' and 'welch'). For 'fft' you will
    see spectral leakage with a subdivision factor of 16, not so for
    'welch'. Thus 'welch' is usually the better option. But note
    that 'welch' does not include the DC component of the signal!
    """

    if pad_zeros_pow2 and subdivision_factor == 1:
        defifict = int(2 ** np.ceil(np.log2(len(data))) - len(data))
        data = np.pad(data, (defifict, 0), mode='constant')
    if method.lower() in 'fft':
        # subdivide time trace
        part_length = len(data) // subdivision_factor
        data = [data[i * part_length:(i + 1) * part_length]
                for i in range(subdivision_factor)]
        psd = []

        # Derive Frequency Step
        if nfft_factor is not None:
            n = int(part_length * nfft_factor)
        else:
            n = part_length
        frequency_step = sampling_rate / n

        for i in range(subdivision_factor):
            if nfft_factor is not None:
                fft_data = np.fft.fftshift(np.abs(
                    np.fft.fft(data[i], n=n)) / n)
            else:
                fft_data = np.fft.fftshift(np.abs(
                    np.fft.fft(data[i])) / len(data[i]))

            if return_onesided:
                # Drop negative Frequencies and correct at f=0, multiply by sqrt(2) since Sx = 2Sxx
                fft_data = np.sqrt(2) * fft_data[len(fft_data) // 2:]
                fft_data[0] /= np.sqrt(2)

            # Derive Power Spectral Density
            psd.append((fft_data) ** 2 / frequency_step)

        psd = np.average(psd, axis=0)

        if return_onesided:
            frequency = np.linspace(0, frequency_step * (len(psd) - 1),
                                       len(psd))
        else:
            frequency = np.linspace(- frequency_step * (len(psd) - 1) / 2, frequency_step * (len(psd) - 1) / 2,
                                       len(psd))

    elif method.lower() in 'welch':
        # Derive size of segments
        segment_size = int(len(data) / subdivision_factor)

        if cut_to_power2:
            segment_size = int(2 ** (ceil(np.log2(segment_size))))

        # Derive single-sided PSD using Welch's method
        if nfft_factor is not None:
            frequency, psd = sp.signal.welch(
                data, sampling_rate,
                nperseg=segment_size, return_onesided=return_onesided,
                nfft=int(len(data) * nfft_factor))
        else:
            frequency, psd = sp.signal.welch(
                data, sampling_rate,
                nperseg=segment_size, return_onesided=return_onesided, detrend=detrend)

        if not return_onesided:
            frequency = np.fft.fftshift(frequency)
            psd = np.fft.fftshift(psd)

    elif method.lower() in 'rfft':
        # Derive size of segments
        sample_size = len(data) // subdivision_factor
        if sample_size == 0:
            sample_size = 1
            subdivision_factor = len(data)
            print('Subdivision factor bigger than sample size. Reducing subdivision factor to maximal value.')

        # Make Sample Size compatible with division factor
        data = data[:sample_size * subdivision_factor]

        data_split = np.array(np.hsplit(data, subdivision_factor))

        if nfft_factor is not None:
            n = int(sample_size * nfft_factor)
        else:
            n = sample_size

        if pad_zeros_pow2 and subdivision_factor != 1:
            if nfft_factor is not None:
                n = int(2 ** np.ceil(np.log2(len(data_split[0]) * nfft_factor)))
            else:
                n = int(2 ** np.ceil(np.log2(len(data_split[0]))))
            psd = np.mean(abs(np.fft.rfft(data_split, n=n, axis=1)) ** 2, axis=0)
        else:
            psd = np.mean(abs(np.fft.rfft(data_split, n=n, axis=1)) ** 2, axis=0)
        psd *= 2 / (sampling_rate * n)
        psd[0] /= 2

        frequency = np.fft.rfftfreq(n, 1 / sampling_rate)

    else:
        raise ValueError('invalid method')

    return psd, frequency


def guess_lorentzian_fit_parameters(frequency, psd, x=0, cutoff_freq=0):
    """
    """

    if cutoff_freq > 0:
        # Cut out 1/f-peak
        cutoff = np.where(frequency >= cutoff_freq)[0][0]

        psd = psd[cutoff:]
        frequency = frequency[cutoff:]

    if x is not None:
        # Get indices of sorted psd array
        sorted_list = sorted(psd, reverse=True)
        index_list = sorted(range(psd.size), key=lambda y: psd[y], reverse=True)

        # Take xth element of indices array as estimate for the peak
        # (try to avoid spikes)
        f_0 = frequency[index_list[x]]

        # Find FWHM of peak
        half_max_index = index_list[
            np.where(sorted_list <= sorted_list[x]/2)[0][0]]
        fwhm = 2*abs(f_0-frequency[half_max_index])

        amplitude = sorted_list[x] * fwhm**2 * f_0**2
    else:
        psd_max = np.max(psd)

        index_omega_0 = np.where(psd == np.max(psd))[0][0]
        f_0 = frequency[index_omega_0]

        index_omega_1 = index_omega_0 + np.where(
            psd[index_omega_0:] <= psd_max/2)[0][0]
        omega_1 = frequency[index_omega_1]
        fwhm = 2*abs(omega_1-f_0)

        amplitude = psd_max * fwhm**2 * f_0**2

    return [amplitude, fwhm, f_0]


def get_psd_window(frequency, psd, center, width):
    frequency_low = center - width/2
    frequency_high = center + width/2

    index_range = np.arange(
        np.where(frequency >= frequency_low)[0][0],
        np.where(frequency <= frequency_high)[0][-1])

    return frequency[index_range], psd[index_range]


def fit_lorentzian(frequency, psd, guess=(1e8, 10000, 80000, 0)):
    """Fit Lorentzian to the Power Spectral Density using
    least-square-fit.

    arguments:
    freq -- array of frequencies
    psd -- power spectral density
    guess -- list with guesses of the 3/4 fit parameters (i.e.
             generated by guess_lorentzian_fit_parameters)

    returns:
    params -- array of the four parameters from the fit
    """

    # Perform the Fit
    params, cov = curve_fit(lorentzian, frequency, psd, guess)

    return params, cov


def lorentzian(x, amplitude, gamma, center, offset=0.0):
    """Returns the Lorentzian Distribution on a linear scale."""
    return amplitude/((x**2 - center**2)**2 + gamma**2 * x**2) + offset


def log_lorentzian(f, a1, a2, a3, a4=0):
    """Returns the Lorentzian Distribution on a dB-scale."""
    # return 10*numpy.log10(a1/((f**2 - a3**2)**2 + a2**2 * f**2) + a4)
    return 10*np.log10(lorentzian(f, a1, a2, a3, a4))


def fit_log_lorentzian(frequency, psd, guess=(1e20, 10000, 80000, 0)):
    """Fit Lorentzian to the Power Spectral Density using
    least-square-fit.

    arguments:
    freq -- array of frequencies
    psd -- power spectral density in dB scale
    guess -- list with guesses of the 3/4 fit parameters (i.e.
             generated by guess_lorentzian_fit_parameters)

    returns:
    params -- array of the four parameters from the fit
    """

    # Perform the Fit
    params, cov = curve_fit(log_lorentzian, frequency,
                            10*np.log10(psd), guess)

    return params, cov


def fit_psd(psd, frequency, guess_f0=None, guess_fwhm=None,
            guess_amplitude=None, fit_window=None, fit_scaling='log',
            fit_offset=True, plot_fit=False):
    """Fit a Lorentzian to the power spectral density.

    Before the fit is preformed, quess parameters are derived from
    the PSD (or specified by parameters). A window for fitting can
    be specified. The fit can either be performed with linear
    scaling, or with logarithmic scaling. For the latter
    10*log10(data) is taken for the fit. For monitoring, the fit
    together with the data may be plotted.

    Parameters
    ----------
    psd : numpy.ndarray
        1D array of the power spectral density which shall be fitted.
    frequency : numpy.ndarray
        1D array of the frequencies corresponding to the PSD.
    guess_f0 : float, optional
        Guess value for the center frequency. If not specified,
        it will be estimated from the PSD data.
    guess_fwhm : float, optional
        Guess value for the FWHM of the peak. If not specified,
        it will be estimated from the PSD data.
    guess_amplitude : float, optional
        Guess value for the amplitude of the peak. If not specified,
        it will be estimated from the PSD data.
    fit_window : float, optional
        Width of the window used for fitting. If not specified,
        the entire PSD will be used. The window is centered around
        quess_f0 (specified or calculated).
    fit_scaling : {'log', 'linear'}, optional
        Use logarithmic, or linear scaling of the data for fitting.
        Defaults to 'log'.
    fit_offset : bool, optional
        Include an additional offset term to the fit model to account
        for a noise floor. Defaults to True.
    plot_fit : bool, optional
        Plot the fit together with the data. Defaults to False.

    Returns
    -------
    numpy.ndarray
        Array of the fit parameters ([amplitude, damping, frequency,
        offset]).
    numpy.ndarray
        2D array with the covariance matrix.
    """

    # Guess fit parameters
    if guess_amplitude is not None and guess_f0 is not None and \
            guess_fwhm is not None:
        guess = [guess_amplitude, guess_fwhm, guess_f0]
    elif guess_f0 is not None and guess_fwhm is not None:
        guess_amplitude = psd[np.where(
            frequency >= guess_f0)[0][0]] * guess_fwhm**2 * guess_f0**2
        guess = [guess_amplitude, guess_fwhm, guess_f0]
    elif guess_f0 is not None:
        guess = guess_lorentzian_fit_parameters(frequency, psd)
        guess[2] = guess_f0
    else:
        guess = guess_lorentzian_fit_parameters(frequency, psd)

    if fit_offset:
        guess.append(0)

    # Fit window
    if fit_window is not None:
        frequency, psd = get_psd_window(frequency, psd, guess[2],
                                        fit_window)

    # Perform fit
    try:
        if fit_scaling in 'log':
            params, cov = fit_log_lorentzian(frequency, psd, guess)
        elif fit_scaling in 'linear':
            params, cov = fit_lorentzian(frequency, psd, guess)
        else:
            params, cov = None, None
    except RuntimeError:
        print("ERROR: fit failed")
        params, cov = None, None

    # Plot fit
    if plot_fit and params is not None:
        fit_curve = lorentzian(frequency, *params)

        fig = plt.figure(figsize=(3.13, 2.5), frameon=True, dpi=160)
        ax = fig.add_subplot(111)
        ax.plot(frequency/1000, psd, 'C0.', label='data')
        ax.plot(frequency/1000, fit_curve, 'C1', label='fit')
        ax.set_yscale('log')
        set_ax(ax, xlabel='Frequency (kHz)', ylabel=r'PSD (V$^2$/Hz)', legend=True, fs=7, fs_legend=6, grid_alpha=0.3)
        plt.tight_layout()
        plt.show()

    return params, cov


def calibrate(fit_parameters, temperature, gas_pressure, density=2200,
              particle_size=None):
    #        float or (float, float), float or (float, float))
    """Derive calibration parameters and their errors from fit
    parameters.

    Given the parameters of an Lorentzian fit (amplitude, FWHM), the
    temperature and the gas pressure, the following values are derived:

    - particle radius
    - particle mass (from the radius, using the density
      $\rho_\mathrm{SiO_2}=2200 g cm^-3$)
    - calibration factor for relating the measured values to
      displacement in nm
    - R factor, necessary for deriving the effective temperature

    Notes
    -----
    More detailed information can be found in the appendix of Jan
    Gieseler's PhD thesis.

    The function expects fit parameters that belong to a PSD in
    f-space. See calibration document for details.

    The errors are not necessary as input parameters. 0 will be assumed.

    Parameters
    ----------
    fit_parameters
        Tuple of:
        -   ndarray with parameters of the fitted Lorentzian in the form
            [amplitude, FWHM, center frequency, offset]. At least the
            first two items of the list are necessary
        -   Covariance matrix for fit_parameters as returned by
            scipy.optimize.curve_fit.
    temperature
        Tuple of:
        -   Temperature at which the data was taken, in Kelvin (K).
        -   Standard deviation of the temperature value T0.
    gas_pressure
        Tuple of:
        -   Pressure at which the data was taken, in mBar.
        -   Standard deviation of the pressure value gas_pressure.
    density : float, optional
        Density of the particle in kg/m^3, Default is 2200.
    particle_size : optional
        Tuple of:
        -   Particle radius, in m.
        -   Standard deviation of the particle size in m.

    Returns
    -------
    tuple of float:
        calibration factor and its error
    tuple of float:
        R factor and its error
    tuple of float:
        particle radius and its error
    tuple of float:
        particle mass and its error
    """

    if type(fit_parameters) is not tuple:
        fit_parameters = (
        fit_parameters, np.zeros((len(fit_parameters),
                                     len(fit_parameters))))
    if type(temperature) is not tuple:
        temperature = (temperature, 0)
    if type(gas_pressure) is not tuple:
        gas_pressure = (gas_pressure, 0)

    # mBar to Pa
    gas_pressure = (gas_pressure[0] * 100, gas_pressure[1] * 100)

    # Constants
    dm = 0.372e-9
    eta = 18.27e-6
    rho_SiO2 = density

    if particle_size is None:
        particle_size = \
            0.619 * (9 * np.pi / np.sqrt(2)) * (eta * dm ** 2 / (
                rho_SiO2 * sp.constants.Boltzmann * temperature[0])) * \
            (gas_pressure[0] / (2 * np.pi * fit_parameters[0][1]))

        particle_size_error = \
            np.abs(particle_size) * np.sqrt(
                (temperature[1] / temperature[0]) ** 2 +
                (gas_pressure[1] / gas_pressure[0]) ** 2 +
                (np.sqrt(fit_parameters[1][1, 1]) /
                 fit_parameters[0][1]) ** 2)

    elif type(particle_size) is tuple:
        particle_size_error = particle_size[1]
        particle_size = particle_size[0]

    particle_mass = 4 * np.pi * rho_SiO2 * particle_size ** 3 / 3

    particle_mass_error = np.abs(
        particle_mass) * 3 * particle_size_error / particle_size

    R_calibrated = 2 * np.pi ** 2 * fit_parameters[0][0] / \
        fit_parameters[0][1]

    R_calibrated_error = \
        np.abs(R_calibrated) * np.sqrt(
            (np.sqrt(fit_parameters[1][0, 0]) /
             fit_parameters[0][0]) ** 2 +
            (np.sqrt(fit_parameters[1][1, 1]) /
             fit_parameters[0][1]) ** 2 -
            (2 * fit_parameters[1][0, 1] /
             (fit_parameters[0][0] * fit_parameters[0][1])))

    c_calibrated = 2 * np.pi * np.sqrt(
        fit_parameters[0][0] / fit_parameters[0][1] * np.pi *
        particle_mass / (2 * sp.constants.Boltzmann * temperature[0]))

    c_calibrated_error = np.abs(c_calibrated) * np.sqrt(
        (1.5 * gas_pressure[1] / gas_pressure[0]) ** 2 +
        (2 * temperature[1] / temperature[0]) ** 2 +
        (np.sqrt(fit_parameters[1][0, 0]) /
         (2 * fit_parameters[0][0])) ** 2 +
        (2 * np.sqrt(fit_parameters[1][1, 1]) /
         fit_parameters[0][1]) ** 2 -
        (2 * fit_parameters[1][0, 1] /
         (fit_parameters[0][0] * fit_parameters[0][1])))

    return (c_calibrated, c_calibrated_error), \
           (R_calibrated, R_calibrated_error), \
           (particle_size, particle_size_error), \
           (particle_mass, particle_mass_error)


def printProgressBar(iteration,
                     total,
                     prefix='',
                     suffix='',
                     decimals=1,
                     length=100,
                     fill='█'):
    """
    Call in a loop to create terminal progress bar
    @params:
        iteration   - Required  : current iteration (Int)
        total       - Required  : total iterations (Int)
        prefix      - Optional  : prefix string (Str)
        suffix      - Optional  : suffix string (Str)
        decimals    - Optional  : positive number of decimals in percent complete (Int)
        length      - Optional  : character length of bar (Int)
        fill        - Optional  : bar fill character (Str)
    """
    percent = ("{0:." + str(decimals) + "f}").format(
        100 * (iteration / float(total)))
    filledLength = int(length * iteration // total)
    bar = fill * filledLength + '-' * (length - filledLength)
    print('\r%s |%s| %s%% %s' % (prefix, bar, percent, suffix), end='')
    # Print New Line on Complete
    if iteration == total:
        print()


red = (227/255.0, 26/255.0, 28/255.0)
slightred = (234/255.0, 64/255.0, 64/255.0)
sslightred = (247/255.0, 81/255.0, 81/255.0)
lightred = (250/255.0, 152/255.0, 151/255.0)
blue = (32/255.0, 120/255.0, 180/255.0)
slightblue = (38/255.0, 146/255.0, 217/255.0)
sslightblue = (88/255.0, 163/255.0, 203/255.0)
lightblue = (166/255.0, 206/255.0, 227/255.0)
green = (53/255.0, 161/255.0, 46/255.0)
lightgreen = (175/255.0, 221/255.0, 138/255.0)
orange = (235/255.0, 109/255.0, 27/255.0)
lightorange = (250/255.0, 163/255.0, 46/255.0)
darkorange = (222/255.0, 129/255.0, 1/255.0)
midpurple = (115/255.0, 75/255.0, 158/255.0)
lightpurple = (155/255.0, 89/255.0, 182/255.0)
purple = (88/255.0, 57/255.0, 121/255.0)
darkred = (173/255.0, 20/255.0, 20/255.0)
darkblue = (23/255.0, 91/255.0, 136/255.0)
darkgreen = (50/255.0, 117/255.0, 40/255.0)
darkpurple = (116/255.0, 61/255.0, 122/255.0)
black = 'k'
white = 'w'
gray = 'gray'
lightgray = 'lightgray'

allcolors = [red, slightred, sslightred, lightred, blue, slightblue, sslightblue, lightblue, green, lightgreen,
             orange, lightorange, darkorange, midpurple, lightpurple, purple, darkred, darkblue, darkgreen, darkpurple]
allcolornames = ["red", "slightred", "sslightred", "lightred", "blue", "slightblue", "sslightblue", "lightblue", "green", "lightgreen",
                 "orange", "lightorange", "darkorange", "midpurple", "lightpurple", "purple", "darkred", "darkblue", "darkgreen", "darkpurple"]

color_cycle = [slightblue, red, green, orange, lightpurple,
               lightblue, lightred, lightgreen, lightorange]

# ratiocolor = (244/255.0,177/255.0, 131/255.0)
# ratiocolordark = (197/255.0, 90/255.0, 17/255.0)


def colors1():
    return [blue, green, red, midpurple, orange, lightblue, lightgreen, lightred, lightpurple, lightorange]


def darkcolors1():
    return [darkblue, darkgreen, darkred, darkpurple, darkorange, blue, green, red, purple, orange]


def lightcolors1():
    return [lightblue, lightgreen, lightred, lightpurple, lightorange]


def sns_reds():
    return [(0.99506343743380377, 0.859653987604029, 0.7986620650571935),
            (0.98823529481887817, 0.6866743746925803, 0.57788544519274843),
            (0.98658977396347947, 0.5067281983646692, 0.38123799246900225),
            (0.95700115596546842, 0.30871203658627527, 0.22191465613888758),
            (0.83704729921677534, 0.13394848298208384, 0.13079584956753487),
            (0.6663437338436351, 0.063391003889196051, 0.086412920408389146)]


def sns_blues():
    return [(0.85840831293779263, 0.91344867874594293, 0.96456747616038607),
            (0.73094965079251462, 0.83947713375091548, 0.92132257293252384),
            (0.53568628967977039, 0.7460822911823497, 0.86425221877939562),
            (0.32628989885835086, 0.61862362903707169, 0.80279893524506507),
            (0.16696656059985066, 0.48069205132185244, 0.72915034294128422),
            (0.044059979477349451, 0.33388697645243476, 0.62445215617909156)]


def sns_grays():
    return [(0.92950404111076801, 0.92950404111076801, 0.92950404111076801),
            (0.81911573550280403, 0.81911573550280403, 0.81911573550280403),
            (0.677001172654769, 0.677001172654769, 0.677001172654769),
            (0.50857363752290308, 0.50857363752290308, 0.50857363752290308),
            (0.35912342246840978, 0.35912342246840978, 0.35912342246840978),
            (0.16793541627771713, 0.16793541627771713, 0.16793541627771713)]


def sns_greens():
    return [(0.88281430917627668, 0.9546943510279936, 0.86219147303525134),
            (0.73714726672453035, 0.89551711503197162, 0.7108343117377337),
            (0.55732411999328468, 0.81642446307575001, 0.54695887647423092),
            (0.33882353901863099, 0.71172627631355734, 0.40584391180206747),
            (0.17139562607980241, 0.58151482694289269, 0.29790081942782681),
            (0.017762399946942051, 0.44267590116052069, 0.18523645330877864)]


def sns_greenblue():
    return [(0.8682814380701851, 0.94888120258555697, 0.84765860192915976),
            (0.75903115623137529, 0.90563629935769474, 0.75434065285850971),
            (0.58477509874923561, 0.83869282007217405, 0.73448675169664268),
            (0.3799308030044331, 0.74309882346321554, 0.80276817784589882),
            (0.20845829207523198, 0.59340256172067973, 0.76899655356126673),
            (0.049134950339794162, 0.42611304170945108, 0.68364477087469666)]


def sns_greenblue_d():
    return [(0.21697808798621682, 0.32733564601225013, 0.36941176807179171),
            (0.23442778952760632, 0.45820839330261826, 0.54352941859002213),
            (0.25140587751382315, 0.58554403931486831, 0.71294118666181383),
            (0.32480841754308709, 0.68493145540648814, 0.78994746862673293),
            (0.45066770474895151, 0.75099834881576832, 0.77038576275694604),
            (0.58002308326608998, 0.81890043370863974, 0.75028067616855398)]
