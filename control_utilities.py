import os
from threading import Thread
from warnings import warn
try:
    import zhinst.ziPython as ziPython
except:
    import zhinst.core as ziPython
from .cryolev.demodulation_recorder.demodulation_recorder import zhinst_demod_recorder
from .cryolev.experiment_monitor.drivers.zhinst_monitor import zhinst_monitor
from .cryolev.demodulation_recorder.utils import *
from .cryolev.experiment_monitor.monitor.h5_saver import h5_saver as Logger
try:
    from zhinst import utils as zhutl
except:
    warn('Could not manage to import zhinst.')
import h5py
from .cryolev.experiment_monitor.drivers.Thyra import measure
import datetime
import socket
import numpy as np
import time
from .device.nidaq7852R.apirio_8channels import DaqManager

# these will become default parameters for the PLLFrequencyUpdater __init__
search_freqs_default = {'z': [50e3, 70e3],
                        'x': [145e3, 165e3],
                        'y': [185e3, 205e3]}


# updating the frequencies of the MFLI device used for PLL
def set_pll_freq(mdrec, dev, axis, pll_freq):
    pid_idx = {'z': 1, 'x': 2, 'y': 3}[axis]
    mdrec.lock_in.setDouble('/%s/pids/%i/center' % (dev, pid_idx), pll_freq)


# find index corresponding to minimum of a function
def find_ind(tar, tval):
    """
    Find index in axfrray
    :param tar: array
    :param tval: value for which the index has to be found
    """
    return np.where(abs(tar - tval) == np.min(abs(tar - tval)))[0][0]


# returns the power of the trapping beam (as measured in V from a sampled portion)
def trap_power(zi):
    return zi.getAuxIns('dev4968')[1]


# function that switches the TTL-based analog switch that brings the feedback signal to the particle
def switch_feedback(lock_in, state, el_feedback_switch_auxindex=3, el_feedback_switch_device='dev4968'):
    if state in [0, 1]:
        lock_in.setDouble('/%s/auxouts/%i/offset' % (el_feedback_switch_device, el_feedback_switch_auxindex), state * 5)
    else:
        raise Exception('State must be 0 or 1, not %f' % state)


# function that recenters the Aux output that controls the piezo mirror that, in turn, locks the homodyne LO
def reset_pi_loop(lock_in, pi_device='dev3714', pi_index=0, pi_reset_value=4.0):
    # first, disable the PI loop
    lock_in.setInt('/%s/pids/%i/enable' % (pi_device, pi_index), 0)
    # This only works of the PI output is an auxiliary chanel!!!
    # Which one is it?
    pi_output_aux_channel = lock_in.getInt('/%s/pids/%i/outputchannel' % (pi_device, pi_index))

    # finally, set the aux offset to the inital value.
    lock_in.setDouble('/%s/auxouts/%i/offset' % (pi_device, pi_output_aux_channel), pi_reset_value)

    # wait a bit and enable the pi loop.
    time.sleep(0.4)
    lock_in.setInt('/%s/pids/%i/enable' % (pi_device, pi_index), 1)
    time.sleep(0.1)


