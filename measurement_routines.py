import sys
sys.path.append('C:\\')
from .cryolev.utils import calibrate, fit_psd, find_ind
import numpy as np
import matplotlib.pyplot as plt
import time
import os
from .visualization.set_axes import set_ax
from .device.PeakTech4046 import PeakTech4046
from .device.Agilent_33250A import Agilent33250A
from .cryolev.demodulation_recorder.utils import *
import datetime
from scipy import signal as spsig
import functools
from warnings import warn

default_detuning = 80e6 + 980e3
default_detuning2 = 80e6 - 980e3
default_T = 0.5 * 17.476e-3

""" Old data
# New values as of 20th October 2022
polycoeffs = {'c0': 0.003528976819325227,
              'c1': -0.0029603968902104693,
              'c2': 0.18464052318635005,
              'c3': -3.5217007584126696,
              'c4': 79.03120916177382,
              'c5': -69.2722455894628,
              'c6': -29.282132997232587,
              'c7': 31.296860759903}
              
"""

# New values as of 5th December 2023
polycoeffs = {'c0': 0.004573259828022531,
             'c1': -0.0020040535333955014,
             'c2': 0.05777766649993556,
             'c3': -0.6673069283588964,
             'c4': 13.337964217829608,
             'c5': -9.505932401388888,
             'c6': -8.822238251800194,
             'c7': 7.074992432979526}


def delta_zero(qv, av):
    """
    Written by Titta.
    The secular equation recursive determinant (truncated to third order)
    """

    return (
                       5308416.0 * av - 3612672.0 * av ** 2 + 872704.0 * av ** 3 - 92416.0 * av ** 4 + 4704.0 * av ** 5 - 112.0 * av ** 6 +
                       av ** 7 + 2654208.0 * qv ** 2 - 1327104 * av * qv ** 2 + 222592.0 * av ** 2 * qv ** 2 - 16160.0 * av ** 3 * qv ** 2 +
                       520.0 * av ** 4 * qv ** 2 - 6.0 * av ** 5 * qv ** 2 - 50688.0 * qv ** 4 + 9632.0 * av * qv ** 4 - 560.0 * av ** 2 * qv ** 4 +
                       10.0 * av ** 3 * qv ** 4 + 80.0 * qv ** 6 - 4.0 * av * qv ** 6) / (
                       (-36.0 + av) ** 2 * (-16.0 + av) ** 2 * (-4.0 + av) ** 2 * (av + 1.0e-9))


def eigv_PT(qv, av):
    """
    Written by Titta.
    Calculates one of the approximate (3rd cumulant) eigenvalues of the stability matrix for the secular dynamics in the PT
    Without damping real part != 0 yields a single mode instability (eigenVs form conjugate pairs)
    imaginary part yields the secular frequency.
    """
    return (2.0j / np.pi) * np.arcsin(np.emath.sqrt(
        delta_zero(qv, av) * np.sin(np.pi * np.emath.sqrt(av) / 2.0) * np.sin(
            np.pi * np.emath.sqrt(av) / 2.0)) + 1.0e-8j)


def trap_pwr(v, c_dict):
    tmp = v*0
    for key in c_dict.keys():
        tmp += c_dict[key] * v**int(key[1:])
    return tmp


def set_endcap_electrodes(dac, v_1, v_2):
    endcap1 = 7
    endcap2 = 6
    byte1 = dac.voltage2byte(endcap1, v_1)
    byte2 = dac.voltage2byte(endcap2, v_2)
    if byte1 is not None: dac.write('channel{:d}:value {:d}'.format(endcap1, byte1))
    if byte2 is not None: dac.write('channel{:d}:value {:d}'.format(endcap2, byte2))


def get_endcap_electrodes(dac):
    endcap1 = 7
    endcap2 = 6
    v_1 = dac.query('channel{:d}:value?'.format(endcap1))
    v_2 = dac.query('channel{:d}:value?'.format(endcap2))
    # write function byte2voltage as method of AD5361
    return v_1, v_2


def set_compensation_electrodes(dac, v_1, v_2):
    comp1 = 5
    comp2 = 4
    byte1 = dac.voltage2byte(comp1, v_1)
    byte2 = dac.voltage2byte(comp2, v_2)
    if byte1 is not None: dac.write('channel{:d}:value {:d}'.format(comp1, byte1))
    if byte2 is not None: dac.write('channel{:d}:value {:d}'.format(comp2, byte2))


def get_compensation_electrodes(dac):
    comp1 = 5
    comp2 = 4
    v_1 = dac.query('channel{:d}:value?'.format(comp1))
    v_2 = dac.query('channel{:d}:value?'.format(comp2))
    # write function byte2voltage as method of AD5361
    return v_1, v_2


def enable_linear_feedback(mdrec, enable):
    mdrec.lock_in.setDouble('/dev3714/auxouts/3/offset', enable * 5)


def enable_paul_trap_feedback(mdrec, enable):
    mdrec.lock_in.setDouble('/dev3714/auxouts/2/offset', enable * 5)


def enable_PLL(mdrec, enable, channel=1):
    mdrec.lock_in.setInt('/dev3714/sigouts/0/enables/{:d}'.format(channel), enable)


def set_amplifier_gain(mdrec, gain, dev='dev3714'):
    """
    Remember to set the DIO mode to Manuale and turn on the Drive on bits 24...31
    Can be done with code:
    daq.setInt('/dev4968/dios/0/mode', 0)
    daq.setInt('/dev4968/dios/0/drive', 0)
    daq.setInt('/dev4968/dios/0/output', 0)
    daq.setInt('/dev4968/dios/0/drive', 8)
    """
    if gain<10:
        mdrec.lock_in.setInt('/{:s}/dios/0/output'.format(dev), 0)
    elif gain==10:
        mdrec.lock_in.setInt('/{:s}/dios/0/output'.format(dev), 0)
    elif gain==20:
        mdrec.lock_in.setInt('/{:s}/dios/0/output'.format(dev), 16777216)
    elif gain==30:
        mdrec.lock_in.setInt('/{:s}/dios/0/output'.format(dev), 33554432)
    elif gain==40:
        mdrec.lock_in.setInt('/{:s}/dios/0/output'.format(dev), 50331648)
    elif gain==50:
        mdrec.lock_in.setInt('/{:s}/dios/0/output'.format(dev), 67108864)
    elif gain==60:
        mdrec.lock_in.setInt('/{:s}/dios/0/output'.format(dev), 83886080)
    elif gain>60:
        mdrec.lock_in.setInt('/{:s}/dios/0/output'.format(dev), 83886080)


def set_feedback_gain(fc, mdrec, gain, sign=-1):
    """
    gain=0 is the set reference, for which RP is at gain 1 and FEMTO is at gain 10.
    All the other gains are obtained by combining FEMTO and RP.
    """
    if gain<=0:
        gain_amp = 10
        gain_rp = sign*np.sqrt(10**(gain/10))
        set_amplifier_gain(mdrec, gain_amp)
        fc.delay_filter0.gain = gain_rp
    elif gain>50:
        gain_amp = 60
        gain_rp = sign*np.sqrt(10**((gain-60)/10))
        set_amplifier_gain(mdrec, gain_amp)
        fc.delay_filter0.gain = gain_rp
    else:
        gain_amp = int(np.ceil(gain/10)*10+10)
        gain_rp = sign*np.sqrt(10**((gain-gain_amp+10)/10))
        set_amplifier_gain(mdrec, gain_amp)
        fc.delay_filter0.gain = gain_rp


