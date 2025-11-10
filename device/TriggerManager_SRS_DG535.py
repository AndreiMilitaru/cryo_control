# author: Massimiliano Rossi
# date: 26th May 2023
import pyvisa
import time
from .SRS_DG535 import DG535
from warnings import warn

class TriggerManager(DG535):

    def __init__(self,
                 gpib=15,
                 period=30e-3,
                 beam_off=10e-6,
                 feedback_off=1e-3,
                 delay=1e-6,
                 beam_enable=False,
                 feedback_enable=False,
                 trigger_enable=True,
                 load_bitfile=False,
                 trigger_mode='SS'):
        
        DG535.__init__(self, gpib)
        self._trigger_mode = trigger_mode
        self._period = period
        self._beam_off = beam_off
        self._feedback_off = feedback_off
        self._beam_enable = beam_enable
        self._feedback_enable = feedback_enable
        self._trigger_enable = trigger_enable
        self._delay = delay
        self.init_config()
        
    def init_config(self):
        self.trigger_mode = self._trigger_mode
        
        self.set_output_mode('T0_OUTPUT', 'VAR')
        self.set_output_amplitude('T0_OUTPUT', 4)
        self.set_output_offset('T0_OUTPUT', 0.0)
        
        self.set_output_mode('AB_OUTPUT', 'TTL')
        # self.set_output_amplitude('AB_OUTPUT', 4)
        # self.set_output_offset('AB_OUTPUT', 0.0)
        
        self.set_output_mode('CD_OUTPUT', 'TTL')
        # self.set_output_amplitude('CD_OUTPUT', 4)
        # self.set_output_offset('CD_OUTPUT', 0.0)
        
        self.beam_off = self._beam_off
        self.feedback_off = self._feedback_off
        self.delay = self._delay
        
        self.beam_enable = self._beam_enable
        self.feedback_enable = self._feedback_enable
        self.trigger_enable = self._trigger_enable
        
        
        
    @property
    def trigger_mode(self):
        return self._trigger_mode
    
    @trigger_mode.setter
    def trigger_mode(self, mode):
        self._trigger_mode = mode.upper()
        self.set_trigger_mode(mode.upper())
        
    @property
    def period(self):
        return self._period
    
    @period.setter
    def period(self, value):
        """
        Set period 
        """
        warn('This property is deprecated. Make sure you account for this in your code!')

    @property
    def beam_off(self):
        return self._beam_off

    @beam_off.setter
    def beam_off(self, value):
        """
        Set beam off
        """
        self._beam_off = value
        self.set_delay('D_OUTPUT', 'C_OUTPUT', self._beam_off)
        
    @property
    def feedback_off(self):
        return self._feedback_off

    @feedback_off.setter
    def feedback_off(self, value):
        """
        Set feedback off
        """
        self._feedback_off = value
        self.set_delay('B_OUTPUT', 'A_OUTPUT', self._feedback_off)
        
    @property
    def delay(self):
        return self._delay

    @delay.setter
    def delay(self, value):
        """
        Set delay
        """
        self._delay = value
        if value<0:
            self.set_delay('A_OUTPUT', 'T0_OUTPUT', 0)
            self.set_delay('C_OUTPUT', 'A_OUTPUT', abs(self._delay))
        if value>=0:
            self.set_delay('C_OUTPUT', 'T0_OUTPUT', 0)
            self.set_delay('A_OUTPUT', 'C_OUTPUT', abs(self._delay))            
        
    @property
    def beam_enable(self):
        return self._beam_enable

    @beam_enable.setter
    def beam_enable(self, new_value):
        """
        Set beam enable
        """
        if type(new_value) is not bool:
            new_value = True if (int(new_value) != 0) else False
        if new_value:
            self.set_delay('D_OUTPUT', 'C_OUTPUT', self._beam_off)
        else:
            self.set_delay('D_OUTPUT', 'C_OUTPUT', 0)
        self._beam_enable = new_value
            
    @property
    def feedback_enable(self):
        return self._feedback_enable

    @feedback_enable.setter
    def feedback_enable(self, new_value):
        """
        Set feedback enable
        This way of "switcihng" the pulse on and off is not optimal. In fact, it produces some noise at the output. 
        Ideally, we will set a switch after each of the pulse, and we use another unit to control them.
        """
        if type(new_value) is not bool:
            new_value = True if (int(new_value) != 0) else False
        if new_value:
            self.set_delay('B_OUTPUT', 'A_OUTPUT', self._feedback_off)
        else:
            self.set_delay('B_OUTPUT', 'A_OUTPUT', 0)
        self._feedback_enable = new_value
            
    @property
    def trigger_enable(self):
        return self._trigger_enable

    @trigger_enable.setter
    def trigger_enable(self, new_value):
        """
        Set trigger enable
        """
        if type(new_value) is not bool:
            new_value = True if (int(new_value) != 0) else False
        if new_value:
            self.set_output_amplitude('T0_OUTPUT', 4)
        else:
            #self.set_output_amplitude('T0_OUTPUT', 0.1)
            self.set_output_amplitude('T0_OUTPUT', 4)
        self._trigger_enable = new_value
    
    """@property
    def enable_all(self):
        return self._enable_all
    
    @enable_all.setter"""
    def enable_all(self, new_value):
        """
        Set enable all
        """
        if type(new_value) is not bool:
            new_value = True if (int(new_value) != 0) else False
        
        
        #self.trigger_enable = new_value
        #self.beam_enable = new_value
        #self.feedback_enable = new_value
        
        #Good ordering of settings 
        if new_value is True:
            self.feedback_enable = True
            self.beam_enable = True
            self.trigger_enable = True
        else:        
            self.trigger_enable = False
            self.beam_enable = False
            self.feedback_enable = False
        
        """
        if new_value:
            self.set_output_amplitude('T0_OUTPUT', 4)
            self.set_delay('B_OUTPUT', 'A_OUTPUT', self._feedback_off)
            self.set_delay('D_OUTPUT', 'C_OUTPUT', self._beam_off)
        else:
            #self.set_output_amplitude('T0_OUTPUT', 0.1)
            self.set_output_amplitude('T0_OUTPUT', 4)
            self.set_delay('B_OUTPUT', 'A_OUTPUT', 0)
            self.set_delay('D_OUTPUT', 'C_OUTPUT', 0)
        """