class PLLFrequencyUpdater(Thread):
    
    def __init__(self, w, toggle, spectrum_toggle, axes_widgets, range_widgets,
                 desired_updates='xyz', save_spectra=True, search_freqs=search_freqs_default,
                 logging=True, logfile='frequency_update_log.txt',
                 data_server_ip='10.144.56.95', attoDry_monitor_path='',
                 folder_storage='PLL_updates', folder_spectra_storage='spectra',
                 dt0=300, dt0_spectra=20, T_check=3, T_average=30, update_z_search_range=False,
                 search_freq_width=5e3, samp_rate=3.75e6, pwr_two=True, T=0.01, num_averages=20, mode=3,
                 dev='dev4968', inputselect=(0, 1), inputenable=(1, 0), monitor_power=True, use_varmonitor=False,
                 base_path=os.path.join('..', 'data', 'log'), use_base_path=True):
        """
        Class that takes care of the frequency update of the PLLs that cool motion along the three axes.
        It is a child class of threading.Thread, and we have overridden the run method in such a way
        that the update runs as a thread instead of blocking the execution of the main notebook.
        The methods and properties of this class are built in such a way that they automatically take
        care of logging and retrieving the relevant information, and of updating the relevant widgets.
        ----------------------------------------------------------------------------------
        :param w: ipython widget,
            The output of any update or log message is displaced on w.value
        :param toggle: ipython widget,
            checkbox that controls whether the updater instance is running or not.
        :param spectrum_toggle: ipython widget,
            checkbox that control whether to save spectra or not.
        :param axes_widgets: list of ipython widgets,
            each of them refer to one of the three axes (x, y, z) and whether to update
            their frequency values.
        :param range_widgets: list of ipython widgets,
            each of them displays the current search range corresponding to each motional axis (x, y, z).
        :param desired_updates: str, optional
            indication of which of the frequencies should be updated. Defaults to 'xyz' (all of them).
        :param save_spectra: bool, optional
            whether to save or not the spectra. Defaults to True
        :param search_freqs: dict, optional
            initial search range for the axes. Defaults to search_freqs_default (shown above).
        :param logging: bool, optional
            whether to log all the operations and updates of the instance in a separate file.
            Defaults to True.
        :param logfile: str, optional
            Name of the file (or relative path from base_path is use_base_path is True) where to keep
            the logging of all the actions. Defaults to 'frequency_update_log.txt.
        :param data_server_ip: str, optional
            IP address from which we can connect to the MFLI machines. Defaults to 10.144.56.95
        :param attoDry_monitor_path: str, optional
            relative path (from base_path if use_base_path is True) where the instance of the class
            can find the information stored by the attodry_client regarding temperatures and pressures.
            Defaults to '', in other words the base_path is supposed to contain already everything.
        :param folder_storage: str, optional
            folder where the frequency updates are kept, once again relative to the base_path.
            Defaults to 'PLL_updates'.
        :param folder_spectra_storage: str, optional
            folder where the saved spectra are saved (if spectrum_toggle.value is True).
            Defaults to 'spectra', which is relative to the base_path.
        :param dt0: float, optional
            Number of seconds before recentering the search ranges. Defaults to 300 (5 minutes).
        :param dt0_spectra: float, optional
            Number of seconds before saving the next spectrum (if spectrum_toggle.value is True).
            Defaults to 20.
        :param T_check: float, optional
            Number of seconds between one spectrum acquisition and the next. Defaults to 3.
        :param T_average: float, optional
            Number of seconds used in the averaging of the frequency values. Defaults to 30.
        :param update_z_search_range: bool, optional
            Whether to update the frequency range for the Z motion (which is typically isolated enough).
            Defaults to False.
        :param search_freq_width: float, optional
            How wide should be the frequency search range around each axis.
            Defaults to 5e3.
        :param samp_rate: float, optional
            Sampling rate (in Hz) used for the spectra acquisition.
            Defaults to 3.75 MHz.
        :param pwr_two: bool, optional
            Whether to approximate the length of the trajectory such that the number of samples
            is a power of two (faster FFT). Defaults to True.
        :param T: float, optional
            time duration of the traces acquired (in seconds). Defaults to 10 ms.
        :param num_averages: int, optional
            number of spectra used for the averaging before choosing the next frequency range.
        :param mode: int (either 1 or 3), optional
            whether the MFLI acquires directly time domain traces (1) or frequency domain traces (3).
            Defaults to 3
        :param dev: str (either dev3714 or dev4968), optional
            choose the MFLI instrument used for the frequency updates. Defaults to dev4968.
        :param inputselect: tuple of int, optional
            choose which channels are being monitored on the two channels of the MFLI scope.
            Defaults to (0, 1).
        :param inputenable: tuple of integers, optional
            which input acquisition should be enabled. Defaults to (1, 0).
        :param monitor_power: bool, optional
            whether to record the power of the trapping beam as well.
            Defaults to True.
        :param use_varmonitor: bool, optional
            comes from a previous version that was connected to a Redpitaya as well and was
            choosing which input to use depending on the variance of the signal.
            Defaults to False, and it has not been implemented yet, so setting to True avails to
            nothing.
        :param base_path: str, optional
            the relative path where to save all the log files. Defaults to os.path.join('..', 'data', 'log').
        :param use_base_path: bool, optional
            Whether to use base_path as a starting point for all other files given as input parameters.
            Defaults to True.
        """

        Thread.__init__(self)
        self.base_path = base_path
        if use_base_path:
            self.logfile = os.path.join(base_path, logfile)
            self.attoDry_monitor_path = os.path.join(base_path, attoDry_monitor_path)
            self.folder_spectra_storage = os.path.join(base_path, folder_spectra_storage)
            self.folder_storage = os.path.join(base_path, folder_storage)
        else:
            self.logfile = logfile
            self.attoDry_monitor_path = attoDry_monitor_path
            self.folder_storage = folder_storage
            self.folder_spectra_storage = folder_spectra_storage
        time_meas = time.strftime('%y%m%d-%H%M%S', time.localtime())
        self.fn = os.path.join(self.folder_storage, 'pll_updates_{:s}.h5'.format(time_meas))
        self.data_server_ip = data_server_ip
        self.w = w
        self.toggle = toggle
        self.spectrum_toggle = spectrum_toggle
        self.axes_widgets = axes_widgets
        self.range_widgets = range_widgets
        self.logging = logging
        self._desired_updates = None
        self.desired_updates = desired_updates
        self._save_spectra = None
        self.save_spectra = save_spectra
        self.search_freqs = search_freqs
        self.dt0 = dt0 # [s] How many seconds between recentering the PLLs ranges
        self.dt0_spectra = dt0_spectra # [s] How many seconds between saving the spectra to file
        self.T_check = T_check # [s] How many seconds between acquiring a new spectrum
        self.T_average = T_average # [s] How many seconds to use for averaging frequencies.
        self.update_z_search_range = update_z_search_range
        self.search_freq_width = search_freq_width
        self.samp_rate = samp_rate # [Sa/s] scope sampling rate
        self.pwr_two = pwr_two # If True, round the number of samples to the closest power of 2
        self.T = T # [s] Acquisition length
        self.num_averages = num_averages # Averaging weight in the exp. moving average
        self.mode = mode # 1=Time, 3=FFT
        self.dev = dev # Acquisition machine
        self.inputselect = inputselect # 0=Signal input 1, 8=Aux in 1 Ch 1
        self.inputenable = inputenable
        self.monitor_power = monitor_power
        self.use_varmonitor = use_varmonitor

    def run(self):
        """
        Function invoked when using the start method of the instance of this class.
        It first opens an instance to the MFLI and then runs the frequency update routine.
        """
        mdrec = zhinst_demod_recorder(self.data_server_ip, devtype='MFLI')
        zimon = zhinst_monitor.zhinst_monitor(self.data_server_ip)
        self.update_routine(mdrec, zimon)

    def update_routine(self, mdrec, zimon):
        """
        :param mdrec: instance of zhinst_demod_recorder
            instance that can communicate with the MFLI
        :param zimon: instance of zhinst_monitor
            used to monitor the trapping power of self.monitor_power is True.
        """
        config_scope_module(mdrec, mode=self.mode, averages=self.num_averages, history=0)
        mdrec.lock_in.sync()
        t0_counter = time.time()
        t0_spectra_counter = time.time()
        while True:
            if self.toggle.value:
                # Acquire PSD
                config_scope_settings(mdrec, dev=self.dev, samp_rate=self.samp_rate, T=self.T,
                                      channels=self.inputselect, enables=self.inputenable,
                                      pwr_two=self.pwr_two, bwlimit=(1, 1))
                data_psd = get_data_scope(mdrec, dev=self.dev, num_records=self.num_averages, verbose=False)
                mdrec.lock_in.setInt('/{:s}/scopes/0/enable'.format(self.dev), 1)

                # Define frequency axis and psd
                N = data_psd['/{:s}/scopes/0/wave'.format(self.dev)][-1][0]['totalsamples']
                df = 1 / (2 * N * data_psd['/{:s}/scopes/0/wave'.format(self.dev)][-1][0]['dt'])
                freq = np.arange(0, N * df, df)
                psd = data_psd['/{:s}/scopes/0/wave'.format(self.dev)][-1][0]['wave'][0]
                time_last_psd = datetime.datetime.now()
                
                # Average last acquisition
                if time.time() - t0_counter >= self.dt0:
                    t0_counter = time.time()
                    with h5py.File(self.fn, 'r') as hf:
                        fx_mean = np.median(hf["x"][-int(self.T_average / self.T_check):])
                        fy_mean = np.median(hf["y"][-int(self.T_average / self.T_check):])
                        fz_mean = np.median(hf["z"][-int(self.T_average / self.T_check):])
                    new_search_freqs = {}
                    if fy_mean - self.search_freq_width <= fx_mean + self.search_freq_width:
                        new_search_freqs['x'] = [fx_mean - self.search_freq_width, (fx_mean + fy_mean) / 2 - 0.5e3]
                        new_search_freqs['y'] = [(fx_mean + fy_mean) / 2 + 0.5e3, fy_mean + self.search_freq_width]
                    else:
                        new_search_freqs['x'] = [fx_mean - self.search_freq_width, fx_mean + self.search_freq_width]
                        new_search_freqs['y'] = [fy_mean - self.search_freq_width, fy_mean + self.search_freq_width]
                    if self.update_z_search_range:
                        new_search_freqs['z'] = [fz_mean - self.search_freq_width, fz_mean + self.search_freq_width]
                    self.search_freqs = new_search_freqs

                # Extracting acquisition time and frequencies of peaks
                data = {'time': [], 'x': [], 'y': [], 'z': []}
                #time_last_psd = zhutl.systemtime_to_datetime(
                    #data_psd['/dev4968/scopes/0/wave'][-1][0]['header']['systemtime'][0])
                #print(time_last_psd.timestamp())
                data['time'].append(time_last_psd.timestamp())
                for axis in 'zxy':
                    # Find frequency of highest peak
                    sel = (freq > self.search_freqs[axis][0]) * (freq < self.search_freqs[axis][1])
                    ind_peak = np.argmax(psd[sel])
                    data[axis].append(freq[sel][ind_peak])
                    # Comment if you do not want to update the frequency on the instrument
                    # Set PLL center frequency
                    if axis in self.desired_updates:
                        set_pll_freq(mdrec, 'dev3714', axis, data[axis][-1])

                self.print_update('z={:g}, x={:g}, y={:g}'.format(
                    data['z'][-1] / 1e3, data['x'][-1] / 1e3, data['y'][-1] / 1e3))

                # Appending to file
                if not os.path.exists(self.fn):
                    with h5py.File(self.fn, 'w') as hf:
                        hf.create_dataset("time", data=data['time'], maxshape=(None,))
                        hf.create_dataset("x", data=data['x'], maxshape=(None,))
                        hf.create_dataset("search_x", data=np.array([self.search_freqs['x']]), maxshape=(None, 2))
                        hf.create_dataset("y", data=data['y'], maxshape=(None,))
                        hf.create_dataset("search_y", data=np.array([self.search_freqs['y']]), maxshape=(None, 2))
                        hf.create_dataset("z", data=data['z'], maxshape=(None,))
                        hf.create_dataset("search_z", data=np.array([self.search_freqs['z']]), maxshape=(None, 2))
                else:
                    with h5py.File(self.fn, 'a') as hf:
                        hf["time"].resize((hf["time"].shape[0] + len(data['time'])), axis=0)
                        hf["time"][-len(data['time']):] = data['time']
                        hf["x"].resize((hf["x"].shape[0] + len(data['x'])), axis=0)
                        hf["x"][-len(data['x']):] = data['x']
                        hf["search_x"].resize((hf["search_x"].shape[0] + np.array([self.search_freqs[
                                                                                       'x']]).shape[0]), axis=0)
                        hf["search_x"][-np.array([self.search_freqs['x']]).shape[0]:, :] = np.array([
                            self.search_freqs['x']])[0]
                        hf["y"].resize((hf["y"].shape[0] + len(data['y'])), axis=0)
                        hf["y"][-len(data['y']):] = data['y']
                        hf["search_y"].resize((hf["search_y"].shape[0] + np.array([self.search_freqs[
                                                                                       'y']]).shape[0]), axis=0)
                        hf["search_y"][-np.array([self.search_freqs['y']]).shape[0]:, :] = np.array([
                            self.search_freqs['y']])[0]
                        hf["z"].resize((hf["z"].shape[0] + len(data['z'])), axis=0)
                        hf["z"][-len(data['z']):] = data['z']
                        hf["search_z"].resize((hf["search_z"].shape[0] + np.array([self.search_freqs[
                                                                                       'z']]).shape[0]), axis=0)
                        hf["search_z"][-np.array([self.search_freqs['z']]).shape[0]:, :] = np.array([
                            self.search_freqs['z']])[0]

                        # measuring thyracont pressure
                        thyra_monitor_fn = sorted([
                            j for j in os.listdir(self.attoDry_monitor_path) if 'thyra' in j])[-1]
                        with h5py.File(os.path.join(self.attoDry_monitor_path, thyra_monitor_fn), 'r') as f:
                            thyra_data = np.array(f['data'])
                        pressure = thyra_data[-10:, 1].mean()

                        # measuring 4K temperature
                        attoDry_monitor_fn = sorted([
                            j for j in os.listdir(self.attoDry_monitor_path) if 'attoDRY800' in j])[-1]
                        with h5py.File(os.path.join(self.attoDry_monitor_path, attoDry_monitor_fn), 'r') as f:
                            attoDRY_data = np.array(f['data'])
                        T_4K = attoDRY_data[-10:, 2]

                        # Save spectra
                        if self.save_spectra and (time.time() - t0_spectra_counter >= self.dt0_spectra):
                            t0_spectra_counter = time.time()
                            fn_spectra = os.path.join(self.folder_spectra_storage,
                                                      'homodyne_spectrum_{:s}.h5'.format(
                                time_last_psd.strftime('%y%m%d-%H%M%S')))
                            with h5py.File(fn_spectra, 'w') as hf:
                                hf.create_dataset("psd", data=psd)
                                hf["psd"].attrs["df"] = freq[1]
                                hf["psd"].attrs["time"] = time_last_psd.strftime('%y%m%d-%H%M%S')
                                if self.monitor_power:
                                    hf["psd"].attrs["trap_power"] = trap_power(zimon)
                                hf["psd"].attrs["pressure"] = pressure
                                hf["psd"].attrs["T_4K"] = T_4K
                                hf["psd"].attrs["samp_rate"] = self.samp_rate
                                hf["psd"].attrs["search_freqs"] = [self.search_freqs['x'], self.search_freqs['y'],
                                                                   self.search_freqs['z']]
                                hf["psd"].attrs["center_freqs"] = [data['x'][-1], data['y'][-1], data['z'][-1]]

                            if self.use_varmonitor:
                                with h5py.File(os.path.join(
                                        self.attoDry_monitor_path, 'signal_std.h5'), 'w') as varmonitor:
                                    varmonitor.create_dataset("std", data=np.sqrt(np.sum(psd) * df))
                time.sleep(self.T_check)
            else:
                time.sleep(self.T_check)


    @property
    def folder_storage(self):
        return self._folder_storage

    @folder_storage.setter
    def folder_storage(self, foldername):
        if not os.path.exists(foldername):
            os.makedirs(foldername)
            print('Created folder for PLL updates.')
        self._folder_storage = foldername

    @property
    def folder_spectra_storage(self):
        return self._folder_spectra_storage

    @folder_spectra_storage.setter
    def folder_spectra_storage(self, foldername):
        if not os.path.exists(foldername):
            os.makedirs(foldername)
            print('Created folder for saving spectra.')
        self._folder_spectra_storage = foldername

    @property
    def search_freqs(self):
        return self._search_freqs
    
    @search_freqs.setter
    def search_freqs(self, search_freqs):
        self._search_freqs = search_freqs
        dic_widgets = {'x': self.range_widgets[0], 'y': self.range_widgets[1], 'z': self.range_widgets[2]}
        for axis in 'xyz':
            value_range = '{:.1f} kHz --- {:.1f} kHz'.format(search_freqs[axis][0]/1e3, search_freqs[axis][1]/1e3)
            dic_widgets[axis].value = value_range
    
    @property
    def save_spectra(self):
        return self._save_spectra
    
    @save_spectra.setter
    def save_spectra(self, save_spectra):
        save_spectra = bool(save_spectra)
        if save_spectra != self.save_spectra:
            self._save_spectra = save_spectra
            self.spectrum_toggle.value = save_spectra
            self.print_update('save_spectra set to ' + str(save_spectra) + '.')
        else:
            print('save_spectra already ' + str(save_spectra) + '!')
    
    @property
    def desired_updates(self):
        return self._desired_updates
        
    @desired_updates.setter
    def desired_updates(self, desired_updates):
        if desired_updates != self._desired_updates:
            axes = {'x': self.axes_widgets[0], 'y': self.axes_widgets[1], 'z': self.axes_widgets[2]}
            self._desired_updates = desired_updates
            for axis, w in axes.items():
                w.value = axis in desired_updates
            self.print_update('New desired_updates set to "{:s}".'.format(desired_updates))
        else:
            print('desired_updates already set to "{:s}".'.format(desired_updates))
    
    @property
    def logfile(self):
        return self._logfile
    
    @logfile.setter
    def logfile(self, logpath):
        path = os.path.join(*logpath.split(sep=os.sep)[:-1])
        if not os.path.exists(path):
            os.makedirs(path)
            print('Created logfile for PLL frequency update.')
        self._logfile = logpath
        
    def print_update(self, message):
        if self.logging:
            with open(self.logfile, mode='a') as logging:
                starting_time = time.strftime('%y%m%d-%H:%M:%S', time.localtime())
                logging.write(starting_time + ': ' + message + '\n')
        self.w.value = starting_time + ': ' + message
        
    def enable(self):
        if not self.toggle.value:
            starting_time = time.strftime('%y%m%d-%H:%M:%S', time.localtime())
            starting_message = 'Starting PLL frequency update at {:s}.\n'.format(starting_time)
            if self.logging:
                with open(self.logfile, mode='a') as logging:
                    logging.write(starting_message)
            self.w.value = starting_message
            self.toggle.value = True
        else:
            print('PLL frequency update is already running!')
        
    def disable(self):
        if self.toggle.value:
            ending_time = time.strftime('%y%m%d-%H:%M:%S', time.localtime())
            ending_message = 'PLL frequency update interrupted at {:s}.\n'.format(ending_time)
            if self.logging:
                with open(self.logfile, mode='a') as logging:
                    logging.write(ending_message)
            self.w.value = ending_message
            self.toggle.value = False
        else:
            print('PLL frequency update is not running anyway!')