class DarkMeasurementsManager(object):

    def __init__(self, mdrec, hf2li, arduino, trigger, fc, open_serial_connection=False,
                 calibration_tone_toggle=None, set_calibration_tone_func=None):
        """
        Class that handles measurements in the Paul trap.
        Note that this class does not handle any settings of the Redpitaya beyond the gain.
        It is the user's responsibility to set that up.
        :param mdrec: instance of MFLI demodulation recorder.
        :param hf2li: instance of HF2LI demodulation recorder.
        :param arduino: instance of high voltage digital to analog converter (hvdac).
            Note that this instance is provided just for the purpose of saving data related to the Paul trap
            parameters (if use_arduino is set to True), and it is not used to manipulate the Paul trap.
        :param trigger: instance of TriggerManager
        :param fc: instance of PaulTrapFeedbackController
        :param open_serial_connection: bool, optional
            If True, the instance connects on its own to the function generators used for the experiment.
            Defaults to False.
        :param calibration_tone_toggle: func, optional
            This must be a function that takes as input one integer (0 or 1) and turns the calibration tone on or off.
            This function is provided by the user because the machine used for the calibration tone changes all the
            time and it is more convenient to do so. If None is provided, it will be assumed that the output channel
            of dev4968 is used, and the turning on the tone means
            self.mdrec.lock_in.setInt('/{:s}/sigouts/0/enables/3'.format('dev4968'), 1).
            Defaults to None.
        :param set_calibration_tone_func: func, optional
            Like for calibration_tone_toggle, this is a function that takes two arguments, the frequency (in Hz) and
            the amplitude (in V) of the calibration tone acting on the particle motion.
            Defaults to None, meaning that the oscillator 1 frequency and amplitude of the dev4968 will be considered.
        """
        self.mdrec = mdrec
        self.hfdrec = hf2li
        self.arduino = arduino
        self.trigger = trigger
        self.fc = fc
        if open_serial_connection:
            self.open_fg_connection()
        if calibration_tone_toggle is None:
            self.calibration_tone_toggle = self.default_calibration_tone_toggle
        else:
            self.calibration_tone_toggle = calibration_tone_toggle
        if set_calibration_tone_func is None:
            self.set_calibration_tone = self.default_set_calibration_tone
        else:
            self.set_calibration_tone = set_calibration_tone

    def default_set_calibration_tone(self, frequency, amplitude):
        """
        Default function for setting frequency and amplitude of the calibration tone.
        :param frequency: float,
            Frequency (in Hz) of the tone.
        :param amplitude: float
            Amplitude (in V) of the tone.
        :return: Does not return anything.
        """
        # self.mdrec.lock_in.setInt('/{:s}/demods/0/oscselect'.format('dev4968'), 0)
        self.mdrec.lock_in.setDouble('/dev4968/oscs/0/freq', frequency)
        self.mdrec.lock_in.setDouble('/{:s}/sigouts/0/amplitudes/0'.format('dev4968'), amplitude)

    def default_calibration_tone_toggle(self, state):
        """
        Default function for toggling calibration tone on and off.
        :param state: int,
            If 1, turns the tone on, if 0 turns it off.
        :return: Does not return anything.
        """
        self.mdrec.lock_in.setInt('/{:s}/sigouts/0/enables/0'.format('dev4968'), state)

    def set_transversal_gain(self, gain):
        """
        Changes the gain of the transversal feedback.
        :param gain: float,
            Gain to be applied.
        :return: Does not return anything.
        """
        self.fc.delay_filter2.gain = gain

    def set_longitudinal_gain(self, gain):
        """
        Changes the gain of the longitudinal feedback.
        :param gain: float,
            Gain to be applied.
        :return: Does not return anything.
        """
        self.fc.delay_filter0.gain = gain

    def open_fg_connection(self, fg_trap=None, fg_meas=None, fg_LO=None, fg_trig=None):
        """
        Opens serial communication with the three function generators.
        :param fg_trap: instance of PeakTech4046 class.
            If None is provided, it connects automatically to it using the default IP.
        :param fg_meas: same as fg_trap.
        :param fg_LO:  same as fg_trap
        :param fg_trig: same as fg_trap
        :return: does not return anything.
        """
        if fg_trap is None:
            self.fg_trap = PeakTech4046('TCPIP0::A-33600-00000::inst0::INSTR')
        else:
            self.fg_trap = fg_trap
        if fg_meas is None:
            self.fg_meas = Agilent33250A(10) #PeakTech4046('peaktech-03')
        else:
            self.fg_meas = fg_meas
        if fg_LO is None:
            self.fg_LO = PeakTech4046('peaktech-02')
        else:
            self.fg_LO = fg_LO
        if fg_trig is None:
            self.fg_trig = PeakTech4046('peaktech-03')
        else:
            self.fg_trig = fg_trig

    def run_dark_reheating_measurements(self, reheating_duration, fc_gain_transversal=None, fc_gain_longitudinal=None,
                                        samp_rate=29.3e3, T=279.620e-3, channels=(0, 9), enables=(1, 1),
                                        trig_delay=-1e-3, num_records=10, fcalib=70e3, ampcalib=0.03,
                                        calibration_tone_state=0, pulse_period=279.620e-3, turn_beam_off=False,
                                        beam_off=1e-3, dev='dev3714', toggle_redpitaya=False):
        """
        Switches off the Paul trap feedback for a time T and runs triggered reheating measurements.
        :param reheating_duration: float,
            Duration (in s) of the interval when the reheating is turned off.
        :param fc_gain_transversal: float, optional
            Gain of the transversal feedback during the intervals when the feedback is turned on.
            If None, the feedback already present on the Redpitaya is kept.
            Defaults to None.
        :param fc_gain_longitudinal: float, optional
            Gain of the longitudinal feedback during the intervals when the feedback is turned on.
            If None, the feedback already present on the Redpitaya is kept.
            Defaults to None.
        :param gains: list of floats,
            List of desired gains.
        :param samp_rate: float, optional
            Sampling rate (in Hz) of measurement. Defaults to 29.3e3.
        :param T: float, optional
            Length of each trajectory (in seconds). Defaults to 279.620e-3.
        :param channels: tuple of int, optional,
            Channels to be acquired. Defaults to (0, 9) (homodyne and aux in2 measurements).
        :param enables: tuple of int, optional
            Which channels are acquired. Defaults to (1, 1) (both are recorded).
        :param trig_delay: float, optional,
            Delay (in seconds) between the triggering event and the beginning of the acquisition. Defaults to -1e-3.
        :param num_records: int, optional,
            Number of acquisitions to be run. Defaults to 100.
        :param fcalib: float, optional
            Frequency (in Hz) of the calibration tone applied during acquisition. Defaults to 70e3.
        :param ampcalib: float, optional
            Amplitude (in V) of the calibration tone. Defaults to 0.03.
        :param calibration_tone_state: int, optional
            If 1, the calibration tone is turned on, if 0 is not. Defaults to 0.
        :param turn_beam_off: bool, optional
            If True, the beam_off TTL signal is used as well during the reheating measurements.
            This signal has two effects: it turns off the measurement beam, and it changes the power of the
            trapping beam (from channel 1 to channel 2 of fg_trap).
            Defaults to False.
        :param beam_off: float, optional
            Ignored if turn_beam_off is False. Duration (in seconds) for which the measurement (trappin) beam is
            turned off (switched to channel 2). Defaults to 1e-3.
        :param dev: str, optional
            Which MFLI should it be used. Defaults to 'dev3714'.
        :param toggle_redpitaya: bool, optional
            If True, the feedback cooling Redpitaya is set to external trigger mode, such that the feedback TTL 
            toggles both the gain of the Redpitaya and the solid state switch. In practice, it makes for a better
            signal isolation. Defaults to False.
        :return: Does not return anything.
        """
        if fc_gain_transversal is not None:
            self.set_transversal_gain(fc_gain_transversal)

        if fc_gain_longitudinal is not None:
            self.set_longitudinal_gain(fc_gain_longitudinal)
        
        if toggle_redpitaya:
            self.fc.trigger_mode = 1
            self.fc.delay_filter1.toggle_delay = 0
            self.fc.delay_filter2.toggle_delay = 0
            self.fc.delay_filter0.toggle_delay = 0
            self.fc.delay_filter1.toggle_time = reheating_duration
            self.fc.delay_filter2.toggle_time = reheating_duration
            self.fc.delay_filter0.toggle_time = reheating_duration

        self.trigger._feedback_off = reheating_duration
        #self.trigger.period = pulse_period
        self.fg_trig.out2_frequency = 1/pulse_period
        #command = 'source2:period {:f}s'.format(pulse_period)
        #self.fg_trig.send_command(command)
        
        if turn_beam_off:
            self.trigger._beam_off = beam_off
        
        if calibration_tone_state:
            self.set_calibration_tone(fcalib, ampcalib)
            self.calibration_tone_toggle(calibration_tone_state)

        try:
            savefolder = os.path.join('..', 'data', 'reheating_in_dark_measurements')
            if not os.path.exists(savefolder):
                print(datetime.datetime.today(), '| Creating savefolder')
                os.makedirs(savefolder)

            config_scope_settings(self.mdrec, dev=dev, samp_rate=samp_rate, T=T, channels=channels,
                                  enables=enables, pwr_two=True, bwlimit=(1, 1))
            time.sleep(0.5)
            config_scope_trigger(self.mdrec, dev=dev, channel=3, slope=1, level=0.5, delay=trig_delay,
                                 reference=0)
            time.sleep(0.5)
            enable_scope_trigger(self.mdrec, dev=dev, enable=1)

            config_scope_module(self.mdrec, mode=1, averages=1,
                                history=0)  # mode=1 time domain, mode=3 fft domain
            self.mdrec.lock_in.sync()

            print(datetime.datetime.today(), '| Setting up cold damping')

            #print(datetime.datetime.today(), '| Turning on linear feedback cooling')
            #enable_paul_trap_feedback(self.mdrec, 1)
            time.sleep(0.5)

            print(datetime.datetime.today(), '| Measuring')
            time_init = time.time()

            self.trigger.feedback_enable = True
            self.trigger.trigger_enable = True
            if turn_beam_off:
                self.trigger.beam_enable = True
            data_time = get_data_scope(self.mdrec, dev, num_records=num_records, verbose=True)
            self.trigger.enable_all(False)

            #print(datetime.datetime.today(), '| Turning off linear feedback cooling')
            #enable_paul_trap_feedback(self.mdrec, 0)  # fc.enable = False
            time.sleep(0.2)

            print(datetime.datetime.today(), '| Switching off trigger on scope.')

            self.trigger.trigger_enable = False
            # trigger.feedback_enable = False
            time.sleep(0.5)
            enable_scope_trigger(self.mdrec, dev=dev, enable=0)
            self.mdrec.lock_in.setInt('/{:s}/scopes/0/enable'.format(dev), 1)

            # Saving data and parameters in dictionary
            dat_tot = {}
            dat_tot['demods'] = data_time
            dat_tot['timestamp'] = time_init
            dat_tot['samp_rate'] = samp_rate
            dat_tot['T'] = T
            dat_tot['reheating_duration'] = reheating_duration
            dat_tot['gain_rp_longitudinal'] = fc_gain_longitudinal
            dat_tot['gain_rp_transversal'] = fc_gain_transversal
            dat_tot['num_records'] = num_records
            dat_tot['acquired_channels'] = channels
            dat_tot['delay'] = self.fc.delay_filter2.delay
            dat_tot['filter_type'] = self.fc.delay_filter2.biquad0.filter_type
            dat_tot['filter_frequency'] = self.fc.delay_filter2.biquad0.frequency
            dat_tot['filter_q'] = self.fc.delay_filter2.biquad0.q_factor
            dat_tot['homodyne_detector_0'] = self.hfdrec.lock_in.getDouble('/dev255/auxins/0/values/0')
            dat_tot['homodyne_detector_1'] = self.hfdrec.lock_in.getDouble('/dev255/auxins/0/values/1')
            dat_tot['trapping_beam_power'] = self.fg_trap.out1_amplitude
            dat_tot['measurement_beam_power'] = self.fg_meas.out_amplitude
            dat_tot['feedback_off_duration'] = self.trigger.feedback_off
            #dat_tot['trap_monitor'] = mdrec.lock_in.getDouble('/dev4968/auxins/0/values/1')
            dat_tot['RF_electrode_pair_1'] = self.mdrec.lock_in.getDouble('/dev4968/auxouts/2/scale')
            dat_tot['RF_electrode_pair_1_offset'] = self.mdrec.lock_in.getDouble('/dev4968/auxouts/2/offset')
            dat_tot['RF_electrode_pair_2'] = self.mdrec.lock_in.getDouble('/dev4968/auxouts/3/scale')
            dat_tot['RF_electrode_pair_2_offset'] = self.mdrec.lock_in.getDouble('/dev4968/auxouts/3/offset')
            #dat_tot['endcap_electrode1'] = self.arduino.endcap_electrode1
            #dat_tot['endcap_electrode2'] = self.arduino.endcap_electrode2
            #dat_tot['compensation_electrode1'] = self.arduino.compensation_electrode1
            #dat_tot['compensation_electrode2'] = self.arduino.compensation_electrode2
            dat_tot['freq_cal'] = fcalib
            dat_tot['ampl_cal'] = ampcalib
            dat_tot['turn_beam_off'] = turn_beam_off
            dat_tot['fg_trap out1_amplitude'] = self.fg_trap.out1_amplitude
            dat_tot['fg_trap out2_amplitude'] = self.fg_trap.out2_amplitude
            dat_tot['fg_trap out1'] = self.fg_trap.out1
            dat_tot['fg_trap out2'] = self.fg_trap.out2
            dat_tot['beam_off'] = beam_off

            print('---------------------------------------------------------------\n')
            print(datetime.datetime.today(), '| Saving...')
            np.save(os.path.join(savefolder,
                                 time.strftime('%Y%m%d_%Hh%Mm%Ss', time.localtime(time_init)) + '.npy'),
                    dat_tot)
            print(datetime.datetime.today(), '| Done.')
            del dat_tot, data_time

            print(datetime.datetime.today(), '| Done for good.')

        except KeyboardInterrupt:  # change 5)
            print('Protocol interrupted, turning off toggles.')
            self.trigger.enable_all(False)
            enable_scope_trigger(self.mdrec, dev=dev, enable=0)
            self.mdrec.lock_in.setInt('/{:s}/scopes/0/enable'.format(dev), 1)

        if toggle_redpitaya:
            self.fc.trigger_mode = 0

    def run_FBCO_measurements(self, gains_transversal, gains_longitudinal=None, samp_rate=29.3e3, T=279.620e-3,
                              channels=(0, 9), enables=(1, 1), trig_delay=0, num_records=100, fcalib=70e3,
                              ampcalib=0.03, calibration_tone_state=0):
        """
        Runs measurements of variable gain.
        Note that during the acquisition the feedback is never turned off, simply switched from one value to another.
        :param gains_transversal: list of floats,
            List of desired gains along the transversal axes.
        :param gains_longitudinal: float or list of floats, optional
            It should either be one float number or a list of floats with the same length of gains_transversal.
            If None, the previous value of the longitudinal gain is kept throughout the routine.
        :param samp_rate: float, optional
            Sampling rate (in Hz) of measurement. Defaults to 29.3e3.
        :param T: float, optional
            Length of each trajectory (in seconds). Defaults to 279.620e-3.
        :param channels: tuple of int, optional,
            Channels to be acquired. Defaults to (0, 9) (homodyne and aux in2 measurements).
        :param enables: tuple of int, optional
            Which channels are acquired. Defaults to (1, 1) (both are recorded).
        :param trig_delay: float, optional,
            Delay (in seconds) between the triggering event and the beginning of the acquisition. Defaults to 0.
        :param num_records: int, optional,
            Number of acquisitions to be run. Defaults to 100.
        :param fcalib: float, optional
            Frequency (in Hz) of the calibration tone applied during acquisition. Defaults to 70e3.
        :param ampcalib: float, optional
            Amplitude (in V) of the calibration tone. Defaults to 0.03.
        :param calibration_tone_state: int, optional
            If 1, the calibration tone is turned on, if 0 is not. Defaults to 0.
        :return: Does not return anything.
        """

        if type(gains_longitudinal) is list:
            if len(gains_longitudinal) != len(gains_transversal):
                raise Exception('If gains_longitudinal is given as list, its length must match the one of '
                                'gains_transversal!')

        self.trigger.feedback_off = 2
        #self.trigger.period = 3

        self.fg_trig.out2_frequency = 1/3

        self.set_calibration_tone(fcalib, ampcalib)
        self.calibration_tone_toggle(calibration_tone_state)

        for idx, gain in enumerate(gains_transversal):
            print('\n**********************************************************')
            print('Running gain ' + str(gain))
            print('**********************************************************\n')
            savefolder = os.path.join('..', 'data', 'feedback_in_dark_measurements')
            if not os.path.exists(savefolder):
                print(datetime.datetime.today(), '| Creating savefolder')
                os.makedirs(savefolder)

            config_scope_settings(self.mdrec, dev='dev3714', samp_rate=samp_rate, T=T, channels=channels,
                                  enables=enables, pwr_two=True, bwlimit=(1, 1))
            time.sleep(0.5)
            config_scope_trigger(self.mdrec, dev='dev3714', channel=3, slope=1, level=0.5, delay=trig_delay,
                                 reference=0)
            time.sleep(0.5)
            enable_scope_trigger(self.mdrec, dev='dev3714', enable=1)

            config_scope_module(self.mdrec, mode=1, averages=1,
                                history=0)  # mode=1 time domain, mode=3 fft domain
            self.mdrec.lock_in.sync()

            print(datetime.datetime.today(), '| Setting up cold damping')

            self.set_transversal_gain(gain)
            if gains_longitudinal is not None:
                if type(gains_longitudinal) is list:
                    self.set_longitudinal_gain(gains_longitudinal[idx])
                else:
                    self.set_longitudinal_gain(gains_longitudinal)

            #print(datetime.datetime.today(), '| Turning on linear feedback cooling')
            #enable_paul_trap_feedback(self.mdrec, 1)
            time.sleep(0.5)

            print(datetime.datetime.today(), '| Measuring')
            time_init = time.time()

            #self.trigger.feedback_enable = True
            self.trigger.trigger_enable = True
            data_time = get_data_scope(self.mdrec, 'dev3714', num_records=num_records, verbose=True)
            self.trigger.enable_all(False)

            #print(datetime.datetime.today(), '| Turning off linear feedback cooling')
            #enable_paul_trap_feedback(self.mdrec, 0)  # fc.enable = False
            time.sleep(0.2)

            print(datetime.datetime.today(), '| Switching off trigger on scope.')

            self.trigger.trigger_enable = False
            # trigger.feedback_enable = False
            time.sleep(0.5)
            enable_scope_trigger(self.mdrec, dev='dev3714', enable=0)
            self.mdrec.lock_in.setInt('/dev3714/scopes/0/enable', 1)

            # Saving data and parameters in dictionary
            dat_tot = {}
            dat_tot['demods'] = data_time
            dat_tot['timestamp'] = time_init
            dat_tot['samp_rate'] = samp_rate
            dat_tot['T'] = T
            dat_tot['num_records'] = num_records
            dat_tot['acquired_channels'] = channels
            dat_tot['gain_rp'] = gain
            dat_tot['delay'] = self.fc.delay_filter2.delay
            dat_tot['filter_type'] = self.fc.delay_filter2.biquad0.filter_type
            dat_tot['filter_frequency'] = self.fc.delay_filter2.biquad0.frequency
            dat_tot['filter_q'] = self.fc.delay_filter2.biquad0.q_factor
            dat_tot['homodyne_detector_0'] = self.hfdrec.lock_in.getDouble('/dev255/auxins/0/values/0')
            dat_tot['homodyne_detector_1'] = self.hfdrec.lock_in.getDouble('/dev255/auxins/0/values/1')
            dat_tot['trapping_beam_power'] = self.fg_trap.out1_amplitude
            dat_tot['measurement_beam_power'] = self.fg_meas.out_amplitude
            #dat_tot['trap_monitor'] = mdrec.lock_in.getDouble('/dev4968/auxins/0/values/1')
            dat_tot['RF_electrode_pair_1'] = self.mdrec.lock_in.getDouble('/dev4968/auxouts/2/scale')
            dat_tot['RF_electrode_pair_1_offset'] = self.mdrec.lock_in.getDouble('/dev4968/auxouts/2/offset')
            dat_tot['RF_electrode_pair_2'] = self.mdrec.lock_in.getDouble('/dev4968/auxouts/3/scale')
            dat_tot['RF_electrode_pair_2_offset'] = self.mdrec.lock_in.getDouble('/dev4968/auxouts/3/offset')
            dat_tot['endcap_electrode1'] = self.arduino.endcap_electrode1
            dat_tot['endcap_electrode2'] = self.arduino.endcap_electrode2
            dat_tot['compensation_electrode1'] = self.arduino.compensation_electrode1
            dat_tot['compensation_electrode2'] = self.arduino.compensation_electrode2
            dat_tot['freq_cal'] = fcalib
            dat_tot['ampl_cal'] = ampcalib

            print('---------------------------------------------------------------\n')
            print(datetime.datetime.today(), '| Saving...')
            np.save(os.path.join(savefolder,
                                 time.strftime('%Y%m%d_%Hh%Mm%Ss', time.localtime(time_init)) + '.npy'),
                    dat_tot)
            print(datetime.datetime.today(), '| Done.')
            del dat_tot, data_time
        print(datetime.datetime.today(), '| Done for good.')


