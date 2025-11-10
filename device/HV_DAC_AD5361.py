# author: Massimiliano Rossi
# date: 28th March 2023

import serial
import time
import numpy as np


class AD5361():
    """
    Serial interface to communicate with the high-voltage DC board based on AD5361.
    The corresponding arduino code is HV_DAC_AD5361.ino.
    These are the implemented functions.
    In the following, "byte" is used in place of "bit" for historic and convenience reasons.
    CHANNEL[0-15]:VALUE [0-16383]
    CHANNEL[0-15]:GAIN [0-16383]
    CHANNEL[0-15]:OFFSET [0-16383]
    CHANNEL[0-15]:VALUE?
    CHANNEL[0-15]:GAIN?
    CHANNEL[0-15]:OFFSET?
    RESET
    *IDN?

    Channels 0, 1, 2, 3 are straight from the DAC (+- 10V)
    Channels 4, 5, 6, 7 are amplified to +-70V circa.
    Channels 8-15 do not work properly and are not connected.

    """

    def __init__(self, port, baudrate=115200, timeout=1, return_in_volts=True):
        self.bits = 14
        self.newline = '\n'
        self.baudrate = baudrate
        self.timeout = timeout
        self.instrument = serial.Serial(
            port=port, baudrate=self.baudrate, timeout=self.timeout)
        self.return_in_volts = return_in_volts

    def write(self, command):
        if command[-1:] is not self.newline:
            command += self.newline
        self.instrument.write(command.encode())

    def query(self, command):
        if command[-1:] is not self.newline:
            command += self.newline
        self.instrument.write(command.encode())
        data = self.instrument.readline()
        return data.decode().replace('\r', '').replace('\n', '')

    def reset(self):
        self.instrument.write(('reset'+self.newline).encode())

    def close(self):
        self.instrument.close()

    def voltage2byte(self, channel, voltage):
        if channel in range(4):
            vmax = 10
        elif channel in range(4, 8):
            vmax = 68
        else:
            raise Exception('Channels can only be between 1 and 8.')
        if abs(voltage)>vmax:
            raise Exception('Voltage on channel {:d} out of range, can be maximum {:d}V.'.format(channel, vmax))
        else:
            return int(np.round((voltage/(2*vmax)+0.5)*((1<<self.bits)-1)))

    def byte2voltage(self, channel, byte):
        if channel in range(4):
            vmax = 10
        elif channel in range(4, 8):
            vmax = 68
        else:
            raise Exception('Channels can only be between 1 and 8.')
        return (byte / (2**self.bits - 1) - 0.5) * 2 * vmax

    def set_endcap_electrodes(self, v_1, v_2):
        endcap1 = 7
        endcap2 = 6
        byte1 = self.voltage2byte(endcap1, v_1)
        byte2 = self.voltage2byte(endcap2, v_2)
        if byte1 is not None: self.write('channel{:d}:value {:d}'.format(endcap1, byte1))
        if byte2 is not None: self.write('channel{:d}:value {:d}'.format(endcap2, byte2))

    def get_endcap_electrodes(self):
        endcap1 = 7
        endcap2 = 6
        v_1 = int(self.query('channel{:d}:value?'.format(endcap1)))
        v_2 = int(self.query('channel{:d}:value?'.format(endcap2)))
        # write function byte2voltage as method of AD5361
        if self.return_in_volts:
            v_1 = self.byte2voltage(endcap1, v_1)
            v_2 = self.byte2voltage(endcap2, v_2)
        return v_1, v_2

    def set_compensation_electrodes(self, v_1, v_2):
        comp1 = 5
        comp2 = 4
        byte1 = self.voltage2byte(comp1, v_1)
        byte2 = self.voltage2byte(comp2, v_2)
        if byte1 is not None: self.write('channel{:d}:value {:d}'.format(comp1, byte1))
        if byte2 is not None: self.write('channel{:d}:value {:d}'.format(comp2, byte2))

    def get_compensation_electrodes(self):
        comp1 = 5
        comp2 = 4
        v_1 = int(self.query('channel{:d}:value?'.format(comp1)))
        v_2 = int(self.query('channel{:d}:value?'.format(comp2)))
        # write function byte2voltage as method of AD5361
        if self.return_in_volts:
            v_1 = self.byte2voltage(comp1, v_1)
            v_2 = self.byte2voltage(comp2, v_2)
        return v_1, v_2

    @property
    def endcap_electrode1(self):
        endcap1 = 7
        v_1 = self.query('channel{:d}:value?'.format(endcap1))
        if self.return_in_volts:
            v_1 = self.byte2voltage(endcap1, v_1)
        return v_1

    @endcap_electrode1.setter
    def endcap_electrode1(self, new_value):
        endcap1 = 7
        byte1 = self.voltage2byte(endcap1, new_value)
        if byte1 is not None: self.write('channel{:d}:value {:d}'.format(endcap1, byte1))

    @property
    def endcap_electrode2(self):
        endcap2 = 6
        v_2 = self.query('channel{:d}:value?'.format(endcap2))
        if self.return_in_volts:
            v_2 = self.byte2voltage(endcap2, v_2)
        return v_2

    @endcap_electrode2.setter
    def endcap_electrode2(self, new_value):
        endcap2 = 6
        byte2 = self.voltage2byte(endcap2, new_value)
        if byte2 is not None: self.write('channel{:d}:value {:d}'.format(endcap2, byte2))

    @property
    def compensation_electrode1(self):
        comp1 = 5
        v_1 = self.query('channel{:d}:value?'.format(comp1))
        if self.return_in_volts:
            v_1 = self.byte2voltage(comp1, v_1)
        return v_1

    @compensation_electrode1.setter
    def compensation_electrode1(self, new_value):
        comp1 = 5
        byte1 = self.voltage2byte(comp1, new_value)
        if byte1 is not None: self.write('channel{:d}:value {:d}'.format(comp1, byte1))

    @property
    def compensation_electrode2(self):
        comp2 = 4
        v_2 = self.query('channel{:d}:value?'.format(comp2))
        if self.return_in_volts:
            v_2 = self.byte2voltage(comp2, v_2)
        return v_2

    @compensation_electrode2.setter
    def compensation_electrode2(self, new_value):
        comp2 = 4
        byte2 = self.voltage2byte(comp2, new_value)
        if byte2 is not None: self.write('channel{:d}:value {:d}'.format(comp2, byte2))