class AttoDryMonitor(Thread):

    def __init__(self, cryostat, w_T4K, w_Tsamp, w_P, w_Pthyra, w_pump_rotations, w_toggle_monitor,
                 w_pump_valve, w_break_vacuum_valve, w_toggle_pump, w_is_cooling, w_is_exchanging,
                 logging=True, logpath=os.path.join('..', 'data', 'log'), T_update=1,
                 logfile='attodry_monitor_log.txt', skip_thyra=False):
        """
        :param cryostat: instance of cryo_control.attodry_client.attoDRYMonitorClient
        :param w_T4K: ipython widget,
            TextArea that displays the current 4K temperature
        :param w_Tsamp: ipython widget,
            TextArea that displays the current sample temperature
        :param w_P: ipython widget
            TextArea that displays the current pressure measured by the gauge of the AttoDry800
        :param w_Pthyra: ipython widget
            TextArea that displays the current pressure measured by the Thyracont gauge.
        :param w_pump_rotations: ipython widget
            TextArea that displays the current rotation rate of the turbo pump.
        :param w_toggle_monitor: ipython widget
            Checkbox that specifies whether the monitor (and hence the updates to the widgets) runs
        :param w_pump_valve: ipython widget
            Checkbox that specifies whether the pump valve is open (True) or closed (False).
        :param w_break_vacuum_valve: ipython widget
            Checkbox that specifies whether the break vacuum valve is open (True) or closed (False)
        :param w_toggle_pump: ipython widget
            Checkbox that specifies whether the pump is running (True) or not (False).
        :param w_is_cooling: ipython widget
            Checkbox that specifies whether the cryostat is currently reaching base temperature (True) or not
            (False).
        :param w_is_exchanging: ipython widget
            Checkbox that specifies whether the cryostat is currently running the exchange sample procedure (True)
            or not (False).
        :param logging: bool, optional
            Boolean variable that determines whether to log the actions performed on this instance or not.
            Defaults to True.
        :param logpath: str, optional
            Path to where the logging files for pressure and temperatures need to be allocated.
            Defaults to '../data/log', with respect to where the instance of this class is initialized.
        :param T_update: float, optional
            Number of seconds between one update an the next. Defaults to 1.
        :param logfile: str, optional
            Filename of the log that collects all the relevant actions run through this interface.
            Defaults to 'attodry_monitor_log.txt', which is with respect to self.logpath.
        :param skip_thyra: bool, optional
            If True, if does not update nor log the values of the Thyra cont gauge. Defaults to False.
        """

        Thread.__init__(self)
        self.atto_logger = None
        self.thyra_logger = None
        self.cryostat = cryostat
        self.w_T4K = w_T4K
        self.w_Tsamp = w_Tsamp
        self.w_P = w_P
        self.w_Pthyra = w_Pthyra
        self.w_pump_rotations = w_pump_rotations
        self.w_toggle_monitor = w_toggle_monitor
        self.w_pump_valve = w_pump_valve
        self.w_break_vacuum_valve = w_break_vacuum_valve
        self.w_toggle_pump = w_toggle_pump
        self.w_is_cooling = w_is_cooling
        self.w_is_exchanging = w_is_exchanging
        self.logging = logging
        self.logpath = logpath
        self.logfile = logfile
        self.atto_logfile = 'attoDRY800_monitor_' + datetime.datetime.now().strftime("%y%m%d_%H%M%S")+'.h5'
        self.thyra_logfile = 'thyra_measure_'+datetime.datetime.now().strftime("%y%m%d_%H%M%S")+'.h5'
        self.T_update = T_update
        self.skip_thyra = skip_thyra

    def enable(self):
        starting_time = time.strftime('%y%m%d-%H:%M:%S', time.localtime())
        starting_message = 'Starting AttoDryMonitor at {:s}.\n'.format(starting_time)
        if self.logging:
            with open(self.logfile, mode='a') as logging:
                logging.write(starting_message)
        self.w_toggle_monitor.value = True

    def disable(self):
        ending_time = time.strftime('%y%m%d-%H:%M:%S', time.localtime())
        ending_message = 'AttoDryMonitor interrupted at {:s}.\n'.format(ending_time)
        if self.logging:
            with open(self.logfile, mode='a') as logging:
                logging.write(ending_message)
        self.w_toggle_monitor.value = False

    def update_widgets(self):
        self.w_T4K.value = '{:.3f}'.format(self.cryostat.temperature4K)
        self.w_Tsamp.value = '{:.3f}'.format(self.cryostat.temperature_sample)
        self.w_P.value = '{:.3e}'.format(self.cryostat.pressure)
        if not self.skip_thyra:
            try:
                self.w_Pthyra.value = '{:.3e}'.format(self.cryostat.thyra_pressure)
            except:
                self.w_Pthyra.value = '-1'
        self.w_pump_rotations.value = '{:.3f}'.format(self.cryostat.turbo_pump_frequency)

        if self.logging and self.cryostat.is_pumping != self.w_toggle_pump.value:
            with open(self.logfile, mode='a') as logging:
                logging.write('Pump toggled at {:s}.\n'.format(
                    time.strftime('%y%m%d-%H:%M:%S', time.localtime())))
        self.w_toggle_pump.value = self.cryostat.is_pumping

        if self.logging and self.cryostat.is_pump_valve_open != self.w_pump_valve.value:
            with open(self.logfile, mode='a') as logging:
                logging.write('Pump valve toggled at {:s}.\n'.format(
                    time.strftime('%y%m%d-%H:%M:%S', time.localtime())))
        self.w_pump_valve.value = self.cryostat.is_pump_valve_open

        if self.logging and self.cryostat.is_break_vacuum_valve_open != self.w_break_vacuum_valve.value:
            with open(self.logfile, mode='a') as logging:
                logging.write('Break vacuum valve toggled at {:s}.\n'.format(
                    time.strftime('%y%m%d-%H:%M:%S', time.localtime())))
        self.w_break_vacuum_valve.value = self.cryostat.is_break_vacuum_valve_open

        if self.logging and self.cryostat.is_reaching_base_temperature != self.w_is_cooling.value:
            with open(self.logfile, mode='a') as logging:
                logging.write('Cooling toggled at {:s}.\n'.format(
                    time.strftime('%y%m%d-%H:%M:%S', time.localtime())))
        self.w_is_cooling.value = self.cryostat.is_reaching_base_temperature

        if self.logging and self.cryostat.is_exchanging_sample != self.w_is_exchanging.value:
            with open(self.logfile, mode='a') as logging:
                logging.write('Sample exchange toggled at {:s}.\n'.format(
                    time.strftime('%y%m%d-%H:%M:%S', time.localtime())))
        self.w_is_exchanging.value = self.cryostat.is_exchanging_sample

    def logging_values(self):
        tstamp = time.time()
        if not self.skip_thyra:
            try:
                self.thyra_logger.save_datapoints(np.array([[tstamp, self.cryostat.thyra_pressure]]))
            except:
                self.thyra_logger.save_datapoints(np.array([[tstamp, -1]]))
        self.atto_logger.save_datapoints(np.array([[tstamp, self.cryostat.pressure,
                                                    self.cryostat.temperature4K, self.cryostat.temperature_sample]]))

    def run(self):
        while True:
            if self.w_toggle_monitor.value:
                self.update_widgets()
                self.logging_values()
            else:
                pass
            time.sleep(self.T_update)

    @property
    def logpath(self):
        return self._logpath

    @logpath.setter
    def logpath(self, logpath):
        if not os.path.exists(logpath):
            os.makedirs(logpath)
            print('Created log folder for AttoDryMonitor.')
        self._logpath = logpath

    @property
    def logfile(self):
        return self._logfile

    @logfile.setter
    def logfile(self, filename):
        self._logfile = os.path.join(self.logpath, filename)

    @property
    def thyra_logfile(self):
        return self._thyra_logfile

    @thyra_logfile.setter
    def thyra_logfile(self, filename):
        columns = ['timestamp', 'Thyra Pressure (mbar)']
        self.thyra_logger = Logger(columns, os.path.join(self.logpath, filename))
        self._thyra_logfile = os.path.join(self.logpath, filename)

    @property
    def atto_logfile(self):
        return self._atto_logfile

    @atto_logfile.setter
    def atto_logfile(self, filename):
        columns = ['timestamp', 'Pressure (mbar)', '4Kstage Temp (K)', 'Sample Temp (K)']
        self.atto_logger = Logger(columns, os.path.join(self.logpath, filename))
        self._atto_logfile = os.path.join(self.logpath, filename)