class FBCOManager(object):

    def __init__(self, mdrec, hf2li, arduino, trigger, fc, open_serial_connection=False, use_arduino=True,
                 is_paul_trap_running=True, calibration_tone_toggle=None, set_calibration_tone=None,
                 set_fc_gain=None, fc_sign=-1):
        """
        Class that takes care of the FBCO (feedback cooling) routines we use.
        :param mdrec: instance of MFLI demodulation recorder.
        :param hf2li: instance of HF2LI demodulation recorder.
        :param arduino: instance of high voltage digital to analog converter (hvdac).
            Note that this instance is provided just for the purpose of saving data related to the Paul trap
            parameters (if use_arduino is set to True), and it is not used to manipulate the Paul trap.
        :param trigger: instance of TriggerManager
        :param fc: instance of PaulTrapFeedbackController
        :param open_serial_connection: bool, optional
            If True, the instance connects on its own to the function generators used for the experiment.
            Defaults to False.
        :param use_arduino: bool, optional
            If True, after the measurement routine it saves the DC voltages applied by the high voltage DAC.
            Defaults to True.
        :param is_paul_trap_running: bool, optional
            For the moment, if True it saves the RF voltages and offsets. In future, should we need to adjust the
            feedback cooling parameters depending on whether there is a Paul trap turned on, we can use this
            attribute to discriminate between different cases.
            Defaults to True.
        :param calibration_tone_toggle: func, optional
            This must be a function that takes as input one integer (0 or 1) and turns the calibration tone on or off.
            This function is provided by the user because the machine used for the calibration tone changes all the
            time and it is more convenient to do so. If None is provided, it will be assumed that the output channel
            of dev4968 is used, and the turning on the tone means
            self.mdrec.lock_in.setInt('/{:s}/sigouts/0/enables/3'.format('dev4968'), 1).
            Defaults to None.
        :param set_calibration_tone: func, optional
            Like for calibration_tone_toggle, this is a function that takes two arguments, the frequency (in Hz) and
            the amplitude (in V) of the calibration tone acting on the particle motion.
            Defaults to None, meaning that the oscillator 1 frequency and amplitude of the dev4968 will be considered.
        :param set_fc_gain: func, optional
            Like for calibration_tone_toggle, this is a function that sets the gain of the feedback cooling controller.
            If None, self.default_set_fc_gain is used. Defaults to None.
        :param fc_sign: int, optional
            Sign of the feedback gain. For positive particles, this must be set to -1.
            Defaults to -1.
        """
        self.mdrec = mdrec
        self.hfdrec = hf2li
        self.arduino = arduino
        self.trigger = trigger
        self.fc = fc
        self.fc_sign = fc_sign
        if open_serial_connection:
            self.open_fg_connection()
        self.use_arduino = use_arduino
        self.is_paul_trap_running = is_paul_trap_running
        if calibration_tone_toggle is None:
            self.calibration_tone_toggle = self.default_calibration_tone_toggle
        else:
            self.calibration_tone_toggle = calibration_tone_toggle
        if set_calibration_tone is None:
            self.set_calibration_tone = self.default_set_calibration_tone
        else:
            self.set_calibration_tone = set_calibration_tone
        if set_fc_gain is None:
            self.set_fc_gain = self.default_set_fc_gain
        else:
            self.set_fc_gain = set_fc_gain

    def default_set_fc_gain(self, gain):
        """
        Default function for setting the gain of the Redpitaya that performs feedback cooling.
        :param gain: float,
            Gain (in dB) of the fedback cooling.
        :return: Does not return anything.
        """
        set_feedback_gain(self.fc, self.mdrec, gain, sign=self.fc_sign)

    def default_set_calibration_tone(self, frequency, amplitude):
        """
        Default function for setting frequency and amplitude of the calibration tone.
        :param frequency: float,
            Frequency (in Hz) of the tone.
        :param amplitude: float
            Amplitude (in V) of the tone.
        :return: Does not return anything.
        """
        # self.mdrec.lock_in.setInt('/{:s}/demods/0/oscselect'.format('dev4968'), 0)
        self.mdrec.lock_in.setDouble('/dev4968/oscs/0/freq', frequency)
        self.mdrec.lock_in.setDouble('/{:s}/sigouts/0/amplitudes/0'.format('dev4968'), amplitude)

    def default_calibration_tone_toggle(self, state):
        """
        Default function for toggling calibration tone on and off.
        :param state: int,
            If 1, turns the tone on, if 0 turns it off.
        :return: Does not return anything.
        """
        self.mdrec.lock_in.setInt('/{:s}/sigouts/0/enables/0'.format('dev4968'), state)

    def open_fg_connection(self, fg_trap=None, fg_meas=None, fg_LO=None, fg_trig=None):
        """
        Opens serial communication with the three function generators.
        :param fg_trap: instance of PeakTech4046 class.
            If None is provided, it connects automatically to it using the default IP.
        :param fg_meas: same as fg_trap.
        :param fg_LO:  same as fg_trap
        :param fg_trig: same as fg_trap
        :return: does not return anything.
        """
        if fg_trap is None:
            self.fg_trap = PeakTech4046('TCPIP0::A-33600-00000::inst0::INSTR')
        else:
            self.fg_trap = fg_trap
        if fg_meas is None:
            self.fg_meas = Agilent33250A(10) #PeakTech4046('peaktech-03')
        else:
            self.fg_meas = fg_meas
        if fg_LO is None:
            self.fg_LO = PeakTech4046('peaktech-02')
        else:
            self.fg_LO = fg_LO
        if fg_trig is None:
            self.fg_trig = PeakTech4046('peaktech-03')
        else:
            self.fg_trig = fg_trig

    def run_acquisition(self, fc_gains, LO_freqs=[default_detuning, default_detuning2], samp_rate=3.75e6, T=139.810e-3,
                        channels=(0, 1), enables=(1, 1), trig_delay=0, num_records=100, is_z_PLL_feedback=False,
                        fcalib=70e3, ampcalib=0.03, apply_lock_reset=True):
        """
        Function that takes care of feedback cooling measurement.
        :param fc_gains: list of floats,
            Gains (in dB) to be executed.
        :param LO_freqs: list of floats, optional
            Frequencies to be set to the function generator that controls the heterodyne signal.
            Defaults to [80e6 + 980e3, 80e6 - 980e3].
        :param samp_rate: float, optional
            Sampling rate (in Hz) of measurement. Defaults to 3.75e6.
        :param T: float, optional
            Length of each trajectory (in seconds). Defaults to 139.81e-3.
        :param channels: tuple of int, optional,
            Channels to be acquired. Defaults to (0, 1) (homodyne and heterodyne measurements).
        :param enables: tuple of int, optional
            Which channels are acquired. Defaults to (1, 1) (both are recorded).
        :param trig_delay: float, optional,
            Delay (in seconds) between the triggering event and the beginning of the acquisition. Defaults to 0.
        :param num_records: int, optional,
            Number of acquisitions to be run. Defaults to 100.
        :param is_z_PLL_feedback: bool, optional
            If True, the PLL on the Z channel is left on during the acquisition.
            Defaults to False.
        :param fcalib: float, optional
            Frequency (in Hz) of the calibration tone applied during acquisition. Defaults to 70e3.
        :param ampcalib: float, optional
            Amplitude (in V) of the calibration tone. Defaults to 0.03.
        :param apply_lock_reset: bool, optional
            If True, resets the PID loop of the homodyne control before beginning acquisition.
            Defaults to True.
        :return: Does not return anything.
        """
        print('Turn on calibration tone.')
        self.set_calibration_tone(fcalib, ampcalib)
        self.calibration_tone_toggle(1)

        self.trigger._feedback_off = 2
        #self.trigger._period = 3
        self.fg_trig.out2_frequency = 17#1/3

        try:
            for gain in fc_gains:
                # fc.verbose = False # UPDATE
                print('\n**********************************************************')
                print('Running gain ' + str(gain))
                print('**********************************************************\n')                
                for omega_LO in LO_freqs:
                    successful = False
                    while not successful:
                        print('\nRunning measurement with heterodyne LO at {:.3f}MHz'.format(omega_LO / 1e6))
                        savefolder = os.path.join('..', 'data', 'GSC_LO_{:.3f}MHz'.format(omega_LO / 1e6))
                        if not os.path.exists(savefolder):
                            print(datetime.datetime.today(), '| Creating savefolder')
                            os.makedirs(savefolder)
                        self.fg_LO.out2_frequency = omega_LO  # setting the heterodyne LO frequency

                        config_scope_settings(self.mdrec, dev='dev4968', samp_rate=samp_rate, T=T, channels=channels,
                                              enables=enables, pwr_two=True, bwlimit=(1, 1))
                        time.sleep(0.5)
                        config_scope_trigger(self.mdrec, dev='dev4968', channel=3, slope=1, level=0.5, delay=trig_delay,
                                             reference=0)
                        time.sleep(0.5)
                        self.trigger.trigger_enable = True
                        # trigger.feedback_enable = True
                        enable_scope_trigger(self.mdrec, dev='dev4968', enable=1)

                        config_scope_module(self.mdrec, mode=1, averages=1,
                                            history=0)  # mode=1 time domain, mode=3 fft domain
                        self.mdrec.lock_in.sync()

                        # Reset homodyne lock
                        if apply_lock_reset:
                            print(datetime.datetime.today(), '| Resetting homodyne PID')
                            self.mdrec.lock_in.setInt('/%s/pids/%i/enable' % ('dev3714', 0), 0)
                            pi_output_aux_channel = self.mdrec.lock_in.getInt('/%s/pids/%i/outputchannel' % ('dev3714', 0))
                            self.mdrec.lock_in.setDouble('/%s/auxouts/%i/offset' % ('dev3714', pi_output_aux_channel), 4)
                            time.sleep(0.3)
                            self.mdrec.lock_in.setInt('/%s/pids/%i/enable' % ('dev3714', 0), 1)
                            time.sleep(0.3)

                        print(datetime.datetime.today(), '| Setting up cold damping')
                        self.set_fc_gain(gain)

                        print(datetime.datetime.today(), '| Turning on linear feedback cooling')
                        enable_linear_feedback(self.mdrec, 1)
                        time.sleep(0.5)

                        if not is_z_PLL_feedback:
                            print(datetime.datetime.today(), '| Turning off PLL cooling')
                            enable_PLL(self.mdrec, 0)

                        print(datetime.datetime.today(), '| Measuring')
                        time_init = time.time()
                        data_time = get_data_scope(self.mdrec, 'dev4968', num_records=num_records, verbose=True)

                        was_feedback_on = round(self.mdrec.lock_in.getDouble('/dev3714/auxouts/3/offset'))

                        print(datetime.datetime.today(), '| Turning off linear feedback cooling')
                        enable_linear_feedback(self.mdrec, 0)  # fc.enable = False
                        time.sleep(0.2)
                        if not is_z_PLL_feedback:
                            print(datetime.datetime.today(), '| Turning on PLL cooling')
                            enable_PLL(self.mdrec, 1)  # fc.PLL_enable = True
                        time.sleep(1)

                        print(datetime.datetime.today(), '| Switching off trigger on scope.')

                        self.trigger.trigger_enable = False
                        # trigger.feedback_enable = False
                        time.sleep(0.5)
                        enable_scope_trigger(self.mdrec, dev='dev4968', enable=0)
                        self.mdrec.lock_in.setInt('/dev4968/scopes/0/enable', 1)

                        # Saving data and parameters in dictionary
                        dat_tot = {}
                        dat_tot['demods'] = data_time
                        dat_tot['timestamp'] = time_init
                        dat_tot['is_z_PLL_feedback'] = is_z_PLL_feedback
                        dat_tot['samp_rate'] = samp_rate
                        dat_tot['T'] = T
                        dat_tot['num_records'] = num_records
                        dat_tot['acquired_channels'] = channels
                        dat_tot['freq_cal'] = fcalib
                        dat_tot['ampl_cal'] = ampcalib
                        dat_tot['cd_freq_x'] = self.fc.delay_filter0.biquad1.frequency
                        dat_tot['cd_Qx'] = self.fc.delay_filter0.biquad1.q_factor
                        dat_tot['cd_freq_y'] = self.fc.delay_filter0.biquad2.frequency
                        dat_tot['cd_Qy'] = self.fc.delay_filter0.biquad2.q_factor
                        dat_tot['gain_rp'] = gain
                        dat_tot['sign_cd'] = self.fc_sign  # dat_tot['sign_cd'] = fc.sign
                        dat_tot['delay'] = self.fc.delay_filter0.delay
                        dat_tot['omega_LO'] = omega_LO
                        dat_tot['homodyne_detector_0'] = self.hfdrec.lock_in.getDouble('/dev255/auxins/0/values/0')
                        dat_tot['homodyne_detector_1'] = self.hfdrec.lock_in.getDouble('/dev255/auxins/0/values/1')
                        #dat_tot['trap_monitor'] = mdrec.lock_in.getDouble('/dev4968/auxins/0/values/1')
                        if self.is_paul_trap_running:
                            dat_tot['RF_electrode_pair_1'] = self.mdrec.lock_in.getDouble('/dev4968/auxouts/2/scale')
                            dat_tot['RF_electrode_pair_1_offset'] = self.mdrec.lock_in.getDouble('/dev4968/auxouts/2/offset')
                            dat_tot['RF_electrode_pair_2'] = self.mdrec.lock_in.getDouble('/dev4968/auxouts/3/scale')
                            dat_tot['RF_electrode_pair_2_offset'] = self.mdrec.lock_in.getDouble('/dev4968/auxouts/3/offset')
                        if self.use_arduino:
                            dat_tot['endcap_electrode1'] = self.arduino.endcap_electrode1
                            dat_tot['endcap_electrode2'] = self.arduino.endcap_electrode2
                            dat_tot['compensation_electrode1'] = self.arduino.compensation_electrode1
                            dat_tot['compensation_electrode2'] = self.arduino.compensation_electrode2

                        print('---------------------------------------------------------------\n')
                        print(datetime.datetime.today(), '| Saving...')
                        np.save(os.path.join(savefolder,
                                             time.strftime('%Y%m%d_%Hh%Mm%Ss', time.localtime(time_init)) + '.npy'),
                                dat_tot)
                        print(datetime.datetime.today(), '| Done.')
                        del dat_tot, data_time

                        if was_feedback_on == 0:
                            print(datetime.datetime.today(),
                                  '| Feedback was switched off. Repeat the measurement at this gain.')
                            successful = False
                        elif was_feedback_on == 5:
                            print(datetime.datetime.today(), '| Measurement successful! Go ahead.')
                            successful = True

            print(datetime.datetime.today(), '| Turn off calibration tone.')
            self.calibration_tone_toggle(0)
            print(datetime.datetime.today(), '| Done for good.')

        except KeyboardInterrupt:
            print(datetime.datetime.today(),
                  '| Measurement interrupted. Turning off cold damping, calibration tone, and TriggerMaster DIO outputs.')
            self.trigger.enable_all(False)
            enable_PLL(self.mdrec, 1)  # fc.PLL_enable = True
            enable_linear_feedback(self.mdrec, 0)  # fc.enable = False

            self.calibration_tone_toggle(0)
            enable_scope_trigger(self.mdrec, dev='dev4968', enable=0)
            print(datetime.datetime.today(), '| Done.')


