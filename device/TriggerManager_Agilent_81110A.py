# author: Massimiliano Rossi
# date: 9th Jan 2024
import pyvisa
import time
from .Agilent_81110A import Agilent81110A
from warnings import warn

class TriggerManagerAgilent81110A(Agilent81110A):

    def __init__(self,
                 gpib=11):
        
        Agilent81110A.__init__(self, gpib)  
        self.init_config()
            

        
    def init_config(self):
        self.arm_source = 'EXT2'
        self.arm_sense = 'EDGE'
        self.arm_level = 1
        self.arm_slope = 'POS'
        self.output_impedance = 50
        self.output_load_impedance = 50
        self.pll_reference_source = 'INT'
        self.pll_reference_source_frequency = 10e6
        self.trigger_source = 'INT1'
        self.trigger_slope = 'POS'
        self.trigger_level = 1
        self.output_voltage_high = 10
        self.output_voltage_low = 0
        self.switch_display = 1        
        self.source_pulse_transition_automatic = 'ON'
        self.source_pulse_transition = 1.8e-9
        self.digital_pattern_state = 0
        self.trigger_count = 1

       
        
    def pattern_generator(self, t_high, t_low, ismirrored, N_bits=2**14):
        t_max = 4*t_high+2*t_low
        dt = t_max/(N_bits-10)
        if dt<3.03e-9: dt=3.03e-9
        N_bits_high = round(t_high/dt)
        N_bits_low = round(t_low/dt)

        if not ismirrored:
            excess_bits = (N_bits - (2*N_bits_high + N_bits_low))
            pattern_data = '1'*N_bits_high + '0'*N_bits_low + '1'*N_bits_high + '0'*excess_bits
        else:
            excess_bits = (N_bits - 2*(2*N_bits_high + N_bits_low))
            pattern_data = '1'*N_bits_high + '0'*N_bits_low + '1'*(N_bits_high*2)+ '0'*N_bits_low+'1'*N_bits_high
            if excess_bits>=0:
                pattern_data += '0'*excess_bits
            else:
                pattern_data = '1'*N_bits_high + '0'*N_bits_low + '1'*(N_bits_high*2+excess_bits)+ '0'*N_bits_low+'1'*N_bits_high
        pattern_data = pattern_data[:-1] + '0' #make sure last bit is zero
        return dt, pattern_data


    @property
    def tweezer_pulse_sequence(self):
        return

    @tweezer_pulse_sequence.setter
    def tweezer_pulse_sequence(self, state):
        self.output = state
        
    @tweezer_pulse_sequence.getter
    def tweezer_pulse_sequence(self, state):
        """
        Toggle the pulses to control the tweezer.
        
        Argument:
        state -- boolean
        """
        return self.output
    
    
    def set_single_pulse_sequence(self, jump_duration, pulse_delay=0):
        """
        Set-up the pulse generator to output a single pulse sequence.
        
        Argument:
        jump_duration -- float
        """
        # Set single pulse
        # self.output = 0
        self.source_pulse_period = jump_duration+pulse_delay+5e-6
        self.source_pulse_width = jump_duration
        self.source_pulse_delay = pulse_delay
        self.source_pulse_double = 0
        self.digital_pattern_state = 0
        self.trigger_count = 1
        
        
        
    
    def set_spin_echo_sequence(self, jump_duration, rotation_duration, is_unitary):
        """
        Set-up the pulse generator to output a 2-pulse sequence, for cancelling stray fields.
        
        Argument:
        jump_duration -- float
        """
        
        # self.output = 0
        self.digital_pattern_state = 1
        self.source_pulse_double = 0
        self.trigger_count = 6
        self.digital_pattern_format = 'NRZ'
        self.source_pulse_delay = 0

        dt, data = self.pattern_generator(jump_duration, rotation_duration, is_unitary)
        self.source_pulse_period = dt
        self.digital_pattern_data = data
        return dt, data