class HomodyneLockController(Thread):
    
    def __init__(self, w, toggle, net_type='standard', logging=True, data_server_ip ='10.144.56.95',
                 logfile=os.path.join('..', 'data', 'log', 'safety_net_reports.txt'),
                 pi_device='dev3714', pi_index=0, pi_reset_value=4.0,
                 el_feedback_switch_device='dev3714', el_feedback_switch_auxindex=3, T_check=2,
                 safety_fraction=0.90, T_buffer=1):
        """
        Class that takes care of interrupting the cold damping and recentering the voltage of the
        signal that controls the piezo mirror used to lock the phase of the homodyne local oscillator.
        -------------------------------------------------------------------------
        :param w: ipython widget
            Text box where the log and useful information are displayed.
        :param toggle: ipython widget,
            Checkbox that determines whether the controller is running or not.
        :param net_type: str (either "standard" or "for cooling"), optional
            Two types of control are implemented. "Standard" means that the PI output is
            recentered and the cold damping turned off. "For cooling" means that after the
            "standard" operation, the object waits a time equal to T_buffer and then turns the
            cold damping back on. Defaults to "standard".
        :param logging: bool, optional
            Whether to automatically log all the relevant changes applied during the existence
            of this instance. Defaults to True.
        :param data_server_ip: str, optional
            IP address that can be used to connect to the MFLI instruments.
            Defaults to 10.144.56.95.
        :param logfile: str, optional
            filename where to log the data in case the logging parameter is True.
            Defaults to os.path.join('..', 'data', 'log', 'safety_net_reports.txt').
        :param pi_device: str (either dev3714 or dev4968), optional
            Chooses which of the two MFLI boxes takes care of the control.
            Defaults to dev3714.
        :param pi_index: int, optional
            Chooses which PI panel is used for the control. Defaults to 0.
        :param pi_reset_value: float, optional
            value where the output voltage should be recentered once the lock was lost.
            Defaults to 4V.
        :param el_feedback_switch_device: str (either dev3714 or dev4968), optional
            device that controls the electronic switch that (dis)connects the cold damping (from) to
            the electrodes around the particle.
            Defaults to dev3714.
        :param el_feedback_switch_auxindex: int, optional
            corresponding output Aux channel used to toggle the electronic switch.
            Defaults to 3.
        :param T_check: float, optional
            time duration (in seconds) between one check and another. Defaults to 2.
        :param safety_fraction: float (between 0 and 1), optional
            Specifies the fraction of output range beyond which the value is recentered.
            Defaults to 0.9 meaning that if the output value is within 10% of the margin of
            the output range, the recentering is triggered.
        :param T_buffer: float, optional
            This value should be smaller than T_check. It is only used for the net_type 'for cooldown',
            and it specifies the time (int seconds) after which the cold damping signal can be turned back on.
            Defaults to 1.
        """
        Thread.__init__(self)
        self.data_server_ip = data_server_ip
        self.w = w
        self.toggle = toggle
        self.w_net_type = net_type
        self.logfile = logfile
        self.logging = logging
        self.pi_device = pi_device
        self.pi_index = pi_index
        self.pi_reset_value = pi_reset_value
        self.el_feedback_switch_device = el_feedback_switch_device
        self.el_feedback_switch_auxindex = el_feedback_switch_auxindex
        self.T_check = T_check
        self.safety_fraction = safety_fraction
        self.T_buffer = T_buffer
        self.lock_in = None

    def run(self):
        lock_in = ziPython.ziDAQServer(self.data_server_ip, 8004, 5)
        lock_in.sync()
        self.control_routine(lock_in)

    def control_routine(self, lock_in):

        # control relay of Redpitaya (physically disconnect signal)
        switch_feedback(lock_in, 0, el_feedback_switch_auxindex=self.el_feedback_switch_auxindex,
                        el_feedback_switch_device=self.el_feedback_switch_device)
        reset_pi_loop(lock_in, pi_device=self.pi_device, pi_index=self.pi_index, pi_reset_value=self.pi_reset_value)
        while True:
            if self.net_type == 'standard':
                if self.toggle.value:
                    pi_center = lock_in.getDouble('/%s/pids/%i/center' % (self.pi_device, self.pi_index))
                    pi_lower = lock_in.getDouble('/%s/pids/%i/limitlower' % (self.pi_device, self.pi_index))
                    pi_upper = lock_in.getDouble('/%s/pids/%i/limitupper' % (self.pi_device, self.pi_index))

                    pi_current = lock_in.getDouble('/%s/pids/%i/value' % (self.pi_device, self.pi_index))
                    # print(pi_current)
                    if (pi_current - pi_center > self.safety_fraction * pi_upper) or (
                            pi_current - pi_center < self.safety_fraction * pi_lower):
                        message = 'PI out of range! Current value: {:.4f}. ' \
                                'Will switch off the electric feedback and reset PI loop.'.format(pi_current)
                        self.print_update(message)
                        switch_feedback(lock_in, 0, el_feedback_switch_auxindex=self.el_feedback_switch_auxindex,
                                        el_feedback_switch_device=self.el_feedback_switch_device)
                        reset_pi_loop(lock_in, pi_device=self.pi_device, pi_index=self.pi_index,
                                      pi_reset_value=self.pi_reset_value)
                        time.sleep(self.T_check)
                else:
                    time.sleep(self.T_check)
            elif self.net_type == 'for cooldown':
                if self.toggle.value:
                    pi_center = lock_in.getDouble('/%s/pids/%i/center' % (self.pi_device, self.pi_index))
                    pi_lower = lock_in.getDouble('/%s/pids/%i/limitlower' % (self.pi_device, self.pi_index))
                    pi_upper = lock_in.getDouble('/%s/pids/%i/limitupper' % (self.pi_device, self.pi_index))

                    pi_current = lock_in.getDouble('/%s/pids/%i/value' % (self.pi_device, self.pi_index))
                    # print(pi_current)
                    if (pi_current - pi_center > self.safety_fraction * pi_upper) or (
                            pi_current - pi_center < self.safety_fraction * pi_lower):
                        message = 'PI out of range! Current value: {:.4f}. ' \
                                  'Will switch off the electric feedback and reset PI loop.'.format(pi_current)
                        self.print_update(message)
                        switch_feedback(lock_in, 0, el_feedback_switch_auxindex=self.el_feedback_switch_auxindex,
                                        el_feedback_switch_device=self.el_feedback_switch_device)
                        reset_pi_loop(lock_in, pi_device=self.pi_device, pi_index=self.pi_index,
                                      pi_reset_value=self.pi_reset_value)
                        time.sleep(self.T_buffer)
                        switch_feedback(lock_in, 1, el_feedback_switch_auxindex=self.el_feedback_switch_auxindex,
                                        el_feedback_switch_device=self.el_feedback_switch_device)
                        time.sleep(self.T_check - self.T_buffer)
                else:
                    time.sleep(self.T_check)

    def enable(self):
        if not self.toggle.value:
            starting_time = time.strftime('%y%m%d-%H:%M:%S', time.localtime())
            starting_message = 'Starting homodyne lock control at {:s}.\n'.format(starting_time)
            if self.logging:
                with open(self.logfile, mode='a') as logging:
                    logging.write(starting_message)
            self.w.value = starting_message
            self.toggle.value = True
        else:
            print('Homodyne lock control already running!')
        
    def disable(self):
        if self.toggle.value:
            ending_time = time.strftime('%y%m%d-%H:%M:%S', time.localtime())
            ending_message = 'Homodyne lock control interrupted at {:s}.\n'.format(ending_time)
            if self.logging:
                with open(self.logfile, mode='a') as logging:
                    logging.write(ending_message)
            self.w.value = ending_message
            self.toggle.value = False
        else:
            print('Homodyne lock control is not running anyway!')
        
    @property
    def logfile(self):
        return self._logfile
    
    @logfile.setter
    def logfile(self, logpath):
        path = os.path.join(*logpath.split(sep=os.sep)[:-1])
        if not os.path.exists(path):
            os.makedirs(path)
            print('Created logfile for homodyne lock control.')
        self._logfile = logpath
        
    def print_update(self, message):
        if self.logging:
            with open(self.logfile, mode='a') as logging:
                starting_time = time.strftime('%y%m%d-%H:%M:%S', time.localtime())
                logging.write(starting_time + ': ' + message + '\n')
        self.w.value = starting_time + ': ' + message
        
    @property
    def net_type(self):
        return self.w_net_type.value
    
    @net_type.setter
    def net_type(self, new_type):
        if new_type != self.w_net_type.value:
            switch_time = time.strftime('%y%m%d-%H:%M:%S', time.localtime())
            if new_type in ['standard', 'for cooldown']:
                if self.logging:
                    with open(self.logfile, mode='a') as logging:
                        logging.write('Switching control type to "{:s}" at {:s}.\n'.format(new_type, switch_time))
                self.w.value = 'Switching control type to "{:s}" at {:s}.'.format(new_type, switch_time)
                self.w_net_type.value = new_type
            else:
                raise Exception('Only types allowed are "standard" and "for cooldown".')
        else:
            print('Homodyne lock control type is already "{:s}".'.format(new_type))
            