class MSQUManager(object):

    def __init__(self, mdrec, hf2li, arduino, trigger, fc, SFC_offset=0, trigger_tweezer=None, limit_SFC=True, endcap_voltage=20,
                 apply_endcap_electrodes=False, open_serial_connection=False, use_arduino=True,
                 is_paul_trap_running=True, set_fc_gain=None, fc_sign=-1):
        """
        Class that takes care of all MSQU routines we use.
        :param mdrec: instance of MFLI demodulation recorder.
        :param hf2li: instance of HF2LI demodulation recorder.
        :param arduino: instance of high voltage digital to analog converter (hvdac)
        :param trigger: instance of TriggerManager
        :param fc: instance of PaulTrapFeedbackController
        :param SFC_offset: float, optional
            Offset value to be applied to endcap electrodes. Defaults to 0.
        :param limit_SFC: bool, optional
            If True, prevent the user from applying more than 100V as stray field compensation.
            Defaults to True.
        :param endcap_voltage: float, optional,
            Voltage applied on endcap electrodes for the Paul trap. Defaults to 20.
        :param apply_endcap_electrodes: bool, optional
            If True, it applies the endcap electrodes. If False it does not do anything.
            Defaults to False.
        :param open_serial_connection: bool, optional
            If True, the instance connects on its own to the function generators used for the experiment.
            Defaults to False.
        :param use_arduino: bool, optional
            If True, after the measurement routine it saves the DC voltages applied by the high voltage DAC.
            Defaults to True.
        :param is_paul_trap_running: bool, optional
            For the moment, if True it saves the RF voltages and offsets. In future, should we need to adjust the
            feedback cooling parameters depending on whether there is a Paul trap turned on, we can use this
            attribute to discriminate between different cases.
            Defaults to True.
        :param set_fc_gain: func, optional
            This is a function that sets the gain of the feedback cooling controller.
            If None, default_set_fc_gain is used.
        :param fc_sign: int, optional
            Sign of the feedback gain. For positive particles, this must be set to -1.
            Defaults to -1.
        """
        self.mdrec = mdrec
        self.hfdrec = hf2li
        self.arduino = arduino
        self.trigger = trigger
        self.fc = fc
        self.fg_meas = None
        self.fg_LO = None
        self.fg_trap = None
        self.init_freq = None
        self.trigger_tweezer = trigger_tweezer
        self.limit_SFC = limit_SFC
        self._SFC_offset = SFC_offset
        self._endcap_voltage = endcap_voltage
        if apply_endcap_electrodes:
            set_endcap_electrodes(self.arduino, self.endcap_voltage + self.SFC_offset / 2,
                                  self.endcap_voltage - self.SFC_offset / 2)
        if open_serial_connection:
            self.open_fg_connection()
        self.use_arduino = use_arduino
        self.is_paul_trap_running = is_paul_trap_running
        if set_fc_gain is None:
            self.set_fc_gain = self.default_set_fc_gain
        else:
            self.set_fc_gain = set_fc_gain
        self.fc_sign = fc_sign

    def default_set_fc_gain(self, gain):
        """
        Default function for setting the gain of the Redpitaya that performs feedback cooling.
        :param gain: float,
            Gain (in dB) of the fedback cooling.
        :return: Does not return anything.
        """
        set_feedback_gain(self.fc, self.mdrec, gain, sign=self.fc_sign)

    def open_fg_connection(self, fg_trap=None, fg_meas=None, fg_LO=None, fg_trig=None):
        """
        Opens serial communication with the three function generators.
        :param fg_trap: instance of PeakTech4046 class.
            If None is provided, it connects automatically to it using the default IP.
        :param fg_meas: same as fg_trap.
        :param fg_LO:  same as fg_trap
        :param fg_trig: same as fg_trap
        :return: does not return anything.
        """
        if fg_trap is None:
            self.fg_trap = PeakTech4046('TCPIP0::A-33600-00000::inst0::INSTR')
        else:
            self.fg_trap = fg_trap
        if fg_meas is None:
            self.fg_meas = Agilent33250A(10) #PeakTech4046('peaktech-03')
        else:
            self.fg_meas = fg_meas
        if fg_LO is None:
            self.fg_LO = PeakTech4046('peaktech-02')
        else:
            self.fg_LO = fg_LO
        if fg_trig is None:
            self.fg_trig = PeakTech4046('peaktech-03')
        else:
            self.fg_trig = fg_trig

    def get_Z_frequency(self, T=1, dev='dev4968', samp_rate=3.75e6, inputselect=(0, 8), inputenable=(1, 0),
                        num_averages=4):
        """
        Caliobration that automatically computes the Z frequency.
        :param T: float, optional
            Length of trajectory used to estimate the resonance frequency.
            Defaults to 1.
        :param dev: str, optional
            Device used to take the measurement.
            Defaults to 'dev4968'.
        :param samp_rate: float, optional
            Sampling rate of the acquired trace in Hz. Defaults to 3.75e6.
        :param inputselect: tuple, optional
            Signals to be detected on the scope. Defaults to (0, 8), which are signal input and aux1.
        :param inputenable: tuple, optional,
            Signals enabled during the acquisition. Defaults to (1, 0), only the input signal is detected.
        :param num_averages: int, optional
            Number of averages used to estimate the resonance frequency. Defaults to 4.
        :return: does not return anything.
        """
        mode = 3
        prev_length = self.mdrec.lock_in.getDouble('/dev4968/scopes/0/length')
        config_scope_module(self.mdrec, mode=mode, averages=num_averages, history=0)
        self.mdrec.lock_in.sync()
        config_scope_settings(self.mdrec, dev=dev, samp_rate=samp_rate, T=T, channels=inputselect,
                              enables=inputenable, pwr_two=True, bwlimit=(1, 1))
        data_psd = get_data_scope(self.mdrec, dev=dev, num_records=num_averages, verbose=False)
        self.mdrec.lock_in.setInt('/{:s}/scopes/0/enable'.format(dev), 1)

        N = data_psd['/{:s}/scopes/0/wave'.format(dev)][-1][0]['totalsamples']
        df = 1 / (2 * N * data_psd['/{:s}/scopes/0/wave'.format(dev)][-1][0]['dt'])
        freq = np.arange(0, N * df, df)
        psd = data_psd['/{:s}/scopes/0/wave'.format(dev)][-1][0]['wave'][0]
        sel = (freq > 50e3) * (freq < 70e3)
        ind_peak = np.argmax(psd[sel])
        self.mdrec.lock_in.setDouble('/dev4968/scopes/0/length', prev_length)
        self.init_freq = freq[sel][ind_peak]

    @property
    def SFC_offset(self):
        return self._SFC_offset

    @SFC_offset.setter
    def SFC_offset(self, value):
        if self.endcap_voltage is None:
            raise Exception('Endcap voltage must be provided')
        else:
            if self.limit_SFC:
                if np.abs(value) > 68:
                    raise Exception('Value of stray field offset exceeding either the endcap electrodes or'
                                    'the maximum value of 100V.')
            #set_endcap_electrodes(self.arduino, self.endcap_voltage + value/2, self.endcap_voltage - value/2)
            self._SFC_offset = value

    @property
    def endcap_voltage(self):
        return self._endcap_voltage

    @endcap_voltage.setter
    def endcap_voltage(self, new_value):
        if self.limit_SFC:
            if new_value > 100:
                raise Exception('Maximum endcap voltage allowed is 100V.')
        #set_endcap_electrodes(self.arduino, new_value + self.SFC_offset/2, new_value - self.SFC_offset/2)
        self._endcap_voltage = new_value

    def reset_homodyne_lock(self):
        self.mdrec.lock_in.setInt('/%s/pids/%i/enable' % ('dev3714', 0), 0)
        pi_output_aux_channel = self.mdrec.lock_in.getInt('/%s/pids/%i/outputchannel' % ('dev3714', 0))
        self.mdrec.lock_in.setDouble('/%s/auxouts/%i/offset' % ('dev3714', pi_output_aux_channel), 4)
        time.sleep(0.3)
        self.mdrec.lock_in.setInt('/%s/pids/%i/enable' % ('dev3714', 0), 1)
        time.sleep(1)

    def PLL_enable_disable(self):
        self.mdrec.lock_in.setInt('/dev3714/pids/1/enable', 0)
        self.mdrec.lock_in.setInt('/dev3714/pids/2/enable', 0)
        self.mdrec.lock_in.setInt('/dev3714/pids/3/enable', 0)
        self.mdrec.lock_in.setInt('/dev3714/pids/1/enable', 1)
        self.mdrec.lock_in.setInt('/dev3714/pids/2/enable', 1)
        self.mdrec.lock_in.setInt('/dev3714/pids/3/enable', 1)

    def analyse_stray_field_compensation(self, toggling_path=os.path.join('..', 'data', 'MSQU_toggling_frequency_SFC'),
                                         jdf=0, jfn=-1, bw_filt=10e3, additional_str=''):
        """
        Given a specific run of the MSQU with stray field option, it calculates the filtered average value.
        :param toggling_path: str, optional
            Path to the saved data. Defaults to os.path.join('..', 'data', 'MSQU_toggling_frequency_SFC').
        :param jdf: int, optional
            Index corresponding to the folder that contains the data of interest. Defaults to 0 (highest ratio).
        :param jfn: int, optional
            Index corresponding to the filename that contains the data of interest. Defaults to -1 (most recent
            measurement).
        :param bw_filt: float, optional
            Bandwidth of the bandpass filter that is applied to each trace.
            Defaults to 10e3.
        :param additional_str: str, optional
            Pedix that is used to distinguish different type of measurements. Defaults to '' (nothing).
        :return: Returns the value of the stray field compensation (along Z), and of the computed expected values.
            The Z one is measured in mV, whereas the transversal ones are measured in uV.
        """

        toggling_path += additional_str
        datafolders = np.sort([os.path.join(toggling_path, ff) for ff in os.listdir(toggling_path) if ff[0] != '.'])
        filenames = [np.sort(os.listdir(datafolders[i])) for i in range(len(datafolders))]
        datafolder = datafolders[jdf]
        filename = filenames[jdf][jfn]
        print(os.path.join(datafolder, filename))
        dat = np.load(os.path.join(datafolder, filename), allow_pickle=True).item()

        feedback_off = dat['feedback_off_duration']
        tweezer_off = dat['tweezer_off_duration']
        hf2li_offset = dat['electrodes_particle_offset']
        freq_x = dat['cd_freq_x']
        freq_y = dat['cd_freq_y']
        N_rep = len(dat['demods']['/dev4968/scopes/0/wave']) - 1
        if self.use_arduino:
            compensation_voltage1 = dat['compensation_electrode1']
            compensation_voltage2 = dat['compensation_electrode2']

        ihom = []
        for jr in range(N_rep):
            dt = dat['demods']['/dev4968/scopes/0/wave'][jr + 1][0]['dt']
            N = dat['demods']['/dev4968/scopes/0/wave'][jr + 1][0]['totalsamples']
            ihom.append(dat['demods']['/dev4968/scopes/0/wave'][jr + 1][0]['wave'][0])
        ihom = np.array(ihom)
        t = np.arange(0, N * dt, dt)

        # Indices to trim the time traces only to the interesting chunk
        idx_ti = find_ind(t, 4.001e-3 + tweezer_off - 0e-3)
        idx_tf = find_ind(t, 4.001e-3 + tweezer_off + feedback_off + 1.5e-3)

        t_trim = t[idx_ti:idx_tf] - t[idx_ti]
        ihom_trim = np.zeros((N_rep, idx_tf - idx_ti))
        ihom_trim_filt = np.zeros((N_rep, idx_tf - idx_ti))
        ihom_trim_filt_x = np.zeros((N_rep, idx_tf - idx_ti))
        ihom_trim_filt_y = np.zeros((N_rep, idx_tf - idx_ti))

        freq_z = dat['freq_z']
        print('Resonance frequency is {:.3f}kHz'.format(freq_z / 1e3))
        # Parameters to filter the time traces and to perform low-pass filtering demodulation
        f3db_z_low = (freq_z - bw_filt / 2) * 2 * dt
        f3db_z_high = (freq_z + bw_filt / 2) * 2 * dt
        b_z, a_z = spsig.butter(2, [f3db_z_low, f3db_z_high], btype='bandpass')

        f3db_x_low = (freq_x - bw_filt / 2) * 2 * dt
        f3db_x_high = (freq_x + bw_filt / 2) * 2 * dt
        b_x, a_x = spsig.butter(2, [f3db_x_low, f3db_x_high], btype='bandpass')

        f3db_y_low = (freq_y - bw_filt / 2) * 2 * dt
        f3db_y_high = (freq_y + bw_filt / 2) * 2 * dt
        b_y, a_y = spsig.butter(2, [f3db_y_low, f3db_y_high], btype='bandpass')

        for jj in range(N_rep):
            print('\r {:d}/{:d}'.format(jj + 1, N_rep), end='')
            # Trim
            ihom_trim[jj] = ihom[jj, idx_ti:idx_tf]
            # Bandpass filter
            ihom_trim_filt[jj] = spsig.lfilter(b_z, a_z, ihom_trim[jj][::-1])[::-1]
            ihom_trim_filt_x[jj] = spsig.lfilter(b_x, a_x, ihom_trim[jj][::-1])[::-1]
            ihom_trim_filt_y[jj] = spsig.lfilter(b_y, a_y, ihom_trim[jj][::-1])[::-1]

        ihom_trim_mean = np.mean(ihom_trim, axis=0)
        ihom_trim_filt_mean = np.mean(ihom_trim_filt, axis=0)

        ihom_trim_filt_mean_x = np.mean(ihom_trim_filt_x, axis=0)

        ihom_trim_filt_mean_y = np.mean(ihom_trim_filt_y, axis=0)

        idx_plot_i = find_ind(t_trim, 1e-3)
        idx_plot_f = find_ind(t_trim, 2.5e-3)

        print("\nHF2LI offset: {:.4f} V".format(hf2li_offset))
        if self.use_arduino:
            print("Compensation electrodes are set to {:.4f} and {:.4f} V.".format(compensation_voltage1,
                                                                                   compensation_voltage2))
        print("Duration of cycles: {:.3f} us".format(tweezer_off * 1e6))
        print("Mean non-filtered oscillation amplitude: {:.6f} mV".format(
            np.std(ihom_trim_mean[idx_plot_i:idx_plot_f]) * np.sqrt(2) * 1e3))
        print('\n')
        print("Mean Z filtered oscillation amplitude: {:.6f} mV".format(
            np.std(ihom_trim_filt_mean[idx_plot_i:idx_plot_f]) * np.sqrt(2) * 1e3))
        print('\n')
        print("Mean X filtered oscillation amplitude: {:.6f} uV".format(
            np.std(ihom_trim_filt_mean_x[idx_plot_i:idx_plot_f]) * np.sqrt(2) * 1e6))
        print('\n')
        print("Mean Y filtered oscillation amplitude: {:.6f} uV".format(
            np.std(ihom_trim_filt_mean_y[idx_plot_i:idx_plot_f]) * np.sqrt(2) * 1e6))

        return (hf2li_offset, np.std(ihom_trim_filt_mean[idx_plot_i:idx_plot_f]) * np.sqrt(2) * 1e3,
                np.std(ihom_trim_filt_mean_x[idx_plot_i:idx_plot_f]) * np.sqrt(2) * 1e6,
                np.std(ihom_trim_filt_mean_y[idx_plot_i:idx_plot_f]) * np.sqrt(2) * 1e6)

    def fixed_time_protocol(self, ratio_freq, jump_duration, fc_gain, omega_LO=default_detuning, period_pulse=0.06,
                            feedback_off=1e-3, turn_off_PLL=True, delay_for_PLL=0.5, samp_rate=7.5e6,
                            T=default_T, channels=(0, 1), enables=(1,0), trig_delay=-5e-3, pulse_delay=-4.7e-6,
                            num_records=10, reset_PLL_pis=True, is_stray_field_compensation=True,
                            data_folder=os.path.join('..', 'data'), apply_lock_reset=True, force_aom_volt=False,
                            aom_forced_value=1e-3, jump_type='standard', additional_str=''):
        """
        MSQU protocol with fixed time duration.
        :param ratio_freq: float,
            Ratio between the initial and the lower resonance frequency (must be higher than 1).
        :param jump_duration: float,
            Duration (in seconds) of the evolution under the potential with lower resonance frequency.
        :param fc_gain: float,
            Gain applied to the Redpitaya.
        :param omega_LO: float, optional
            Frequency of the function generator that controls the heterodyne deturning. Defaults to 80Mhz + 980kHz.
        :param period_pulse: float, optional
            Repetition rate (in seconds) of the protocol. Defaults to 0.06.
        :param feedback_off: float, optional
            Amount of time (in seconds) for which the feedback is turned off. Defaults to 1e-3.
        :param turn_off_PLL: bool, optional
            If True, the PLL on Z is turned off during the protocol. Defaults to True.
        :param delay_for_PLL: float, optional
            Delay (in seconds) to apply between switching off the cold damping (end of protocol) and switchin on the PLL.
            Defaults to 0.5.
        :param samp_rate: float, optional,
            Sampling rate (in Hz) to be applied to acquisitions of each MSQU realization. Defaults to 7.5e6.
        :param T: float, optional
            Length (in seconds) of each trajectory detected by the MFLI. Defaults to 8.738e-3.
        :param channels: tuple, optional,
            Channels to be detected during acquisition. Defaults to (1, 0) (signal input and current input).
        :param enables: tuple, optional
            Channels enabled during acquisition. Defaults to (1, 0), meaning that only heterodyne is used.
        :param trig_delay: float, optional,
            Delay (in seconds) between the triggering event and the beginning of the acquisition.
            Defaults to -5e-3, meaning that acquisition starts 5ms before the triggering event. This is useful
            for checking the state before the beginning of the protocol.
        :param pulse_delay: float, optional,
            Delay (in seconds) between the TTL signal that switches off the feedback and the one that switches off the beam.
            Defaults to -4.7e-6, which also accounts for the propagation time of the two signals.
        :param num_records: int, optional
            Number of desired trajectories. Defaults to 10, good for testing around.
        :param reset_PLL_pis: bool, optional
            If True, it disables and re-enables the PIDs of the PLL cooling. Defaults to True.
        :param is_stray_field_compensation: bool, optional
            If True, it simply adds the part "SFC" in the saved folder. Defaults to True.
        :param data_folder: str, optional
            Folder where the data are to be saved. Defaults to os.path.join('..', 'data').
        :param apply_lock_reset: bool, optional
            If True, it recenters the PID responsible for locking the homodyne. Defaults to True.
        :param force_aom_volt: bool, optional
            If True, the freq_ratio parameter is ignored and the aom_forced_value is forced.
            Defaults to False.
        :param aom_forced_value: float, optional
            If force_aom_volt == True, this is the value enforced on the output2 of the fg_trap function generator.
            Defaults to 1e-3.
        :param jump_type: str, optional
            'standard' means the MSQU version where the resonance frequency is switched, the particle is let evolving,
            and then recaptured. 'reheating' option means that only the feedback is toggled and instead the beam is
            always kept on. Finally, 'background_noise' simply acquires dummy traces. Defaults to 'standard'.
        :param additional_str: str, optional
            Optional string to add at the end of the folder where the data are stored. Defaults to ''.
        :return: does not return anything.
        """

        if self.init_freq is None:
            raise Exception('Please provide first an initial frequency.')

        self.fg_LO.out2_frequency = omega_LO  # setting heterodyne LO frequency
        self.trigger._feedback_off = feedback_off
        #self.trigger.period = period_pulse
        self.fg_trig.out2_frequency = 1/period_pulse

        aom_volt_th = np.linspace(1e-3, 1, 10000)

        print('Initial frequency equal to {:.4f}kHz.'.format(self.init_freq / 1e3))

        # Settings MFLI
        self.trigger.delay = pulse_delay
        config_scope_module(self.mdrec, mode=1, averages=1, history=0)  # mode=1 time domain, mode=3 fft domain
        self.mdrec.lock_in.sync()
        time.sleep(0.1)
        print('Setting trigger for acquisition.')
        config_scope_settings(self.mdrec, dev='dev4968', samp_rate=samp_rate, T=T, channels=channels, enables=enables,
                              pwr_two=True, bwlimit=(1, 1))
        config_scope_trigger(self.mdrec, dev='dev4968', channel=3, slope=1, level=1, delay=trig_delay, reference=0)

        # Reset PIDs of PLL
        if reset_PLL_pis:
            self.PLL_enable_disable()
        time.sleep(0.5)

        print('Setting up feedback gain.')
        self.set_fc_gain(fc_gain)

        try:
            new_freq = self.init_freq / ratio_freq  # Target frequency
            new_trap_pwr = 1 / ratio_freq**2 * trap_pwr(1, polycoeffs)  # Target laser power
            if not force_aom_volt:
                new_aom_volt = aom_volt_th[
                    find_ind(trap_pwr(aom_volt_th, polycoeffs), new_trap_pwr)]  # Infering new voltage AOM
            else:
                new_aom_volt = aom_forced_value

            print('Target freq = {:3.1f} kHz, AOM drive voltage = {:2.3f} V, Evolution time = {:3.3g} us'.format(
                new_freq * 1e-3, new_aom_volt, jump_duration * 1e6))

            if jump_type == 'standard':
                mid_str = '_SFC' if is_stray_field_compensation else ''
                savefolder = os.path.join(data_folder, 'MSQU_toggling_frequency' + mid_str,
                                          'MSQU_aom_{:2.3f}V'.format(new_aom_volt) + additional_str)

            elif jump_type == 'reheating':
                mid_str = '_SFC' if is_stray_field_compensation else ''
                savefolder = os.path.join(data_folder, 'reheating' + mid_str + additional_str)

            elif jump_type == 'background_noise':
                mid_str = '_SFC' if is_stray_field_compensation else ''
                savefolder = os.path.join(data_folder, 'background_noise' + mid_str + additional_str)

            else:
                raise Exception('Variable ''jump_type'' has unknown value.')

            if not os.path.exists(savefolder):
                print(datetime.datetime.today(), '| Creating savefolder')
                os.makedirs(savefolder)

            # Settings trigger width to match beam_off
            self.trigger._beam_off = jump_duration

            # Set chB fg to new voltage
            self.fg_trap.out2_amplitude = np.minimum(1.0, new_aom_volt)
            time.sleep(0.1)

            # Reset homodyne lock
            if apply_lock_reset:
                self.reset_homodyne_lock()

            if turn_off_PLL:
                enable_PLL(self.mdrec, 0)

            enable_linear_feedback(self.mdrec, 1)

            time_init = time.time()

            print('Measuring.')
            enable_scope_trigger(self.mdrec, dev='dev4968', enable=1)
            print(datetime.datetime.today(), '| Start pulsing')

            if jump_type == 'standard':
                self.trigger.enable_all(True)
                data_time = get_data_scope(self.mdrec, 'dev4968', num_records=num_records, verbose=True)
                self.trigger.enable_all(False)

            elif jump_type == 'reheating':
                self.trigger.feedback_enable = True
                self.trigger.trigger_enable = True
                data_time = get_data_scope(self.mdrec, 'dev4968', num_records=num_records, verbose=True)
                self.trigger.enable_all(False)

            elif jump_type == 'background_noise':
                self.trigger.trigger_enable = True
                data_time = get_data_scope(self.mdrec, 'dev4968', num_records=num_records, verbose=True)
                self.trigger.enable_all(False)

            print(datetime.datetime.today(), '| Stop pulsing\n')
            enable_linear_feedback(self.mdrec, 0)
            if turn_off_PLL:
                time.sleep(delay_for_PLL)
                enable_PLL(self.mdrec, 1)
            enable_scope_trigger(self.mdrec, dev='dev4968', enable=0)
            self.mdrec.lock_in.setInt('/dev4968/scopes/0/enable', 1)

            # Saving data and parameters in dictionary
            dat_tot = {}
            dat_tot['demods'] = data_time
            dat_tot['freq_z'] = self.init_freq
            dat_tot['cd_gain'] = fc_gain
            dat_tot['cd_delay'] = self.fc.delay_filter0.delay
            dat_tot['cd_freq_x'] = self.fc.delay_filter0.biquad1.frequency
            dat_tot['cd_Qx'] = self.fc.delay_filter0.biquad1.q_factor
            dat_tot['cd_freq_y'] = self.fc.delay_filter0.biquad2.frequency
            dat_tot['cd_Qy'] = self.fc.delay_filter0.biquad2.q_factor
            dat_tot['aom_volt'] = new_aom_volt
            dat_tot['feedback_off_duration'] = self.trigger.feedback_off
            dat_tot['tweezer_off_duration'] = self.trigger.beam_off
            dat_tot['timestamp'] = time_init
            dat_tot['samp_rate'] = samp_rate
            dat_tot['ratio_freq'] = ratio_freq
            dat_tot['T'] = T
            dat_tot['is_z_PLL_feedback'] = turn_off_PLL
            dat_tot['num_records'] = num_records
            dat_tot['trigger_delay'] = trig_delay
            dat_tot['pulse_delay'] = self.trigger.delay
            dat_tot['acquired_channels'] = channels
            dat_tot['heterodyne_frequency'] = omega_LO
            dat_tot['homodyne_detector_0'] = self.hfdrec.lock_in.getDouble('/dev255/auxins/0/values/0')
            dat_tot['homodyne_detector_1'] = self.hfdrec.lock_in.getDouble('/dev255/auxins/0/values/1')
            #dat_tot['trap_monitor'] = self.mdrec.lock_in.getDouble('/dev4968/auxins/0/values/1')
            if self.is_paul_trap_running:
                dat_tot['RF_electrode_pair_1'] = self.mdrec.lock_in.getDouble('/dev4968/auxouts/2/scale')
                dat_tot['RF_electrode_pair_1_offset'] = self.mdrec.lock_in.getDouble('/dev4968/auxouts/2/offset')
                dat_tot['RF_electrode_pair_2'] = self.mdrec.lock_in.getDouble('/dev4968/auxouts/3/scale')
                dat_tot['RF_electrode_pair_2_offset'] = self.mdrec.lock_in.getDouble('/dev4968/auxouts/3/offset')
            dat_tot['electrodes_particle_offset'] = self.SFC_offset
            if self.use_arduino:
                dat_tot['endcap_electrode1'] = float(self.arduino.endcap_electrode1)
                dat_tot['endcap_electrode2'] = float(self.arduino.endcap_electrode2)
                dat_tot['compensation_electrode1'] = float(self.arduino.compensation_electrode1)
                dat_tot['compensation_electrode2'] = float(self.arduino.compensation_electrode2)
            print('---------------------------------------------------------------\n')
            print(datetime.datetime.today(), '| Saving...')
            np.save(os.path.join(savefolder, time.strftime('%Y%m%d_%Hh%Mm%Ss', time.localtime(time_init)) + '.npy'),
                    dat_tot)
            print(datetime.datetime.today(), '| Done.')
            del dat_tot, data_time

            self.fg_trap.out2_amplitude = 1.0

        except KeyboardInterrupt:  # change 5)
            print('Protocol interrupted, turning off squeezing pulses, cold damping, and turning on PLL.')
            self.trigger.enable_all(False)
            enable_linear_feedback(self.mdrec, 0)
            if turn_off_PLL:
                time.sleep(delay_for_PLL)
                enable_PLL(self.mdrec, 1)
            enable_scope_trigger(self.mdrec, dev='dev4968', enable=0)
            self.mdrec.lock_in.setInt('/dev4968/scopes/0/enable', 1)

    def quarter_period(self, ratio_freq, fc_gain, **kwargs):
        """
        Function that executes the expansion protocol.
        :param ratio_freq: float,
            Ratio between higher and lower resonance frequencies.
        :param fc_gain: float,
            gain of the cold damping cooling.
        :param kwargs: keyword arguments used for fixed_time_protocol.
        :return: does not return anything.
        """
        if self.init_freq is None:
            raise Exception('Please provide first an initial frequency.')

        new_freq = self.init_freq / ratio_freq
        beam_off = 1 / 4 / new_freq
        self.fixed_time_protocol(ratio_freq, beam_off, fc_gain, **kwargs)

    def half_period(self, ratio_freq, fc_gain, **kwargs):
        """
        Function that executes the unitarity protocol.
        :param ratio_freq: float,
            Ratio between higher and lower resonance frequencies.
        :param fc_gain: float,
            gain of the cold damping cooling.
        :param kwargs: keyword arguments used for fixed_time_protocol.
        :return: does not return anything.
        """
        if self.init_freq is None:
            raise Exception('Please provide first an initial frequency.')

        new_freq = self.init_freq / ratio_freq
        beam_off = 1 / 2 / new_freq
        self.fixed_time_protocol(ratio_freq, beam_off, fc_gain, **kwargs)

    def zero_period(self, ratio_freq, fc_gain, **kwargs):
        """
        Function that switches quickly the beam to lower value and instantly (actually 100ns later) swithes
        back. Used to understand the decoherence induced by the switch itself.
        :param ratio_freq: float,
            Ratio between higher and lower resonance frequencies.
        :param fc_gain: float,
            gain of the cold damping cooling.
        :param kwargs: keyword arguments used for fixed_time_protocol.
        :return: does not return anything.
        """
        if self.init_freq is None:
            raise Exception('Please provide first an initial frequency.')

        new_freq = self.init_freq / ratio_freq
        beam_off = 100e-9
        self.fixed_time_protocol(ratio_freq, beam_off, fc_gain, **kwargs)

    def free_evolution(self, jump_duration, fc_gain, **kwargs):
        """
        Function that executes the free evolution protocol, where the beam is switched off for fixed duration.
        :param jump_duration: float,
            Duration (in seconds) of the free evolution.
        :param fc_gain: float,
            gain of the cold damping cooling.
        :param kwargs: keyword arguments used for fixed_time_protocol.
        :return: does not return anything.
        """
        self.fixed_time_protocol(1, jump_duration, fc_gain, force_aom_volt=True, aom_forced_value=1e-3, **kwargs)

    def reheating(self, jump_duration, fc_gain, **kwargs):
        """
        Function used for reheating rates. It only toggles the feedback on and off for fixed durations.
        :param jump_duration: float,
            Duration (in seconds) of the reheating curves.
        :param fc_gain: float,
            gain of the cold damping cooling.
        :param kwargs: keyword arguments used for fixed_time_protocol.
        :return: does not return anything.
        """
        self.fixed_time_protocol(1, jump_duration, fc_gain, force_aom_volt=True, aom_forced_value=1e-3,
                                 jump_type='reheating', **kwargs)

    def background_noise(self, **kwargs):
        """
        Function used to acquire dummy traces with no specific trigger. Used for instance to detect background noise.
        :param kwargs: keyword arguments used for fixed_time_protocol.
        :return: does not return anything.
        """
        self.fixed_time_protocol(-1, 1e-3, -1, force_aom_volt=True, aom_forced_value=1e-3,
                                 jump_type='background_noise', **kwargs)


    def general_two_pulse_protocol(self, ratio_freq, jump_duration, rotation_duration, fc_gain, is_unitary=False, 
                           omega_LO=default_detuning, period_pulse=0.06, 
                           feedback_off=1e-3, turn_off_PLL=True, delay_for_PLL=0.5, samp_rate=7.5e6,
                           T=default_T, channels=(0, 1), enables=(1,0), trig_delay=-5e-3, pulse_delay=-4.7e-6,
                           num_records=10, reset_PLL_pis=True, is_stray_field_compensation=True,
                           data_folder=os.path.join('..', 'data'), apply_lock_reset=True, force_aom_volt=False,
                           aom_forced_value=1e-3, jump_type='standard', additional_str=''):
        """
        MSQU protocol with stray field cancellation pulse sequence.
        :param ratio_freq: float,
            Ratio between the initial and the lower resonance frequency (must be higher than 1).
        :param jump_duration: float,
            Duration (in seconds) of the evolution under the potential with lower resonance frequency.
        :param fc_gain: float,
            Gain applied to the Redpitaya.
        :param omega_LO: float, optional
            Frequency of the function generator that controls the heterodyne deturning. Defaults to 80Mhz + 980kHz.
        :param period_pulse: float, optional
            Repetition rate (in seconds) of the protocol. Defaults to 0.06.
        :param feedback_off: float, optional
            Amount of time (in seconds) for which the feedback is turned off. Defaults to 1e-3.
        :param turn_off_PLL: bool, optional
            If True, the PLL on Z is turned off during the protocol. Defaults to True.
        :param delay_for_PLL: float, optional
            Delay (in seconds) to apply between switching off the cold damping (end of protocol) and switchin on the PLL.
            Defaults to 0.5.
        :param samp_rate: float, optional,
            Sampling rate (in Hz) to be applied to acquisitions of each MSQU realization. Defaults to 7.5e6.
        :param T: float, optional
            Length (in seconds) of each trajectory detected by the MFLI. Defaults to 8.738e-3.
        :param channels: tuple, optional,
            Channels to be detected during acquisition. Defaults to (1, 0) (signal input and current input).
        :param enables: tuple, optional
            Channels enabled during acquisition. Defaults to (1, 0), meaning that only heterodyne is used.
        :param trig_delay: float, optional,
            Delay (in seconds) between the triggering event and the beginning of the acquisition.
            Defaults to -5e-3, meaning that acquisition starts 5ms before the triggering event. This is useful
            for checking the state before the beginning of the protocol.
        :param pulse_delay: float, optional,
            Delay (in seconds) between the TTL signal that switches off the feedback and the one that switches off the beam.
            Defaults to -4.7e-6, which also accounts for the propagation time of the two signals.
        :param num_records: int, optional
            Number of desired trajectories. Defaults to 10, good for testing around.
        :param reset_PLL_pis: bool, optional
            If True, it disables and re-enables the PIDs of the PLL cooling. Defaults to True.
        :param is_stray_field_compensation: bool, optional
            If True, it simply adds the part "SFC" in the saved folder. Defaults to True.
        :param data_folder: str, optional
            Folder where the data are to be saved. Defaults to os.path.join('..', 'data').
        :param apply_lock_reset: bool, optional
            If True, it recenters the PID responsible for locking the homodyne. Defaults to True.
        :param force_aom_volt: bool, optional
            If True, the freq_ratio parameter is ignored and the aom_forced_value is forced.
            Defaults to False.
        :param aom_forced_value: float, optional
            If force_aom_volt == True, this is the value enforced on the output2 of the fg_trap function generator.
            Defaults to 1e-3.
        :param jump_type: str, optional
            'standard' means the MSQU version where the resonance frequency is switched, the particle is let evolving,
            and then recaptured. 'reheating' option means that only the feedback is toggled and instead the beam is
            always kept on. Finally, 'background_noise' simply acquires dummy traces. Defaults to 'standard'.
        :param additional_str: str, optional
            Optional string to add at the end of the folder where the data are stored. Defaults to ''.
        :return: does not return anything.
        """

        if self.trigger_tweezer is None:
            raise Exception('Please provide an instance of the pulse generator for the tweezer.')
        if self.init_freq is None:
            raise Exception('Please provide first an initial frequency.')

        self.fg_LO.out2_frequency = omega_LO  # setting heterodyne LO frequency
        self.trigger._feedback_off = feedback_off
        #self.trigger.period = period_pulse
        self.fg_trig.out2_frequency = 1/period_pulse

        aom_volt_th = np.linspace(1e-3, 1, 10000)

        print('Initial frequency equal to {:.4f}kHz.'.format(self.init_freq / 1e3))

        # Settings MFLI
        self.trigger.delay = pulse_delay
        config_scope_module(self.mdrec, mode=1, averages=1, history=0)  # mode=1 time domain, mode=3 fft domain
        self.mdrec.lock_in.sync()
        time.sleep(0.1)
        print('Setting trigger for acquisition.')
        config_scope_settings(self.mdrec, dev='dev4968', samp_rate=samp_rate, T=T, channels=channels, enables=enables,
                              pwr_two=True, bwlimit=(1, 1))
        config_scope_trigger(self.mdrec, dev='dev4968', channel=3, slope=1, level=1, delay=trig_delay, reference=0)

        # Reset PIDs of PLL
        if reset_PLL_pis:
            self.PLL_enable_disable()
        time.sleep(0.5)

        print('Setting up feedback gain.')
        self.set_fc_gain(fc_gain)

        try:
            new_freq = self.init_freq / ratio_freq  # Target frequency
            new_trap_pwr = 1 / ratio_freq**2 * trap_pwr(1, polycoeffs)  # Target laser power
            if not force_aom_volt:
                new_aom_volt = aom_volt_th[
                    find_ind(trap_pwr(aom_volt_th, polycoeffs), new_trap_pwr)]  # Infering new voltage AOM
            else:
                new_aom_volt = aom_forced_value

            print('Target freq = {:3.1f} kHz, AOM drive voltage = {:2.3f} V, Evolution time = {:3.3g} us'.format(
                new_freq * 1e-3, new_aom_volt, jump_duration * 1e6))

            if jump_type == 'standard':
                mid_str = '_SFC' if is_stray_field_compensation else ''
                savefolder = os.path.join(data_folder, 'MSQU_toggling_frequency' + mid_str,
                                          'MSQU_aom_{:2.3f}V'.format(new_aom_volt) + additional_str)

            elif jump_type == 'reheating':
                mid_str = '_SFC' if is_stray_field_compensation else ''
                savefolder = os.path.join(data_folder, 'reheating' + mid_str + additional_str)

            elif jump_type == 'background_noise':
                mid_str = '_SFC' if is_stray_field_compensation else ''
                savefolder = os.path.join(data_folder, 'background_noise' + mid_str + additional_str)

            else:
                raise Exception('Variable ''jump_type'' has unknown value.')

            if not os.path.exists(savefolder):
                print(datetime.datetime.today(), '| Creating savefolder')
                os.makedirs(savefolder)

            # Settings the trigger width of the Agilent81110A to match the pulse sequence duration
            self.trigger._beam_off = 2*jump_duration + rotation_duration
            # If unitary operation is required, it needs two subsequent sequence.
            if is_unitary: self.trigger._beam_off *= 2

            # Set Agilent81110A to proper settings for chosen protocol
            # self.trigger_tweezer.tweezer_pulse_sequence = False
            if rotation_duration == 0:
                # If there is no rotation_duration specified, then use a single-pulse sequence.
                self.trigger_tweezer.init_config()
                self.trigger_tweezer.set_single_pulse_sequence(jump_duration)
            else:
                # else, use the 2-pulse sequence for cancelling stray fields
                self.trigger_tweezer.init_config()
                pulse_time_resolution, pulse_shape = self.trigger_tweezer.set_spin_echo_sequence(jump_duration, rotation_duration, is_unitary)
            # self.trigger_tweezer.tweezer_pulse_sequence = True
            time.sleep(0.1)
            
            # Set chB fg to new voltage
            self.fg_trap.out2_amplitude = np.minimum(1.0, new_aom_volt)
            time.sleep(0.1)

            # Reset homodyne lock
            if apply_lock_reset:
                self.reset_homodyne_lock()

            if turn_off_PLL:
                enable_PLL(self.mdrec, 0)

            enable_linear_feedback(self.mdrec, 1)

            time_init = time.time()

            print('Measuring.')
            enable_scope_trigger(self.mdrec, dev='dev4968', enable=1)
            print(datetime.datetime.today(), '| Start pulsing')

            if jump_type == 'standard':
                self.trigger.enable_all(True)
                data_time = get_data_scope(self.mdrec, 'dev4968', num_records=num_records, verbose=True)
                self.trigger.enable_all(False)

            elif jump_type == 'reheating':
                self.trigger.feedback_enable = True
                self.trigger.trigger_enable = True
                data_time = get_data_scope(self.mdrec, 'dev4968', num_records=num_records, verbose=True)
                self.trigger.enable_all(False)

            elif jump_type == 'background_noise':
                self.trigger.trigger_enable = True
                data_time = get_data_scope(self.mdrec, 'dev4968', num_records=num_records, verbose=True)
                self.trigger.enable_all(False)

            print(datetime.datetime.today(), '| Stop pulsing\n')
            enable_linear_feedback(self.mdrec, 0)
            if turn_off_PLL:
                time.sleep(delay_for_PLL)
                enable_PLL(self.mdrec, 1)
            enable_scope_trigger(self.mdrec, dev='dev4968', enable=0)
            self.mdrec.lock_in.setInt('/dev4968/scopes/0/enable', 1)

            # Saving data and parameters in dictionary
            dat_tot = {}
            dat_tot['demods'] = data_time
            dat_tot['freq_z'] = self.init_freq
            dat_tot['cd_gain'] = fc_gain
            dat_tot['cd_delay'] = self.fc.delay_filter0.delay
            dat_tot['cd_freq_x'] = self.fc.delay_filter0.biquad1.frequency
            dat_tot['cd_Qx'] = self.fc.delay_filter0.biquad1.q_factor
            dat_tot['cd_freq_y'] = self.fc.delay_filter0.biquad2.frequency
            dat_tot['cd_Qy'] = self.fc.delay_filter0.biquad2.q_factor
            dat_tot['aom_volt'] = new_aom_volt
            dat_tot['feedback_off_duration'] = self.trigger.feedback_off
            dat_tot['rotation_duration'] = rotation_duration
            dat_tot['jump_duration'] = jump_duration
            dat_tot['tweezer_off_duration'] = self.trigger.beam_off
            dat_tot['timestamp'] = time_init
            dat_tot['samp_rate'] = samp_rate
            dat_tot['ratio_freq'] = ratio_freq
            dat_tot['T'] = T
            dat_tot['is_z_PLL_feedback'] = turn_off_PLL
            dat_tot['num_records'] = num_records
            dat_tot['trigger_delay'] = trig_delay
            dat_tot['pulse_delay'] = self.trigger.delay
            dat_tot['acquired_channels'] = channels
            dat_tot['heterodyne_frequency'] = omega_LO
            dat_tot['homodyne_detector_0'] = self.hfdrec.lock_in.getDouble('/dev255/auxins/0/values/0')
            dat_tot['homodyne_detector_1'] = self.hfdrec.lock_in.getDouble('/dev255/auxins/0/values/1')
            if rotation_duration != 0:
                dat_tot['pulse_time_resolution'] = pulse_time_resolution
                dat_tot['pulse_shape'] = pulse_shape
            #dat_tot['trap_monitor'] = self.mdrec.lock_in.getDouble('/dev4968/auxins/0/values/1')
            if self.is_paul_trap_running:
                dat_tot['RF_electrode_pair_1'] = self.mdrec.lock_in.getDouble('/dev4968/auxouts/2/scale')
                dat_tot['RF_electrode_pair_1_offset'] = self.mdrec.lock_in.getDouble('/dev4968/auxouts/2/offset')
                dat_tot['RF_electrode_pair_2'] = self.mdrec.lock_in.getDouble('/dev4968/auxouts/3/scale')
                dat_tot['RF_electrode_pair_2_offset'] = self.mdrec.lock_in.getDouble('/dev4968/auxouts/3/offset')
            dat_tot['electrodes_particle_offset'] = self.SFC_offset
            if self.use_arduino:
                dat_tot['endcap_electrode1'] = float(self.arduino.endcap_electrode1)
                dat_tot['endcap_electrode2'] = float(self.arduino.endcap_electrode2)
                dat_tot['compensation_electrode1'] = float(self.arduino.compensation_electrode1)
                dat_tot['compensation_electrode2'] = float(self.arduino.compensation_electrode2)
            print('---------------------------------------------------------------\n')
            print(datetime.datetime.today(), '| Saving...')
            np.save(os.path.join(savefolder, time.strftime('%Y%m%d_%Hh%Mm%Ss', time.localtime(time_init)) + '.npy'),
                    dat_tot)
            print(datetime.datetime.today(), '| Done.')
            del dat_tot, data_time

            self.fg_trap.out2_amplitude = 1.0

        except KeyboardInterrupt:  # change 5)
            print('Protocol interrupted, turning off squeezing pulses, cold damping, and turning on PLL.')
            self.trigger.enable_all(False)
            enable_linear_feedback(self.mdrec, 0)
            if turn_off_PLL:
                time.sleep(delay_for_PLL)
                enable_PLL(self.mdrec, 1)
            enable_scope_trigger(self.mdrec, dev='dev4968', enable=0)
            self.mdrec.lock_in.setInt('/dev4968/scopes/0/enable', 1)

    def squeezing_1p_protocol(self, ratio_freq, fc_gain, **kwargs):
        """        
        """
        if self.init_freq is None:
            raise Exception('Please provide first an initial frequency.')

        new_freq = self.init_freq / ratio_freq
        jump_duration = 1 / 4 / new_freq
        rotation_duration = 0
        self.general_two_pulse_protocol(ratio_freq, jump_duration, rotation_duration, fc_gain, **kwargs)   

    def unitary_1p_protocol(self, ratio_freq, fc_gain, **kwargs):
        """        
        """
        if self.init_freq is None:
            raise Exception('Please provide first an initial frequency.')

        new_freq = self.init_freq / ratio_freq
        jump_duration = 1 / 2 / new_freq
        rotation_duration = 0
        self.general_two_pulse_protocol(ratio_freq, jump_duration, rotation_duration, fc_gain, **kwargs)   

    def squeezing_2p_protocol(self, ratio_freq, fc_gain, **kwargs):
        """        
        """
        if self.init_freq is None:
            raise Exception('Please provide first an initial frequency.')

        new_freq = self.init_freq / ratio_freq
        jump_duration = 1 / 4 / new_freq
        rotation_duration = 1 / 4 / self.init_freq
        self.general_two_pulse_protocol(ratio_freq, jump_duration, rotation_duration, fc_gain, **kwargs)   

    def unitary_2p_protocol(self, ratio_freq, fc_gain, **kwargs):
        """        
        """
        if self.init_freq is None:
            raise Exception('Please provide first an initial frequency.')

        new_freq = self.init_freq / ratio_freq
        jump_duration = 1 / 4 / new_freq
        rotation_duration = 1 / 4 / self.init_freq
        self.general_two_pulse_protocol(ratio_freq, jump_duration, rotation_duration, fc_gain, is_unitary=True, **kwargs)   

