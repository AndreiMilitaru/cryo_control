# author: Massimiliano Rossi
# date: 26th May 2023
import pyvisa
import time

class DG535():
    def __init__(self, gpib):
        self.rm = pyvisa.ResourceManager()
        self.gpib = gpib
        self.delay_output_commands_names = {'TRIGGER_INPUT': 0,
                                            'T0_OUTPUT': 1,
                                            'A_OUTPUT': 2,
                                            'B_OUTPUT': 3,
                                            'AB_OUTPUT': 4,
                                            'C_OUTPUT': 5,
                                            'D_OUTPUT': 6,
                                            'CD_OUTPUT': 7}
        self.instrument = self.rm.open_resource('GPIB0::{:d}::INSTR'.format(self.gpib))
        self.terminations = {'50': 0, '1M': 1}
        self.output_modes = {'TTL': 0, 'NIM': 1, 'ECL': 2, 'VAR': 3}
        self.polarities = {'INVERTED': 0, 'NORMAL': 1}
        self.trigger_modes = {'INT': 0, 'EXT': 1, 'SS': 2, 'BUR': 3}
        self.trigger_rate_modes = {'INT': 0, 'BUR': 1}
        self.trigger_slops = {'FALLING': 0, 'RISING': 1}

    def close(self):
        self.instrument.close()

    def clear(self):
        self.instrument.write('CL')


    def set_delay(self, channel, channel_init, delay):
        command = 'DT {:d},{:d},{:g}'.format(
            self.delay_output_commands_names[channel.upper()],
            self.delay_output_commands_names[channel_init.upper()],
            delay).upper()
        self.instrument.write(command)

    def set_termination(self, channel, term):
        command = 'TZ {:d},{:d}'.format(
            self.delay_output_commands_names[channel.upper()],
            self.terminations[term.upper()]).upper()
        self.instrument.write(command)

    def set_output_mode(self, channel, mode):
        command = 'OM {:d},{:d}'.format(
            self.delay_output_commands_names[channel.upper()],
            self.output_modes[mode.upper()]).upper()
        self.instrument.write(command)

    def set_output_amplitude(self, channel, voltage):
        if not 0.1 <= abs(voltage) <= 4:
            print('Outside range')
            return
        command = 'OA {:d},{:g}'.format(
            self.delay_output_commands_names[channel.upper()],
            voltage).upper()
        self.instrument.write(command)

    def set_output_offset(self, channel, offset):
        command = 'OO {:d},{:g}'.format(
            self.delay_output_commands_names[channel.upper()],
            offset).upper()
        self.instrument.write(command)

    def set_output_polarity(self, channel, polarity):
        command = 'OP {:d},{:d}'.format(
            self.delay_output_commands_names[channel.upper()],
            self.polarities[polarity.upper()]).upper()
        self.instrument.write(command)

    def set_trigger_mode(self, mode):
        command = 'TM {:d}'.format(
            self.trigger_modes[mode.upper()]).upper()
        self.instrument.write(command)

    def set_trigger_rate(self, mode, freq):
        if not 1e-3 <= freq <= 1e6:
            print('Outside range')
            return
        command = 'TR {:d},{:g}'.format(
            self.trigger_rate_modes[mode.upper()], freq).upper()
        self.instrument.write(command)

    def set_trigger_level(self, voltage):
        command = 'TL {:g}'.format(voltage).upper()
        self.instrument.write(command)

    def set_trigger_slope(self, slope):
        command = 'TS {:d}'.format(self.trigger_slops[slope.upper()]).upper()
        self.instrument.write(command)

    def set_trigger_impedance(self, term):
        command = 'TZ 0,{:d}'.format(self.terminations[term.upper()]).upper()
        self.instrument.write(command)

    def single_shot(self):
        self.instrument.write('SS')

    def set_burst_count(self, cycles):
        cycles = int(cycles)
        if not 2 <= cycles <= 32766:
            print('Outside range')
            return           
        command = 'BC {:d}'.format(cycles)
        self.instrument.write(command)    
        
    def set_burst_period(self, period):
        period = int(period)
        if not 4<=period<=32766:
            print('Outside range')
            return           
        command = 'BP {:d}'.format(period)
        self.instrument.write(command)  
        
    def save_settings(self, slot):
        if not 1<=slot<=9:
            print('Outside range')
            return           
        command = 'ST {:d}'.format(slot)
        self.instrument.write(command) 
        
    def recall_settings(self, slot):
        if not 1<=slot<=9:
            print('Outside range')
            return           
        command = 'RC {:d}'.format(slot)
        self.instrument.write(command) 
