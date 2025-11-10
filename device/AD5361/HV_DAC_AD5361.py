# author: Massimiliano Rossi
# date: 28th March 2023

import serial
import time


class AD5361():
    """
    Serial interface to communicate with the high-voltage DC board based on AD5361.
    The corresponding arduino code is HV_DAC_AD5361.ino.
    These are the implemented functions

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

    def __init__(self, port, baudrate=115200, timeout=1):
        self.newline = '\n'
        self.baudrate = baudrate
        self.timeout = timeout
        self.instrument = serial.Serial(
            port=port, baudrate=self.baudrate, timeout=self.timeout)

    def write(self, command):
        if command[-1:] is not self.newline:
            command += self.newline
        self.instrument.write(command.encode())

    def query(self, command):
        if command[-1:] is not self.newline:
            command += self.newline
        self.instrument.write(command.encode())
        data = self.instrument.readline()
        return data

    def reset(self):
        self.instrument.write(('reset'+self.newline).encode())

    def close(self):
        self.instrument.close()
