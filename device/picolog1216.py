import ctypes
import picosdk
from picosdk.pl1000 import pl1000 as pl
from picosdk.functions import assert_pico_ok
import time
import numpy as np


class FIFO():
    def __init__(self, size):
        self.size = size
        self.fifo = []*size

    def insert(self, data_in):
        self.tmp = self.fifo[::-1]
        self.tmp.extend(data_in[::-1])
        self.fifo = self.tmp[::-1]
        if len(self.fifo) > self.size:
            del self.fifo[self.size:]


class PicoLog1216():
    def __init__(self):
        self.status = {}
        self.chandle = ctypes.c_int16()
        self._usForBlock = 10
        self._noOfValues = 3000
        self._channels = [1]
        self._mode = "single"
        self.usForBlock = self._usForBlock
        self.noOfValues = self._noOfValues
        self.channels = self._channels
        self.mode = self._mode
        self.input_range = [4096/202.566, 4096/202.745, 4096/202.843, 4096/202.361,
                            10.1876, 10.1966, 10.2055, 10.1876,
                            10.2017, 10.2144, 2.5, 2.5,
                            2.5, 2.5, 2.5, 2.5]  # volts
        self.input_offset = [1968.2, 1973.3, 1970.2, 1972.2,
                             0, 0, 0, 0,
                             0, 0, 0, 0,
                             0, 0, 0, 0]  # bits

    def connect(self):
        self.status["openUnit"] = pl.pl1000OpenUnit(ctypes.byref(self.chandle))
        assert_pico_ok(self.status["openUnit"])

    @property
    def usForBlock(self):
        return self._usForBlock

    @usForBlock.setter
    def usForBlock(self, us):
        self._usForBlock = ctypes.c_uint32(us)

    @property
    def noOfValues(self):
        return self._noOfValues

    @noOfValues.setter
    def noOfValues(self, N):
        self._noOfValues = ctypes.c_uint32(N)

    @property
    def channels(self):
        noOfChannels = ctypes.c_int16(len(self._channels))
        return (ctypes.c_int16*noOfChannels.value)(*self._channels)

    @channels.setter
    def channels(self, list_channels):
        self._channels = list_channels

    @property
    def mode(self):
        if self._mode == "single":
            return pl.PL1000_BLOCK_METHOD["BM_SINGLE"]
        elif self._mode == "window":
            return pl.PL1000_BLOCK_METHOD["BM_WINDOW"]
        elif self._mode == "stream":
            return pl.PL1000_BLOCK_METHOD["BM_STREAM"]
        else:
            print("Method not valid")
            return

    @mode.setter
    def mode(self, mode_str):
        self._mode = mode_str.lower()

    def stop(self):
        pl.pl1000Stop(self.chandle)

    def set_sampling_interval(self):
        noOfChannels = ctypes.c_int16(len(self._channels))
        self.status["setInterval"] = pl.pl1000SetInterval(self.chandle,
                                                          ctypes.byref(
                                                              self.usForBlock),
                                                          self.noOfValues,
                                                          ctypes.byref(
                                                              self.channels),
                                                          noOfChannels)
        assert_pico_ok(self.status["setInterval"])
        samp_interval = 1e-6 * self.usForBlock.value / \
            (self.noOfValues.value * noOfChannels.value)
        if self.mode == 0:
            samp_interval *= 10
        self.samp_interval = samp_interval

    def run(self):
        self.status["run"] = pl.pl1000Run(self.chandle,
                                          self.noOfValues,  # total number of samples per channel
                                          self.mode)
        assert_pico_ok(self.status["run"])

    def get_single(self, channel, convert=True):
        value = ctypes.c_uint16()
        t = time.time()
        self.status["getSingle"] = pl.pl1000GetSingle(self.chandle,
                                                      pl.PL1000Inputs['PL1000_CHANNEL_{:d}'.format(
                                                          channel)],
                                                      ctypes.byref(value))
        maxADC = ctypes.c_uint16()
        self.status["maxValue"] = pl.pl1000MaxValue(
            self.chandle, ctypes.byref(maxADC))
        assert_pico_ok(self.status["maxValue"])
        if convert:
            return t, adc2mVpl1000([value.value],
                                   self.input_range[pl.PL1000Inputs['PL1000_CHANNEL_{:d}'.format(channel)]-1],
                                   maxADC,
                                   offset=self.input_offset[pl.PL1000Inputs['PL1000_CHANNEL_{:d}'.format(channel)]-1])[0]
        else:
            return t, value.value
        
    
    def get_values(self, N=None, convert=True):
        overflow = ctypes.c_uint16()
        noOfChannels = ctypes.c_int16(len(self._channels))
        values = (ctypes.c_uint16 * (self.noOfValues.value*noOfChannels.value))()
        if self.mode==0: #SINGLE            
            readNoOfValues = ctypes.c_int32(self.noOfValues.value)
        elif self.mode==1: #WINDOW
            readNoOfValues = ctypes.c_int32(self.noOfValues.value)
        elif self.mode==2: #STREAM
            readNoOfValues = ctypes.c_int32(N)
        
        while self.mode==0 and not self.is_ready():
            time.sleep(0.1)
        t0 = time.time()
        self.status["getValues"] = pl.pl1000GetValues(self.chandle,
                                         ctypes.byref(values),
                                         ctypes.byref(readNoOfValues),
                                         ctypes.byref(overflow),
                                         None)
        if convert:
            return t0, self.convert_to_V(values[:readNoOfValues.value * noOfChannels.value]), overflow.value
        else:
            return t0, np.array(values[:readNoOfValues.value * noOfChannels.value]).reshape(readNoOfValues.value, noOfChannels.value), overflow.value
    
    def is_ready(self):
        isReady = ctypes.c_int16()
        pl.pl1000Ready(self.chandle, ctypes.byref(isReady))
        return isReady.value
    
    def close(self):
        pl.pl1000CloseUnit(self.chandle)
        
    def convert_to_V(self, values):
        noOfChannels = ctypes.c_int16(len(self._channels))
        maxADC = ctypes.c_uint16()
        self.status["maxValue"] = pl.pl1000MaxValue(self.chandle, ctypes.byref(maxADC))
        assert_pico_ok(self.status["maxValue"])
        values = np.array(values).reshape(len(values)//noOfChannels.value, noOfChannels.value)
        
        values_volt = np.zeros(values.shape)
        for i in range(noOfChannels.value):
            values_volt[:, i] =  adc2mVpl1000(values[:, i],
                                              self.input_range[pl.PL1000Inputs['PL1000_CHANNEL_{:d}'.format(channel)]-1],
                                              maxADC,
                                              offset=self.input_offset[pl.PL1000Inputs['PL1000_CHANNEL_{:d}'.format(channel)]-1])
        return values_volt


def adc2mVpl1000(bufferADC, range, maxADC, offset=0):
	"""
		adc2mVpl1000(
						c_short_Array		bufferADC,
						int 				range,
						c_int32				maxADC
						)
		
		Takes a buffer of raw adc count values and converts it into millvolts
	"""
	
	bufferV = [((x-offset) * range) / maxADC.value for x in bufferADC]
	
	return bufferV