class ApirioMonitor(Thread):

    def __init__(self, w_channels, w_toggle_monitor, w_toggle_logging, logging=False, T_update=0.1, T_logging=5,
                 logpath=os.path.join('..', 'data', 'log'), logfile='nifpga_monitor_log.h5', daq_params=None,
                 to_be_logged=None, columns=None, bitfile=None):
        """
        :param w_channels: list of ipython widgets
            Each element corresponds to a TextArea whose value is filled with the current value measured by the DAQ.
        :param w_toggle_monitor: ipython widget,
            Checkbox showing whether the monitor is running or not.
        :param w_toggle_logging: ipython widget,
            Checkbox showing whether the instance is logging the data or not.
        :param logging: bool, optional
            Whether to log the desired channels or not. Defaults to False
        :param T_update: float, optional
            Time interval (in seconds) for which each channel is averaged before displaying it. Defaults to 0.1.
        :param T_logging: float, optional
            Time interval (in seconds) for which each channel is averaged before storing it in the logging file.
            Defaults to 5.
        :param logpath: str, optional
            Path where the logged data are stored. Defaults to os.path.join('..', 'data', 'log').
        :param logfile: str, optional
            Name of the log file, to be appended to the logpath. Defaults to 'nifpga_monitor_log.h5'.
        :param daq_params: dict, optional
            Dictionary with all the parameters to be applied to the DaqManager when instantiating it.
            If None, it is set to{'data_ticks': 200, 'data_elements': 32000, 'AO_ticks': 80, 'DIO_ticks': 50,
             'DIO': [False]*16, 'AO': [0]*8, 'DO': [False]*16} is used. Defaults to None.
        :param to_be_logged: list of int, optional
            List of the channels that need to be logged. All other channels are ignored when logging, but they are still
            displayed on the graphical interface.
            This attribute is ignored if logging is False.
            If None, it is set to [0, 1, 2, 3, 4, 5, 6, 7].
        :param columns: list of str, optional
            List of the headers to be put for each recorded channel. This parameter must have the same number of
            elements as to_be_logged. If None, it is set to ['AI0', 'AI1', 'AI2', 'AI3', 'AI4', 'AI5', 'AI6', 'AI7'].
            Defaults to None
        :param bitfile: str, optional
            Bitfile to run the DaqManager. If None, it is set to os.path.join('..', '..', '..', '..', '..', '..',
            'software', 'NIdaq_bitfiles', 'militarudaq_FPGATarget2_Acquisition8Chan_isI8f-6zhLY.lvbitx').
            Defaults to None.
        """

        Thread.__init__(self)
        self.w_channels = w_channels
        self.w_toggle_monitor = w_toggle_monitor
        self.w_toggle_logging = w_toggle_logging
        self.logging = logging
        self.logpath = logpath
        self.T_update = T_update
        self.T_logging = T_logging

        if daq_params is None:
            AO = [0] * 8
            self.daq_params = {'data_ticks': 200,
                               'data_elements': 32000,
                               'AO_ticks': 80,
                               'DIO_ticks': 50,
                               'DIO': [False]*16,
                               'AO': AO,
                               'DO': [False]*16}
        else:
            self.daq_params = daq_params

        if to_be_logged is None:
            self.to_be_logged = [i for i in range(8)]
        else:
            self.to_be_logged = to_be_logged

        if columns is None:
            self.columns = ['AI{:d}'.format(i) for i in range(8)]
        else:
            self.columns = columns

        if len(self.to_be_logged) != len(self.columns):
            raise Exception('Keyword arguments "to_be_logged" and "columns" must have the same number of elements!')

        self.logfile = logfile

        if bitfile is None:
            path = os.path.join('..', '..', '..', '..', '..', '..', 'software', 'NIdaq_bitfiles')
            name = 'militarudaq_FPGATarget2_Acquisition8Chan_isI8f-6zhLY.lvbitx'
            self.bitfile = os.path.join(path, name)

    def enable(self):
        self.w_toggle_monitor.value = True

    def disable(self):
        self.w_toggle_monitor.value = False

    @property
    def logging(self):
        return self._logging

    @logging.setter
    def logging(self, value):
        self._logging = value
        self.w_toggle_logging.value = value

    @property
    def logfile(self):
        return self._logfile

    @logfile.setter
    def logfile(self, filename):
        columns = ['timestamp'] + self.columns
        self.logger = Logger(columns, os.path.join(self.logpath, filename))
        self._logfile = os.path.join(self.logpath, filename)

    def run(self):
        values_to_be_logged = {}
        for key in self.columns:
            values_to_be_logged[key] = 0
        counter = 0
        runs_before_logging = int(self.T_logging/self.T_update)
        while True:
            if self.w_toggle_monitor.value:
                with DaqManager(self.bitfile, **self.daq_params) as daq:
                    daq.measure_channels(timelength=self.T_update)
                    daq.join_threads()
                    results = daq.measurements['measurement000']
                mean_results = [np.mean(result) for result in results]
                for i in range(8):
                    self.w_channels[i].value = '{:.2f}'.format(mean_results[i])
                if self.logging:
                    for idx, key in zip(self.to_be_logged, self.columns):
                        values_to_be_logged[key] += mean_results[idx]
                    if counter == runs_before_logging:
                        tstamp = time.time()
                        to_save = []
                        for key in self.columns:
                            to_save.append(values_to_be_logged[key]/(counter + 1))
                        self.logger.save_datapoints(np.array([[tstamp, *to_save]]))
                        for key in self.columns:
                            values_to_be_logged[key] = 0
                        counter = 0
                    else:
                        counter += 1
                else:
                    pass
            else:
                time.sleep(self.T_update)