class Characterizator(object):

    def __init__(self, mdrec, pwr_two=True, T=0.01, num_averages=100, samp_rate=3.75e6,
                                  dev_lib='dev3714', dev_zbf='dev3714', dev_qpd='dev4968', dev_meas_qpd='dev3714',
                                  inputselect_lib=[8,9], inputenable_lib=3, inputselect_zbf=[0,8], inputenable_zbf=3,
                                  inputselect_qpd=[8,9], inputenable_qpd=3,
                                  inputselect_meas_qpd=[8,9], inputenable_meas_qpd=3, plotting=True,
                                  savefolder=os.path.join('..', 'data', 'particle-calibration'), saving=True):
        """
        :param mdrec: instance of ZI demodulation recorder
        :param pwr_two: bool, optional
            if True, it adjusts the length of the detected trajectory in order to boost the speed of
            the FFT. Defaults to True
        :param T: float, optional
            length (in seconds) of the detected trajectories. Defaults to 0.01.
        :param num_averages: int, optional
            number of detected trajectories used for the averaging.
            Defaults to 100.
        :param samp_rate: float, optional
            Sampling rate of the acquisition (in Hz). Defaults to 3.75e6.
        :param dev_lib: str, optional,
            device that contains the libration detector on its aux.
            Defaults to 'dev3714'.
        :param dev_zbf: str, optional,
            device that contains the Z signal of the QPD. Actually it is not used.
            Defaults to 'dev3714'.
        :param dev_qpd: str, optional,
            device that contains the transversal signals of the QPD.
            Defaults to 'dev4968'.
        :param dev_meas_qpd: str, optional,
            device that contains the transversal signals of the measurement QPD.
            Defaults to 'dev4968'.
        :param inputselect_lib: list, optional
            channels to be set on dev_lib. Defaults to [8,9], the aux input channels.
        :param inputenable_lib: int, optional
            channels enabled during the acquisition. Defaults to 1 (only first channel).
        :param inputselect_zbf: list, optional
            channels to be set on dev_zbf. Defaults to [0, 8] (signal input and aux in 1).
        :param inputenable_zbf: int, optional,
            channels enabled during the acquisition. Defaults to 3 (both enabled).
        :param inputselect_qpd: list, optional
            channels to be set on dev_qpd. Defaults to [8,9] (the aux input channels).
        :param inputenable_qpd: int, optional
            channels enabled during the acquisition. Defaults to 3 (both enabled).
        :param inputselect_meas_qpd: list, optional
            channels to be set on dev_meas_qpd. Defaults to [8,9] (the aux input channels).
        :param inputenable_meas_qpd: int, optional
            channels enabled during the acquisition. Defaults to 3 (both enabled).
        :param plotting: bool, optional
            If True, it plots the averaged power spectral densities. Defaults to True.
        :param savefolder: str, optional
            The path where to save the data (if saving == True). Defaults to
            os.path.join('..', 'data', 'particle-calibration').
        :param saving: bool, optional
            If True, the acquired traces are saved under the savefolder path.
            Defaults to True.
        """
        self.mdrec = mdrec
        self.pr = []
        self.temps = []
        self.pwr_two = pwr_two
        self.T = T
        self.num_averages = num_averages
        self.mode = 3
        self.samp_rate = samp_rate
        self.dev_lib = dev_lib
        self.dev_zbf = dev_zbf
        self.dev_qpd = dev_qpd
        self.dev_meas_qpd = dev_meas_qpd
        self.inputselect_lib = inputselect_lib
        self.inputenable_lib = inputenable_lib
        self.inputselect_zbf = inputselect_zbf
        self.inputenable_zbf = inputenable_zbf
        self.inputselect_qpd = inputselect_qpd
        self.inputenable_qpd = inputenable_qpd
        self.inputselect_meas_qpd = inputselect_meas_qpd
        self.inputenable_meas_qpd = inputenable_meas_qpd
        self.plotting = plotting
        self.savefolder = savefolder
        self.saving = saving
        self.data_lib = []
        self.data_zbf = []
        self.data_qpd = []
        self.data_meas_qpd = []
        self.latest_parameters = None
        self.latest_cm_ratio = None
        self.meas_beam_metadata = None

    def record_data(self, pr, T=300, is_ND_filter_used=True, meas_beam_AOM_power=None, qpd_tot=None):
        """
        Runs the acquisition from the MFLI instrument with settings specified by the __ini__ function.
        It stores the acquired trajectories inside an internal list.
        :param pr: float
            Pressure measured in mbar.
        :param T: float, optional
            Temperature  in kelvin. Defaults to 300K.
        :param is_ND_filter_used: bool, optional
            Whether the ND filter is included before the QPD. This option is highly recommended, otherwise the cross talk
            with the trapping beam kills the signal. Defaults to True, but it is useless is measurement_beam_AOM_power is
            None.
        :param meas_beam_AOM_power: float, optional
            Power (in V given to AOM) of the measurement beam. Defaults to None.
        :return: does not return anything.
        """
        
        if meas_beam_AOM_power is None or qpd_tot is None:
            warn('Remember to record the strength of the measurement beam, and whether you apply the ND filter or not!')

        self.temps.append(T)
        self.pr.append(pr)
        # storing previous settings on the two machines
        prev_settings = {'/dev4968/scopes/0/enable': self.mdrec.lock_in.getInt('/dev4968/scopes/0/enable'),
                         '/dev4968/scopes/0/channels/0/inputselect': self.mdrec.lock_in.getInt('/dev4968/scopes/0/channels/0/inputselect'),
                         '/dev4968/scopes/0/channels/1/inputselect': self.mdrec.lock_in.getInt('/dev4968/scopes/0/channels/1/inputselect'),
                         '/dev3714/scopes/0/enable': self.mdrec.lock_in.getInt('/dev3714/scopes/0/enable'),
                         '/dev3714/scopes/0/channels/0/inputselect': self.mdrec.lock_in.getInt('/dev3714/scopes/0/channels/0/inputselect'),
                         '/dev3714/scopes/0/channels/1/inputselect': self.mdrec.lock_in.getInt('/dev3714/scopes/0/channels/1/inputselect')}

        # measuring
        data_lib = self.mdrec.get_scope_data(self.dev_lib, T=self.T, samp_rate=self.samp_rate, inputenable=self.inputenable_lib,
                                        mode=self.mode, num_averages=self.num_averages, inputselect=self.inputselect_lib)
        data_zbf = self.mdrec.get_scope_data(self.dev_zbf, T=self.T, samp_rate=self.samp_rate, inputenable=self.inputenable_zbf,
                                        mode=self.mode, num_averages=self.num_averages, inputselect=self.inputselect_zbf)
        data_qpd = self.mdrec.get_scope_data(self.dev_qpd, T=self.T, samp_rate=self.samp_rate, inputenable=self.inputenable_qpd,
                                        mode=self.mode, num_averages=self.num_averages, inputselect=self.inputselect_qpd)
        data_meas_qpd = self.mdrec.get_scope_data(self.dev_meas_qpd, T=self.T, samp_rate=self.samp_rate,
                                        inputenable=self.inputenable_meas_qpd,
                                        mode=self.mode, num_averages=self.num_averages, inputselect=self.inputselect_meas_qpd)

        self.data_lib.append(data_lib)
        self.data_zbf.append(data_zbf)
        self.data_qpd.append(data_qpd)
        self.data_meas_qpd.append(data_meas_qpd)

        meas_beam_metadata = {'is_ND_filter_used': is_ND_filter_used, 'meas_beam_AOM_power': meas_beam_AOM_power,
                              'qpd_tot': qpd_tot}
        self.meas_beam_metadata = meas_beam_metadata

        # restoring the previous settings
        for key, item in prev_settings.items():
            self.mdrec.lock_in.setInt(key, item)

    def plot_measurements(self, data_idx=-1, frameon=False):
        """
        Plots the measurements corresponding to index "data_idx".
        :param data_idx: int, optional
            Index corresponding to the acquisition of interest.
            Defaults to -1 (the last acquisition).
        :return: Does not return anything.
        """
        wave_nodepath = '/{:s}/scopes/0/wave'.format(self.dev_qpd)
        f = np.linspace(0, self.samp_rate / 2, self.data_qpd[data_idx][wave_nodepath][-1][0]['totalsamples'])
        fig = plt.figure(figsize=(3.14, 6), frameon=frameon, dpi=160)
        ax = fig.add_subplot(311)
        ax.plot(f / 1e3, self.data_qpd[data_idx]['/dev4968/scopes/0/wave'][-1][0]['wave'][0], label='CH x')
        ax.plot(f / 1e3, self.data_qpd[data_idx]['/dev4968/scopes/0/wave'][-1][0]['wave'][1], label='CH y')
        ax.set_yscale('log')
        ax.set_xlim(10, 300)
        set_ax(ax, fs=7, fs_title=7, fs_legend=6, ylabel=r'QPD (V$^2$/Hz)', xlabel='Freq (kHz)', title='COM motion',
               grid_alpha=0.3, legend=True)

        ax2 = fig.add_subplot(312)
        ax2.plot(f / 1e3, self.data_lib[data_idx]['/dev3714/scopes/0/wave'][-1][0]['wave'][0])
        ax2.set_yscale('log')
        ax2.set_xlim(10, 1000)
        set_ax(ax2, fs=7, fs_title=7, fs_legend=6, ylabel=r'Libration (V$^2$/Hz)', xlabel='Freq (kHz)', title='Libration',
               grid_alpha=0.3)

        ax3 = fig.add_subplot(313)
        ax3.plot(f / 1e3, self.data_meas_qpd[data_idx]['/dev3714/scopes/0/wave'][-1][0]['wave'][0], label='CH x')
        ax3.plot(f / 1e3, self.data_meas_qpd[data_idx]['/dev3714/scopes/0/wave'][-1][0]['wave'][1], label='CH y')
        ax3.set_yscale('log')
        ax3.set_xlim(10, 300)
        set_ax(ax3, fs=7, fs_title=7, fs_legend=6, ylabel=r'Meas. QPD (V$^2$/Hz)', xlabel='Freq (kHz)', title='Meas QPD',
               grid_alpha=0.3, legend=True)

        plt.tight_layout()
        plt.show()

    def save_measurements(self, data_idx=-1):
        """
        Saves the acquired traces.
        :param data_idx: int, optional
            Index corresponding to the measurement that needs to be saved.
        :return: does not return anything.
        """
        print('Saving measurement {:d}...'.format(data_idx))
        time_meas = time.localtime(self.data_qpd[data_idx]['/dev4968/scopes/0/wave'][-1][0]['header']['systemtime'][0] / 1e6)
        if not os.path.exists(self.savefolder):
            os.makedirs(self.savefolder)
        np.save(os.path.join(self.savefolder, '{:s}_pr{:2.2f}smbar_QPD.npy'.format(
            time.strftime('%y%m%d-%H%M%S', time_meas), self.pr[data_idx])), self.data_qpd[data_idx])
        np.save(os.path.join(self.savefolder, '{:s}_pr{:2.2f}smbar_LIB.npy'.format(
            time.strftime('%y%m%d-%H%M%S', time_meas), self.pr[data_idx])), self.data_lib[data_idx])
        np.save(os.path.join(self.savefolder, '{:s}_pr{:2.2f}smbar_ZBF.npy'.format(
            time.strftime('%y%m%d-%H%M%S', time_meas), self.pr[data_idx])), self.data_zbf[data_idx])
        np.save(os.path.join(self.savefolder, '{:s}_pr{:2.2f}smbar_meas_QPD.npy'.format(
            time.strftime('%y%m%d-%H%M%S', time_meas), self.pr[data_idx])), self.data_meas_qpd[data_idx])
        np.save(os.path.join(self.savefolder, '{:s}_meas_beam_metadata.npy'.format(
            time.strftime('%y%m%d-%H%M%S', time_meas))), self.meas_beam_metadata)
        print('Done.')

    def run_calibration(self, update_PLL_freq=True, z_f0=58e3, z_fwhm=2e3, z_window=35e3, data_idx=-1,
                        x_f0=154e3, x_fwhm=2e3, x_window=30e3, y_f0=191e3, y_fwhm=2e3, y_window=30e3, plot_fit=True,
                        channel_for_z_fit='x'):
        """
        Runs calibration of measured data.
        :param update_PLL_freq: bool, optional
            If True, automatically centers the PLL frequency based on the results of the fit.
            Defaults to True.
        :param z_f0: float, optional
            Guess of resonance frequency/2pi for Z. Defaults to 58e3.
        :param z_fwhm: float, optional
            Guess of the damping/2pi of the Z mode. Defaults to 2e3.
        :param z_window: float, optional
            Width of spectral window used to fit the Z mode. Defaults to 35e3.
        :param data_idx: int, optional
            Index corresponding to the measurements that needs to be calibrated.
            Defaults to -1 (last measurement).
        :param x_f0: Same as its Z analogous.
            Defaults to 154e3.
        :param x_fwhm: Same as its Z analogous.
            Defaults to 2e3.
        :param x_window: Same as its Z analogous.
            Defaults to 30e3.
        :param y_f0: Same as its Z analogous.
            Defaults to 191e3.
        :param y_fwhm: Same as its Z analogous.
            Defaults to 2e3.
        :param y_window: Same as its Z analogous.
            Defaults to 30e3.
        :param plot_fit: bool, optional,
            If True, it plots the results of the fit. Defaults to True.
        :param channel_for_z_fit: str, optional
            Which transversal channel must be used for fitting the Z peak, 'x' or 'y'.
            Defaults to 'x', but it should be adjusted depending on the quality of the signal.
        :return: Returns values of the fit: a tuple whose components are the Z calibration factor, the Z R-factor,
            diameter of the particle along Z, mass of the particle along Z, and so on for X and Y modes as well.
        """

        wave_nodepath = [j for j in self.data_qpd[data_idx].keys() if 'dev' in j][0]
        wave_nodepath_bw = [j for j in self.data_zbf[data_idx].keys() if 'dev' in j][0]

        dt = self.data_qpd[data_idx][wave_nodepath][0][0]['dt']
        f = np.linspace(0, self.samp_rate / 2, self.data_qpd[data_idx][wave_nodepath][-1][0]['totalsamples'])
        x_psd = self.data_qpd[data_idx][wave_nodepath][-1][0]['wave'][0]
        y_psd = self.data_qpd[data_idx][wave_nodepath][-1][0]['wave'][1]
        z_backwards = self.data_zbf[data_idx][wave_nodepath_bw][-1][0]['wave'][0]
        mean_temperature = self.temps[data_idx]
        std_temperature = 0.1 * mean_temperature
        pressure_std = 0.1 * self.pr[data_idx]

        pr = self.pr[data_idx]

        if channel_for_z_fit == 'y':
            z_params = fit_psd(y_psd, f, guess_f0=z_f0, guess_fwhm=z_fwhm, fit_window=z_window, plot_fit=plot_fit)
        elif channel_for_z_fit == 'x':
            z_params = fit_psd(x_psd, f, guess_f0=z_f0, guess_fwhm=z_fwhm, fit_window=z_window, plot_fit=plot_fit)
        else:
            raise Exception('Variable ''channel_for_z_fit'' can only be ''x'' or ''y''.')
        z_cal_factor, z_R_factor, z_size, z_mass = calibrate(z_params, (mean_temperature, std_temperature),
                                                             (pr, pressure_std))
        x_params = fit_psd(x_psd, f, guess_f0=x_f0, guess_fwhm=x_fwhm, fit_window=x_window, plot_fit=plot_fit)
        x_cal_factor, x_R_factor, x_size, x_mass = calibrate(x_params, (mean_temperature, std_temperature),
                                                             (pr, pressure_std))
        y_params = fit_psd(y_psd, f, guess_f0=y_f0, guess_fwhm=y_fwhm, fit_window=y_window, plot_fit=plot_fit)
        y_cal_factor, y_R_factor, y_size, y_mass = calibrate(y_params, (mean_temperature, std_temperature),
                                                             (pr, pressure_std))
        z_backwards_params = fit_psd(z_backwards, f, guess_f0=z_f0, guess_fwhm=z_fwhm, fit_window=z_window,
                                     plot_fit=plot_fit)
        z_backwards_cal_factor, z_backwards_R_factor, z_backwards_size, z_backwards_mass = calibrate(
            z_backwards_params, (mean_temperature, std_temperature), (pr, pressure_std))


        print('Pressure recorded: {:.2f}\n'.format(pr))
        print("Z parameters:")
        print("Resonance frequency: {:g} kHz".format(z_params[0][2] * 1e-3))
        print("Diameter: {:.1f} +/- {:1f} nm\n\n".format(2 * z_size[0] * 1e9, 2 * z_size[1] * 1e9))

        print("X parameters:")
        print("Resonance frequency: {:g} kHz".format(x_params[0][2]*1e-3))
        print("Diameter: {:.1f} +/- {:1f} nm\n\n".format(2*x_size[0]*1e9,2*x_size[1]*1e9))

        print("Y parameters:")
        print("Resonance frequency: {:g} kHz".format(y_params[0][2] * 1e-3))
        print("Diameter: {:.1f} +/- {:1f} nm\n\n".format(2 * y_size[0] * 1e9, 2 * y_size[1] * 1e9))

        print('GammaX/2pi, GammaY/2pi, GammaZ/2pi (kHz):')
        print(x_params[0][1]/2/np.pi/1e3, y_params[0][1]/2/np.pi/1e3, z_params[0][1]/2/np.pi/1e3)
        print('GammaX/GammaY:')
        print(x_params[0][1] / y_params[0][1])
        print('GammaY/GammaX:')
        print(y_params[0][1] / x_params[0][1])
        print('GammaY/GammaZ:')
        print(y_params[0][1] / z_params[0][1])

        if update_PLL_freq:
            self.mdrec.lock_in.setDouble('/dev3714/pids/1/center', z_params[0][2])
            self.mdrec.lock_in.setDouble('/dev3714/pids/2/center', x_params[0][2])
            self.mdrec.lock_in.setDouble('/dev3714/pids/3/center', y_params[0][2])

        self.latest_parameters = {'channel_for_z_fit': channel_for_z_fit,
                                  'z_backwards_params': z_backwards_params,
                                  'z_backwards_cal_factor': z_backwards_cal_factor,
                                  'z_backwards_R_factor': z_backwards_R_factor,
                                  'z_backwards_size': z_backwards_size,
                                  'z_backwards_mass': z_backwards_mass,
                                  'z_params': z_params,
                                  'z_cal_factor' : z_cal_factor,
                                  'z_R_factor' : z_R_factor,
                                  'z_size': z_size,
                                  'z_mass' : z_mass,
                                  'x_params': x_params,
                                  'x_cal_factor' : x_cal_factor,
                                  'x_R_factor': x_R_factor,
                                  'x_size': x_size,
                                  'x_mass': x_mass,
                                  'y_params': y_params,
                                  'y_cal_factor': y_cal_factor,
                                  'y_R_factor': y_R_factor,
                                  'y_size': y_size,
                                  'y_mass': y_mass}

        return (z_cal_factor, z_R_factor, z_size, z_mass,
                x_cal_factor, x_R_factor, x_size, x_mass,
                y_cal_factor, y_R_factor, y_size, y_mass)

    def run_calibration_measurement_beam(self, z_f0=58e3, z_fwhm=2e3, z_window=35e3, data_idx=-1,
                        x_f0=154e3, x_fwhm=2e3, x_window=30e3, y_f0=191e3, y_fwhm=2e3, y_window=30e3, plot_fit=True,
                        channel_for_z_fit='x'):
        """
        Runs calibration of measured data on measurement QPD.
        :param z_f0: float, optional
            Guess of resonance frequency/2pi for Z. Defaults to 58e3.
        :param z_fwhm: float, optional
            Guess of the damping/2pi of the Z mode. Defaults to 2e3.
        :param z_window: float, optional
            Width of spectral window used to fit the Z mode. Defaults to 35e3.
        :param data_idx: int, optional
            Index corresponding to the measurements that needs to be calibrated.
            Defaults to -1 (last measurement).
        :param x_f0: Same as its Z analogous.
            Defaults to 154e3.
        :param x_fwhm: Same as its Z analogous.
            Defaults to 2e3.
        :param x_window: Same as its Z analogous.
            Defaults to 30e3.
        :param y_f0: Same as its Z analogous.
            Defaults to 191e3.
        :param y_fwhm: Same as its Z analogous.
            Defaults to 2e3.
        :param y_window: Same as its Z analogous.
            Defaults to 30e3.
        :param plot_fit: bool, optional,
            If True, it plots the results of the fit. Defaults to True.
        :param channel_for_z_fit: str, optional
            Which transversal channel must be used for fitting the Z peak, 'x' or 'y'.
            Defaults to 'x', but it should be adjusted depending on the quality of the signal.
        :return: Returns values of the fit: a tuple whose components are the Z calibration factor, the Z R-factor,
            diameter of the particle along Z, mass of the particle along Z, and so on for X and Y modes as well.
        """

        wave_nodepath = [j for j in self.data_meas_qpd[data_idx].keys() if 'dev' in j][0]

        dt = self.data_meas_qpd[data_idx][wave_nodepath][0][0]['dt']
        f = np.linspace(0, self.samp_rate / 2, self.data_meas_qpd[data_idx][wave_nodepath][-1][0]['totalsamples'])
        x_psd = self.data_meas_qpd[data_idx][wave_nodepath][-1][0]['wave'][0]
        y_psd = self.data_meas_qpd[data_idx][wave_nodepath][-1][0]['wave'][1]
        mean_temperature = self.temps[data_idx]
        std_temperature = 0.1 * mean_temperature
        pressure_std = 0.1 * self.pr[data_idx]

        pr = self.pr[data_idx]

        if channel_for_z_fit == 'y':
            z_params = fit_psd(y_psd, f, guess_f0=z_f0, guess_fwhm=z_fwhm, fit_window=z_window, plot_fit=plot_fit)
        elif channel_for_z_fit == 'x':
            z_params = fit_psd(x_psd, f, guess_f0=z_f0, guess_fwhm=z_fwhm, fit_window=z_window, plot_fit=plot_fit)
        else:
            raise Exception('Variable ''channel_for_z_fit'' can only be ''x'' or ''y''.')

        z_cal_factor, z_R_factor, z_size, z_mass = calibrate(z_params, (mean_temperature, std_temperature),
                                                             (pr, pressure_std))
        x_params = fit_psd(x_psd, f, guess_f0=x_f0, guess_fwhm=x_fwhm, fit_window=x_window, plot_fit=plot_fit)
        x_cal_factor, x_R_factor, x_size, x_mass = calibrate(x_params, (mean_temperature, std_temperature),
                                                             (pr, pressure_std))
        y_params = fit_psd(y_psd, f, guess_f0=y_f0, guess_fwhm=y_fwhm, fit_window=y_window, plot_fit=plot_fit)
        y_cal_factor, y_R_factor, y_size, y_mass = calibrate(y_params, (mean_temperature, std_temperature),
                                                             (pr, pressure_std))

        print("Z parameters:")
        print("Resonance frequency: {:g} kHz".format(z_params[0][2] * 1e-3))
        print("Diameter: {:.1f} +/- {:1f} nm\n\n".format(2 * z_size[0] * 1e9, 2 * z_size[1] * 1e9))

        print("X parameters:")
        print("Resonance frequency: {:g} kHz".format(x_params[0][2]*1e-3))
        print("Diameter: {:.1f} +/- {:1f} nm\n\n".format(2*x_size[0]*1e9,2*x_size[1]*1e9))

        print("Y parameters:")
        print("Resonance frequency: {:g} kHz".format(y_params[0][2] * 1e-3))
        print("Diameter: {:.1f} +/- {:1f} nm\n\n".format(2 * y_size[0] * 1e9, 2 * y_size[1] * 1e9))

        print('GammaX/2pi, GammaY/2pi, GammaZ/2pi (kHz):')
        print(x_params[0][1]/2/np.pi/1e3, y_params[0][1]/2/np.pi/1e3, z_params[0][1]/2/np.pi/1e3)
        print('GammaX/GammaY:')
        print(x_params[0][1] / y_params[0][1])
        print('GammaY/GammaX:')
        print(y_params[0][1] / x_params[0][1])
        print('GammaY/GammaZ:')
        print(y_params[0][1] / z_params[0][1])

        return (z_cal_factor, z_R_factor, z_size, z_mass,
                x_cal_factor, x_R_factor, x_size, x_mass,
                y_cal_factor, y_R_factor, y_size, y_mass)

    def full_characterization(self, pr):
        """
        Runs the full characterization, which includes recording data, saving and plotting (if enabled),
        and calibrating.
        :param pr: float,
            Pressure in mbar at the time of detection.
        :return: the result of the calibration (see run_calibration method).
        """
        self.record_data(pr)
        if self.saving:
            self.save_measurements()
        if self.plotting:
            self.plot_measurements()
        return self.run_calibration()

    def calibrate_charge_mass_ratio(self, dev='dev4968', tone_detuning=3e3, filter_bandwidth=10.0, Vdrive=2.0,
                                    detector='forwards'):
        """
        Adapted slightly function written by Titta.
        1) this routine will use the oscillator and demodulator 1 of the specified device
        2) this routine assumes the solid state switch TTL is controlled by the aux out 4 of dev 3714

        :param dev: str, optional
            Device used for the demodulation. Defaults to 'dev4968'.
        :param tone_detuning: float, optional
            frequency detuning (in Hz) of the calibration tone. Defaults to 3e3.
        :param filter_bandwidth: float, optional,
            bandwidth (in Hz) of the demodulator. Defaults to 10.
        :param Vdrive: float, optional
            is the peak amplitude of the voltage applied to the endcap electrodes. Defaults to 2.
        """
        mdrec = self.mdrec
        if self.latest_parameters is None:
            raise Exception('First a calibration routine needs to be executed.')
        if detector == 'forwards':
            if self.latest_parameters['channel_for_z_fit'] == 'x':
                adc_channel = 8
            elif self.latest_parameters['channel_for_z_fit'] == 'y':
                adc_channel = 9
        elif detector == 'backwards':
            adc_channel = 0
        else:
            raise Exception('Only allowed detectors are "{:s}" and "{:s}"'.format('backwards', 'forwards'))

        # Ensure not to burn the RF in of the switch
        if Vdrive > 5.0:
            Vdrive = 5.0
            warn('WARNING - to avoid damage to the SS switch input Vdrive has been set to 5.0 Vpk (highZ out setting)')

        # Obtain current setting for Demodulator 1 in order to set them back to the original value after the characterization
        osc0_freq = mdrec.lock_in.getDouble('/{:s}/oscs/0/freq'.format(dev))
        dem0_oscselect = mdrec.lock_in.getInt('/{:s}/demods/0/oscselect'.format(dev))
        dem0_adcselect = mdrec.lock_in.getInt('/{:s}/demods/0/adcselect'.format(dev))
        dem0_timeconstant = mdrec.lock_in.getDouble('/{:s}/demods/0/timeconstant'.format(dev))

        # Set up some demod values
        cf_Vecz = 57.0  # V0/m the conversion factor between applied voltage on the C7 endcap and the resulting Ez-field
        freq_z = self.latest_parameters['z_params'][0][2]
        freq_demod = freq_z + tone_detuning  # Hz
        Tmeas_dem = 13.0 / filter_bandwidth  # s
        lineC7_loss = 0.451  # propagation loss from the MFLI out through the SS switches to the endcap electrode line input C7.

        # Set up oscillator 1 freq
        mdrec.lock_in.setDouble('/{:s}/oscs/0/freq'.format(dev), freq_demod)

        # Set up the demodulation recorders
        mdrec.config_demods(dev, 0, {'oscselect': 0, 'freq': freq_demod, 'adcselect': adc_channel, 'harmonic': 1,
                                     'order': 4, 'filter3dB': filter_bandwidth, 'rate': filter_bandwidth * 113, 'phaseshift': 0,
                                     'enable': 1})

        # Setup list of demod traces to record
        mdrec.set_demod_list({'synchr_cTone': (dev, 0)})

        # Set oscillator 0 to output voltage and set range to 10V and amplitude to requested value
        mdrec.lock_in.setDouble('/{:s}/sigouts/0/range'.format(dev), 10)
        mdrec.lock_in.setDouble('/{:s}/sigouts/0/amplitudes/0'.format(dev), Vdrive)
        mdrec.lock_in.setInt('/{:s}/sigouts/0/enables/0'.format(dev), 1)
        mdrec.lock_in.setInt('/{:s}/sigouts/0/on'.format(dev), 1)

        # Turn on the SS switch
        enable_linear_feedback(mdrec, 1)

        # Acquire time-trace and compute average demR value
        cTone_data = mdrec.record_timtrace(Tmeas_dem)
        cTone_demR = np.mean(np.abs(cTone_data['synchr_cTone']['trace']))  # V
        cTone_demTheta = 180.0 * np.mean(np.angle(cTone_data['synchr_cTone']['trace'])) / np.pi  # degs

        print('Average demR =', cTone_demR * 1.0e6, " (uV)")
        print('Average demTheta =', cTone_demTheta, " (deg)")

        # Turn off the SS switch
        mdrec.lock_in.setDouble('/dev3714/auxouts/3/offset', 0.0)

        # turning off the drive and restore to default the MFLI output and osc0 - dem0 settings
        mdrec.lock_in.setInt('/{:s}/sigouts/0/on'.format(dev), 0)
        mdrec.lock_in.setInt('/{:s}/sigouts/0/enables/0'.format(dev), 0)
        mdrec.lock_in.setDouble('/{:s}/sigouts/0/amplitudes/0'.format(dev), 0)
        mdrec.lock_in.setDouble('/{:s}/sigouts/0/range'.format(dev), 1)

        mdrec.lock_in.setInt('/{:s}/demods/0/oscselect'.format(dev), dem0_oscselect)
        mdrec.lock_in.setInt('/{:s}/demods/0/adcselect'.format(dev), dem0_adcselect)
        mdrec.lock_in.setDouble('/{:s}/demods/0/timeconstant'.format(dev), dem0_timeconstant)
        mdrec.lock_in.setDouble('/{:s}/oscs/0/freq'.format(dev), osc0_freq)

        # using the recorded value calculate the charge to mass ratio

        if detector == 'forwards':
            cfactor_COMz = self.latest_parameters['{:s}_cal_factor'.format(self.latest_parameters['channel_for_z_fit'])]
        else:
            cfactor_COMz = self.latest_parameters['z_backwards_cal_factor']

        if detector == 'forwards':
            damping = self.latest_parameters['z_params'][0][1]/2/np.pi/1e3
        else:
            damping = self.latest_parameters['z_backwards_params'][0][1]/2/np.pi/1e3

        cm_ratio = np.sqrt(2.0) * (cTone_demR / cfactor_COMz[0]) * (2 * np.pi) ** 2 * np.sqrt(
            (freq_z ** 2 - freq_demod ** 2)**2 + freq_demod**2 * damping**2 ) / (cf_Vecz * Vdrive * lineC7_loss)

        print('Charge to mass ratio =', cm_ratio, "C/kg")
        self.latest_cm_ratio = cm_ratio

    def eval_pars_PT(self, freq_RFdrive, value_Vec, value_Vrf, is_symmRFdrive=False):
        """
        Written by Titta.
        Function that estimates the expected frequencies given the characterization of the charge to mass ratio.
        :param freq_RFdrive: float,
            Frequency (in Hz) or the RF tone applied.
        :param value_Vec: float,
            DC voltage applied along endcap electrodes.
        :param value_Vrf: float,
            Amplitude of RF tone applied.
        :param is_symmRFdrive: bool, optional
            Whether the RF voltage is applied to both electrode pairs (True) or just one (False).
            Defaults to False.
        """

        if self.latest_cm_ratio is None:
            raise Exception('First the charge to mass ratio must be estimated!')

        value_Cmratio = self.latest_cm_ratio

        value_rfGain = 220.0  # The RF amplifier gain setting

        dV2pars_DC = np.array(
            [-425315.0, -423276.0, 844375.0])  # Electrostatic potential curvature for endcap electrodes at RF null

        if is_symmRFdrive:
            dV2pars_RF = np.array([2.6805e7, -2.6807e7,
                                   -3292.28])  # Electrostatic potential curvature for rf electrodes at RF null asymm drive
        else:
            dV2pars_RF = np.array([1.36152e7, -1.31918e7,
                                   -423942.0])  # Electrostatic potential curvature for rf electrodes at RF null symm drive

        # compute the a and q reduced parameters for the Mathieu equation j=[u,v,z]
        aj_pars = (4.0 * value_Cmratio * value_Vec * dV2pars_DC) / (2.0 * np.pi * freq_RFdrive) ** 2
        qj_pars = (2.0 * value_Cmratio * value_Vrf * dV2pars_RF * value_rfGain) / (2.0 * np.pi * freq_RFdrive) ** 2

        # ratio of the in plane and longitudinal a-q parameters to determine the joint stability plot
        qzu_ratio = np.abs(qj_pars[2] / qj_pars[0])
        azu_ratio = np.abs(aj_pars[2] / aj_pars[0])

        # compute whether the solution is stable and the expected secular frequencies
        mu_pars = eigv_PT(qj_pars, aj_pars)

        check_SM_stability = np.abs(np.real(mu_pars))
        values_SM_frequency = np.abs(np.imag(mu_pars)) * (freq_RFdrive / 2.0)

        if any(item > 1.0e-5 for item in check_SM_stability):
            print('WARNING - The secular dynamics will be unstable, try a different endcap voltage \n')

        else:
            print('OK - Secular motion is stable.')
            print('Expected secular frequncies: (u,v,z) = ', values_SM_frequency / 1.0e3, ' kHz \n')

        # Plot the stability region for this type of particle

        dx = np.linspace(0, 1.0, 500)
        dy = np.logspace(-4, 0, 500)
        x, y = np.meshgrid(dx, dy)

        fig = plt.figure(figsize=(3.14, 2.5), frameon=True, dpi=160)
        ax = fig.add_subplot(111)

        im = ax.imshow(((np.abs(np.real(eigv_PT(x, -y))) < 1.0e-5) & (
                    np.abs(np.real(eigv_PT(0.031 * x, 2.0 * y))) < 1.0e-5)).astype(int),
                       extent=(x.min(), x.max(), y.min(), y.max()), origin="lower", cmap="Greys", aspect=0.3)

        ax.scatter(x=np.abs(qj_pars[0]), y=np.abs(aj_pars[0]), c='r', s=20)
        ax.set_yscale('log')

        set_ax(ax, fs=7, xlabel='Q (Vrf)', ylabel='A (Vec)', grid_alpha=0.4)
        plt.tight_layout()
        # plt.xlabel('Q (Vrf)')
        # plt.ylabel('A (Vec)')

        plt.show()

        return values_SM_frequency
