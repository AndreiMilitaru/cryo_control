# author: Massimiliano Rossi
# date: 26th May 2023
import pyvisa
import time

class Agilent33250A():
    def __init__(self, gpib):
        self.rm = pyvisa.ResourceManager()
        self.gpib = gpib 
        self.instrument = self.rm.open_resource('GPIB0::{:d}::INSTR'.format(self.gpib))
        
    def close(self):
        self.instrument.close()
            
    @property
    def out_frequency(self):
        command = 'source:frequency?'
        return self.instrument.query(command)

    @out_frequency.setter
    def out_frequency(self, new_value):
        """
        Setting the frequency of output1.
        :param new_value: float, value (in Hz) of the output frequency.
        :return:
        """
        if new_value < 0:
            raise Exception('Frequencies must be positive.')
        else:
            command = 'source:frequency {:f}'.format(new_value)
            self.instrument.write(command)

    @property
    def out_waveform(self):
        command = 'source:function?'
        return self.instrument.query(command)

    @out_waveform.setter
    def out_waveform(self, new_wave):
        """
        Setting the waveform of output1.
        :param new_wave: str, must be in ['sinusoid', 'square', 'ramp', 'pulse', 'noise']
        :return: response of instrument
        """
        if new_wave not in ['sinusoid', 'square', 'ramp', 'pulse', 'noise']:
            raise Exception('Waveform not recognized.')
        else:
            command = 'source:function ' + new_wave
            self.instrument.write(command)
            
    @property
    def out(self):
        command = 'OUTPut?'
        state = self.instrument.query(command)
        if state == '0\n':
            output = False
        elif state == '1\n':
            output = True
        else:
            raise Exception('Response not recognized.')
        return output

    @out.setter
    def out(self, value):
        """
        Switches output1 on/off.
        :param value: bool, True means ON and False means OFF.
        :return: response of the instrument.
        """
        state = 'ON' if value else 'OFF'
        command = 'OUTPut ' + state
        self.instrument.write(command)
            
    @property
    def out_amplitude(self):
        command = 'SOURce:VOLT?'
        rsp = self.instrument.query(command)
        return float(rsp)

    @out_amplitude.setter
    def out_amplitude(self, value):
        """
        Amplitude (in volts) of output1.
        :param value: float, desired amplitude in V.
        :return: response of the instrument.
        """
        command = 'SOURce:VOLT {:f}'.format(value)
        self.instrument.write(command)
        
    @property
    def out_offset(self):
        command = 'SOURce:VOLT:OFFset?'
        rsp = self.instrument.query(command)
        return float(rsp)

    @out_offset.setter
    def out_offset(self, value):
        """
        Amplitude (in volts) of output1.
        :param value: float, desired amplitude in V.
        :return: response of the instrument.
        """
        command = 'SOURce:VOLT:OFFset {:f}'.format(value)
        self.instrument.write(command)
        
    @property
    def out_phase(self):
        command = 'SOURce:PHAS?'
        rsp = self.instrument.query(command)
        return float(rsp)

    @out_phase.setter
    def out_phase(self, value):
        """
        Phase delay (in deg) of output1.
        :param value: float, desired phase in deg.
        :return: response of the instrument.
        """
        command = 'SOURce:PHAS {:f}deg'.format(value)
        self.instrument.write(command)

    @property
    def out_pulse_width(self):
        command = 'source:function:pulse:width?'
        rsp = self.instrument.query(command)
        return float(rsp)

    @out_pulse_width.setter
    def out_pulse_width(self, value):
        """
        Pulse width (in seconds) of output1. Useful when
        the output waveform is Pulse mode.
        :param value: float, desired pulse width in s.
        :return: response of the instrument.
        """
        command = 'source:function:pulse:width {:f}s'.format(value)
        self.instrument.write(command)
        
    @property
    def sync(self):
        command = 'OUTP:SYNC?'
        state = self.instrument.query(command)
        if state == '0\n':
            output = False
        elif state == '1\n':
            output = True
        else:
            raise Exception('Response not recognized.')
        return output

    @sync.setter
    def sync(self, value):
        """
        Switches sync channel on/off.
        :param value: bool, True means ON and False means OFF
        :return: response of instrument
        """
        state = 'ON' if value else 'OFF'
        command = 'OUTP:SYNC ' + state
        self.instrument.write(command)