class PicoLogMonitor(Thread):

    def __init__(self, picolog, Tsamp=1, channels=[1], logpath=os.path.join('..', 'data', 'log'), 
                 logfile='picolog_values.h5'):
        """
        Class that logs the values recorded by the PicoLog.
        :param picolog: instance of cryo_control.device.picolog1216.PicoLog1216
        :param Tsamp: float, optional
            Sampling time in seconds. Defaults to 1.
        :param channels: list of int, optional
            Which channels must be sampled. Defaults to [1] (only channel one is being logged).
        :param logpath: str, optional
            Path where logged data should be stored. Defaults to os.path.join('..', 'data', 'log').
        :param logfile: str, optional
            Name of the file containing the logged data. Defaults to 'picolog_values.h5'.
        """
        
        Thread.__init__(self)
        self.picolog = picolog
        self.Tsamp = Tsamp 
        self.channels = channels
        self.columns = ['CH' + str(channel).zfill(2) for channel in channels]
        self.logpath = logpath
        self.logfile = logfile 
        self._enabled = False
    
    def enable(self):
        self._enabled = True
        
    def disable(self):
        self._enabled = False
    
    @property
    def logfile(self):
        return self._logfile

    @logfile.setter
    def logfile(self, filename):
        columns = ['timestamp'] + self.columns
        self.logger = Logger(columns, os.path.join(self.logpath, filename))
        self._logfile = os.path.join(self.logpath, filename)
        
    def run(self):
        while True:
            if self._enabled:
                tstamp = time.time()
                to_save = []
                for ch in self.channels:
                    (_, val) = self.picolog.get_single(ch, convert=True)
                    to_save.append(val)
                self.logger.save_datapoints(np.array([[tstamp, *to_save]]))
            else:
                pass
            time.sleep(self.Tsamp)


class Threadifier(Thread):
    """
    Class whose instances take as input a function and a list of arguments and keyword arguments,
    and that run this function with corresponding input arguments in a thread.
    """
    
    def __init__(self, target, *args, **kwargs):
        Thread.__init__(self)
        self.target = target
        self.args = args
        self.kwargs = kwargs
        
    def run(self):
        self.target(*self.args, **self.kwargs)


class Executioner(Thread):

    def __init__(self, addr, homodyne_control, pll_control, cryostat_monitor, w_log=None,
                 logpath=os.path.join('..', 'data', 'log'), logging=True, logfile='executioner_log.txt', password=b''):
        """
        Socket server that receives instructions from a client socket and executes them.
        Useful for communication between different processes or notebooks.
        :param addr: int,
            address used for communication. Any number works in principle, keep it high for safety reasons though.
        :param homodyne_control: instance of HomodyneLockController
        :param pll_control: instance of PLLFrequencyUpdated
        :param cryostat_monitor: instance of AttoDryMonitor
        :param w_log: Jupyter widget, optional
            Jupyter text box where the executed commands are printed. If None, then this feature is not used.
            Defaults to None.
        :param logpath: str, optional
            Path where the logging file is kept. Defaults to os.path.join('..', 'data', 'log').
        :param logging: bool, optional
            If True, all the executed commands are logged in the logfile. Defaults to True.
        :param logfile: str, optional
            Name of the logging file. Defaults to 'executioner_log.txt'.
        :param password: str, optional
            Password for the execution of the commands. I highly recommend to use a password as strong as possible
            for safety reasons. Defaults to '' (no password).
        """
        Thread.__init__(self)
        self.logging = logging
        self.logpath = logpath
        self.homodyne_control = homodyne_control
        self.pll_control = pll_control
        self.cryostat_monitor = cryostat_monitor
        self.w_log = w_log
        self.update_w_log = w_log is not None
        self.logfile = os.path.join(logpath, logfile)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.bind(('10.144.56.95', addr))
        self.sock.listen()
        self.password = password

    @property
    def logpath(self):
        return self._logpath

    @logpath.setter
    def logpath(self, path):
        if not os.path.exists(path):
            os.makedirs(path)
            print('Create logpath at {:s}.'.format(path))
        self._logpath = path

    def report_command(self, command):
        current_time = time.strftime('%y%m%d-%H:%M:%S', time.localtime())
        report = current_time + ': {:s}'.format(command.decode())
        if self.update_w_log:
            self.w_log.value = report
        if self.logging:
            with open(self.logfile, 'a') as logging:
                logging.write(report + '\n')

    def password_verified(self, command):
        password = command.split(sep=b'BEGIN_PASSWD ')[1].split(sep=b" STOP_PASSWD")[0]
        return True if password == self.password else False

    def extract_command(self, command):
        return command.split(sep=b'BEGIN_EXEC ')[1].split(sep=b" STOP_EXEC")[0]

    def run(self):
        while True:
            self.clientsocket, addr = self.sock.accept()
            with self.clientsocket:
                data_full = self.clientsocket.recv(1024)
                if b"BEGIN_EXEC " in data_full and b"BEGIN_PASSWD " in data_full:
                    if self.password_verified(data_full):
                        command = self.extract_command(data_full)
                        if command == b"homodyne_control.disable()":
                            self.homodyne_control.disable()
                        elif command == b"homodyne_control.enable()":
                            self.homodyne_control.enable()
                        elif command == b"pll_control.disable()":
                            self.pll_control.disable()
                        elif command == b"pll_control.enable()":
                            self.pll_control.enable()
                        elif command == b"cryostat_monitor.disable()":
                            self.cryostat_monitor.disable()
                        elif command == b"cryostat_monitor.enable()":
                            self.cryostat_monitor.enable()
                        else:
                            exec(command)
                        self.report_command(command)
                        self.clientsocket.sendall(b"DONE")
                    else:
                        self.clientsocket.sendall(b"WRONG PASSWORD")


class Instructor():

    def __init__(self, addr, password=b''):
        """
        Client socket that sends command to an instance of the Executioner class.
        :param addr: int,
            Address used for the socket connection. Must match the one of the reference Executioner instance.
        :param password: str, optional
            Password required by the Executioner instance. Note that the connection can be established even if the
            password is wrong, however the reference instance will not allow any code execution in that case.
            Defaults to '' (no password).
        """
        self.addr = addr
        self.password = password

    def send_command(self, command):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.connect(('10.144.56.95', self.addr))
        password_encoding = b"BEGIN_PASSWD " + self.password + b" STOP_PASSWD"
        command_encoding = b"BEGIN_EXEC " + command + b" STOP_EXEC"
        self.sock.sendall(password_encoding + command_encoding)
        msg = self.sock.recv(1024)
        if b"DONE" in msg:
            print(msg)
        else:
            print('Something went wrong with executioner.')
        self.sock.close()

    def stop_cryo_monitor(self):
        self.send_command(b'cryostat_monitor.disable()')

    def start_cryo_monitor(self):
        self.send_command(b'cryostat_monitor.enable()')

    def stop_homodyne_control(self):
        self.send_command(b'homodyne_control.disable()')

    def start_homodyne_control(self):
        self.send_command(b'homodyne_control.enable()')

    def stop_pll_update(self):
        self.send_command(b'pll_control.disable()')

    def start_pll_update(self):
        self.send_command(b'pll_control.enable()')
