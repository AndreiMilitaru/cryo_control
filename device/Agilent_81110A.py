# author: Massimiliano Rossi
# date: 21 Dec 2023
# Manual at https://www.keysight.com/us/en/assets/9018-40214/reference-guides/9018-40214.pdf?success=true

import pyvisa
import time


class Agilent81110A():
    def __init__(self, gpib):
        self.rm = pyvisa.ResourceManager()
        self.gpib = gpib
        self.connect()

    def connect(self):
        self.instrument = self.rm.open_resource(
            'GPIB0::{:d}::INSTR'.format(self.gpib))

    def close(self):
        self.instrument.close()

    def identity(self):
        """
        Read the instrument's identification string.
        """
        return self.instrument.query('*IDN?')

    def reset(self):
        """
        Reset the instrument to standard settings.
        """
        self.instrument.write('*RST')
#################

    @property
    def switch_display(self):
        return

    @switch_display.setter
    def switch_display(self, state):
        self.instrument.write(':DISP  {:d}'.format(state))

    @switch_display.getter
    def switch_display(self):
        """
        Turn the frontpanel display on and off.
        Switching off the display improves the programming speed of the instrument.
        """
        return self.instrument.query(':DISP?')
################

    def selftest(self):
        """
        Execute instrument's self-test.
        """
        self.instrument.write('*TST')

    def is_last_completed(self):
        """
        Read the status of the Operation Complete bit.
        """
        res = self.instrument.query('*OPC?')
        return int(res.split('\n')[0])

    def clear_status(self):
        """
        Clear the status structure.
        """
        self.instrument.write('*CLS')

# Arm
################
    @property
    def arm_ext_width(self):
        return

    @arm_ext_width.setter
    def arm_ext_width(self, state):
        self.instrument.write(':ARM:EWID {:d}'.format(state))

    @arm_ext_width.getter
    def arm_ext_width(self):
        """
        Enable the EXT WIDTH trigger mode available on the Mode/Trigger screen.
        When EXT WIDTH mode is switched on, the rest of the :ARM and :TRIG system is disabled.

        In EXT WIDTH mode a signal applied to the EXT INPUT determines the width
        and period of the output signal(s) from the instrument.
        You can still control the edge transition times and levels of the output signal(s).

        Argument:
        state -- integer, (0 | 1)
        """
        return self.instrument.query(':ARM:EWID?')
################

    @property
    def arm_frequency(self):
        return

    @arm_frequency.setter
    def arm_frequency(self, frequency):
        self.instrument.write(':ARM:FREQ {:g}'.format(frequency))

    @arm_frequency.getter
    def arm_frequency(self):
        """
        Select the frequency of the PLL (INTernal2) when it is used as the
        :ARM:SOURce for internal triggering of pulses, bursts or patterns.
        If you are using the PLL as :TRIGger:SOURce to set the pulse frequency,
        use the [:SOURce]:FREQuency[:CW|:FIXed] command.

        Argument:
        frequency -- float number, from 1 mHz to 150 MHz
        """
        return self.instrument.query(':ARM:FREQ?')
###########################

    @property
    def arm_impedance(self):
        return

    @arm_impedance.setter
    def arm_impedance(self, impedance):
        self.instrument.write(':ARM:IMP {:g}'.format(impedance))

    @arm_impedance.getter
    def arm_impedance(self):
        """
        Select the input impedance of the EXT INPUT connector.
        Note that only two settings are available.
        If you try to program any other value, it will be rounded to one of the specified values.

        Argument:
        impedance -- float, (50OHM | 10 KHOM)
        """
        return self.instrument.query(':ARM:IMP?')
###########################

    @property
    def arm_level(self):
        return

    @arm_level.setter
    def arm_level(self, level):
        self.instrument.write(':ARM:LEV {:g}'.format(level))

    @arm_level.getter
    def arm_level(self):
        """
        Select the triggering threshold of the EXT INPUT connector.

        Argument:
        level -- float, from -10V to 10V
        """
        return self.instrument.query(':ARM:LEV?')
###########################

    @property
    def arm_period(self):
        return

    @arm_period.setter
    def arm_period(self, period):
        self.instrument.write(':ARM:PER {:g}'.format(period))

    @arm_period.getter
    def arm_period(self):
        """
        Select the period of the PLL (INTernal2) when it is used as
        the :ARM:SOURce for internal triggering of pulses, bursts or patterns.

        Argument:
        period -- float, from 6.06 ns to 999.5 s
        """
        return self.instrument.query(':ARM:PER?')
###########################

    @property
    def arm_sense(self):
        return

    @arm_sense.setter
    def arm_sense(self, sense):
        self.instrument.write(':ARM:SENS {:s}'.format(sense))

    @arm_sense.getter
    def arm_sense(self):
        """
        Select Triggered or Gated mode by choosing whether the instrument arms
        on the edge(s) or level of the arming signal.

        When sensing edges, the instrument triggers when the arming signal 
        crosses the selected threshold level (:ARM:LEV) in the selected direction (:ARM:SLOP).
        This corresponds to the Triggered mode selected on the Mode/Trigger screen when using the front panel.

        When sensing levels, the instrument triggers as long as the arming signal
        is above (:ARM:SLOP POS), or below (:ARM:SLOP NEG) the selected threshold level (:ARM:LEV).
        This corresponds to the Gated mode selected on the Mode/Trigger screen when using the front panel.

        Argument:
        sense -- string, (EDGE | LEVel)
        """
        return self.instrument.query(':ARM:SENS?')
###########################

    @property
    def arm_slope(self):
        return

    @arm_slope.setter
    def arm_slope(self, slope):
        self.instrument.write(':ARM:SLOP {:s}'.format(slope))

    @arm_slope.getter
    def arm_slope(self):
        """
        Select the trigger slope for the arming signal when triggering on edges. 
        Use EITHer to trigger on both the positive and negative edges of the arming signal.
        This allows you to trigger at twice the frequency of the arming signal.

        If you are arming on levels, use this command to select whether the 
        instrument triggers during the positive or negative cycle of the arming signal.

        Argument:
        slope -- string, (POSitive | NEGative | EITHer)
        """
        return self.instrument.query(':ARM:SLOP?')
###########################

    @property
    def arm_source(self):
        return

    @arm_source.setter
    def arm_source(self, source):
        self.instrument.write(':ARM:SOUR {:s}'.format(source))

    @arm_source.getter
    def arm_source(self):
        """
        Select the triggering mode of the instrument by selecting the source of the arming signal
        (Use :ARM:SENSe EDGE | LEVel to choose between triggered and gated):

        COMMAND    | Triggering source   | Mode
        IMMediate  | Internal oscillator | CONTINUOUS mode
        INTernal2  | PLL                 | TRIGGERED|GATED by PLL
        EXTernal1  | EXT INPUT           | TRIGGERED|GATED by EXT IN
        MANual     | MAN key             | TRIGGERED|GATED by MANKey

        Argument:
        source -- string, (IMMediate | INTernale | EXTernal1)
        """
        return self.instrument.query(':ARM:SOUR?')
# Trigger
# 3

    @property
    def trigger_count(self):
        return

    @trigger_count.setter
    def trigger_count(self, count):
        self.instrument.write(':TRIG:COUN {:d}'.format(count))

    @trigger_count.getter
    def trigger_count(self):
        """
        Set the number of trigger events (pulse periods) to be generated for 
        each arming event. This corresponds to selecting the event mode on the Mode/Trigger screen:

        BURST of     Set a trigger count of 2 to 65536 so that a burst of 2 to
                     65536 pulse periods is generated for each arming event. 
                     Switch off pattern mode so that a pulse (or double-pulse)
                     is generated in each pulse period. (:DIG:PATT OFF)- instrument is in burst mode

        PATTERN of   Set a trigger count of 2 to 16384 so that a burst of 2 to
                     16384 pulse periods is generated for each arming event.
                     Switch on pattern mode so that the pattern memory is used
                     to generate the pulses. (:DIG:PATT ON)- instrument is in pattern mode

        Argument:
        count -- integer, from 2 to 16384 if :DIG:PATT:ON:, otherwise from 1 to 65536
        """
        return self.instrument.query(':TRIG:COUN?')
# 3

    @property
    def trigger_impedance(self):
        return

    @trigger_impedance.setter
    def trigger_impedance(self, impedance):
        self.instrument.write(':TRIG:IMP {:g}'.format(impedance))

    @trigger_impedance.getter
    def trigger_impedance(self):
        """
        Set the input impedance of the CLK IN connector. Note that only two
        settings are available. If you try to program any other value,
        it will be rounded to one of the specified values.

        Argument:
        impedance -- float, (50 OHM | 10 KOHM)
        """
        return self.instrument.query(':TRIG:IMP?')
# 3

    @property
    def trigger_level(self):
        return

    @trigger_level.setter
    def trigger_level(self, level):
        self.instrument.write(':TRIG:LEV {:g}'.format(level))

    @trigger_level.getter
    def trigger_level(self):
        """
        Set the triggering threshold of the CLK IN connector.

        Argument:
        level -- float, from -10V to +10 V
        """
        return self.instrument.query(':TRIG:LEV?')
# 3

    @property
    def trigger_slope(self):
        return

    @trigger_slope.setter
    def trigger_slope(self, slope):
        self.instrument.write(':TRIG:SLOP {:s}'.format(slope))

    @trigger_slope.getter
    def trigger_slope(self):
        """
        Set the trigger slope for the pulse period triggering signal applied to the CLK IN connector.

        Argument:
        slope -- string, (POSitive | NEGative)

        """
        return self.instrument.query(':TRIG:SLOP?')
# 3

    @property
    def trigger_source(self):
        return

    @trigger_source.setter
    def trigger_source(self, source):
        self.instrument.write(':TRIG:SOUR {:s}'.format(source))

    @trigger_source.getter
    def trigger_source(self):
        """
        Set the pulse-period source of the Agilent 81110A by selecting the
        source of the pulse period trigger signal:

        Pulse-period sources set by :TRIG:SOUR

        COMMAND   | Pulse-period source
        IMMediate | internal oscillator
        INTernal2 | internal PLL
        EXTernal2 | CLK IN

        Argument:
        source -- string, (IMMediate | INTernal2 | EXTernal2)
        """
        return self.instrument.query(':TRIG:SOUR?')
# 33
# Digital
###########################

    @property
    def digital_pattern_data(self):
        return

    @digital_pattern_data.setter
    def digital_pattern_data(self, data):
        self.instrument.write(
            ':DIG:PATT:DATA1 #{:d}{:d}{:s}'.format(len('{:d}'.format(len(data))), len(data), data))

    @digital_pattern_data.getter
    def digital_pattern_data(self):
        """
        Set the pattern data of OUTP 1 starting from Bit 1.
        The <data> is an arbitrary block of program data as defined in IEEE 488.2 7.7.6.2, for example:

        #2161000100010001000
        #        Start of block
        2        Length of the length of the data
        16       Length of the data
        10...00  16 bytes of data

        Arguments:
        data -- string
        """
        return self.instrument.query(':DIG:PATT:DATA1?')
###########################

    @property
    def digital_pattern_strobe_data(self):
        return

    @digital_pattern_strobe_data.setter
    def digital_pattern_strobe_data(self, data):

        self.instrument.write(
            ':DIG:PATT:DATA3 #{:d}{:d}{:s}'.format(len(len(data)), len(data), data))

    @digital_pattern_strobe_data.getter
    def digital_pattern_strobe_data(self):
        """
        Set the pattern data of STROBE OUT starting from Bit 1.
        The <data> is an arbitrary block of program data as defined in IEEE 488.2 7.7.6.2, for example:

        #2161000100010001000
        #        Start of block
        2        Length of the length of the data
        16       Length of the data
        10...00  16 bytes of data

        Arguments:
        data -- string
        """
        return self.instrument.query(':DIG:PATT:DATA3?')
###########################

    @property
    def digital_pattern_state(self):
        return

    @digital_pattern_state.setter
    def digital_pattern_state(self, state):
        self.instrument.write(':DIG:PATT {:d}'.format(state))

    @digital_pattern_state.getter
    def digital_pattern_state(self):
        """
        Enable and disable Pattern mode. Use :TRIG:COUN to program the length of the pattern.

        Argument:
        state -- integer, (0 | 1)
        """
        return self.instrument.query(':DIG:PATT?')
###########################

    @property
    def digital_pattern_update(self):
        return

    @digital_pattern_update.setter
    def digital_pattern_update(self, state):
        self.instrument.write(':DIG:PATT:UPD {:s}'.format(state))

    @digital_pattern_update.getter
    def digital_pattern_update(self):
        """
        Enable and disable the automatic updating of the pattern generating
        hardware following a :DIG:PATT:DATA command. Disable the automatic
        updating if you want to set up new pattern data in the instrument without
        affecting the pattern which is currently being generated.
        You can then update the hardware with the new pattern data by sending a :DIG:PATT:UPD ONCE command.

        Argument:
        state -- string, (ON | OFF | ONCE)
        """
        return self.instrument.query(':DIG:PATT:UPD?')
###########################

    @property
    def digital_pattern_format(self):
        return

    @digital_pattern_format.setter
    def digital_pattern_format(self, format):
        self.instrument.write(':DIG:SIGN1:FORM {:s}'.format(format))

    @digital_pattern_format.getter
    def digital_pattern_format(self):
        """
        Set the data format of channels 1 and 2 when using Pattern mode.
        If you don't specify a channel number in the command, channel 1 is assumed.

        RZ    Return to Zero. An RZ pulse is generated for each "1" in the data.
              You can vary the width, edges and levels of the pulse.

        NRZ   Non Return to Zero. A pulse of 100% dutycycle is generated for 
              each "1" in the data. You can vary the edges and levels of the pulse.

        Argument:
        format -- string, (RZ | NRZ)
        """
        return self.instrument.query(':DIG:SIGN1:FORM?')

# Output
###########################
    @property
    def output(self):
        return

    @output.setter
    def output(self, state):
        self.instrument.write(':OUTP1 {:d}'.format(state))

    @output.getter
    def output(self):
        """
        Switch the normal outputs on or off.

        Argument:
        state -- integer, (0 | 1)
        """
        return self.instrument.query(':OUTP1?')

###########################

    @property
    def output_impedance(self):
        return

    @output_impedance.setter
    def output_impedance(self, impedance):
        self.instrument.write(':OUTP1:IMP {:g}'.format(impedance))

    @output_impedance.getter
    def output_impedance(self):
        """
        Select the source impedance of the output connectors.
        Note that only two settings are available.
        If you try to program any other value, it will be rounded to one of the specified values.

        Argument:
        impedance -- float, (50OHM | 1 KHOM)
        """
        return self.instrument.query(':OUTP1:IMP?')
##########################

    @property
    def output_load_impedance(self):
        return

    @output_load_impedance.setter
    def output_load_impedance(self, impedance):
        self.instrument.write(':OUTP1:IMP:EXT {:g}'.format(impedance))

    @output_load_impedance.getter
    def output_load_impedance(self):
        """
        Select the expected load impedance of the device- under-test at the output connectors.
        If you have a non-50 Ω load, the output levels at the device-under-test will
        not be the levels you program or set via the frontpanel unless you 
        set the expected load using this command.

        Argument:
        impedance -- float, from 0.1 Ohm to 1 megaOhm
        """
        return self.instrument.query(':OUTP1:IMP:EXT?')
##########################

    @property
    def output_polarity(self):
        return

    @output_polarity.setter
    def output_polarity(self, polarity):
        self.instrument.write(':OUTP1:POL {:s}'.format(polarity))

    @output_polarity.getter
    def output_polarity(self):
        """
        Invert the signal at the outputs.

        Argument:
        polarity -- string, (NORMal | INVerted)
        """
        return self.instrument.query(':OUTP1:POL?')
##########################
# Source
##########################

    @property
    def source_current_amplitude(self):
        return

    @source_current_amplitude.setter
    def source_current_amplitude(self, amplitude):
        self.instrument.write(':CURR1 {:g}'.format(amplitude))

    @source_current_amplitude.getter
    def source_current_amplitude(self):
        """
        Select the amplitude current of the output signal.
        Note that to set the output levels in terms of current, you first have 
        to execute the [:SOURce]:HOLD CURRent command to enable the [:SOURce]:CURRent subsystem.
        The available current range is limited by the combination of:
            - Specified voltage limits
            - Actual output impedance setting :OUTPut:IMPedance
            - Actual expected load impedance setting: :OUTPut:IMPedance:EXTernal

        Argument:
        amplitude -- float
        """
        return self.instrument.query(':CURR1?')
##########################

    @property
    def source_current_offset(self):
        return

    @source_current_offset.setter
    def source_current_offset(self, offset):
        self.instrument.write(':CURR1:OFFS {:g}'.format(offset))

    @source_current_offset.getter
    def source_current_offset(self):
        """
        Select the offset current of the output signal.
        Note that to set the output levels in terms of current, you first have
        to execute the [:SOURce]:HOLD CURRent command to enable the :SOURce]:CURRent subsystem.
        The available current range is limited by the combination of:
            - Specified voltage limits
            - Actual output impedance setting :OUTPut:IMPedance
            - Actual expected load impedance setting

        Argument:
        offset -- float
        """
        return self.instrument.query(':CURR1:OFFS?')
##########################

    @property
    def source_current_high(self):
        return

    @source_current_high.setter
    def source_current_high(self, high):
        self.instrument.write(':CURR1:HIGH {:g}'.format(high))

    @source_current_high.getter
    def source_current_high(self):
        """
        Select the high-level current of the output signal.
        Note that to set the output levels in terms of current, you first have
        to execute [:SOURCE]:HOLD CURRent command to enable the [:SOURCE]:CURRent subsystem.
        The available current range is limited by the combination of:
            - Specified voltage limits
            - Actual output impedance setting :OUTPut:IMPedance
            - Actual expected load impedance setting: :OUTPut:IMPedance:EXTernal

        Argument:
        high -- float
        """
        return self.instrument.query(':CURR1:HIGH?')
##########################

    @property
    def source_current_low(self):
        return

    @source_current_low.setter
    def source_current_low(self, low):
        self.instrument.write(':CURR1:LOW {:g}'.format(low))

    @source_current_low.getter
    def source_current_low(self):
        """
        Select the low-level current of the output signal.
        Note that to set the output levels in terms of current, you first have
        to execute [:SOURCE]:HOLD CURRent command to enable the [:SOURCE]:CURRent subsystem.
        The available current range is limited by the combination of:
            - Specified voltage limits
            - Actual output impedance setting :OUTPut:IMPedance
            - Actual expected load impedance setting: :OUTPut:IMPedance:EXTernal

        Argument:
        high -- float
        """
        return self.instrument.query(':CURR1:LOW?')
##########################

    @property
    def source_current_lim_high(self):
        return

    @source_current_lim_high.setter
    def source_current_lim_high(self, high):
        self.instrument.write(':CURR1:LIM {:g}'.format(high))

    @source_current_lim_high.getter
    def source_current_lim_high(self):
        """
        Set the high-level current limit.
        If you switch on current limiting, the high-level current cannot be set above the programmed limit.

        Argument:
        high -- float
        """
        return self.instrument.query(':CURR1:LIM?')
##########################

    @property
    def source_current_lim_low(self):
        return

    @source_current_lim_low.setter
    def source_current_lim_low(self, low):
        self.instrument.write(':CURR1:LIM:LOW {:g}'.format(low))

    @source_current_lim_low.getter
    def source_current_lim_low(self):
        """
        Set the low-level current limit.
        If you switch on current limiting, the high-level current cannot be set above the programmed limit.

        Argument:
        low -- float
        """
        return self.instrument.query(':CURR1:LIM:LOW?')
##########################

    @property
    def source_current_lim_state(self):
        return

    @source_current_lim_state.setter
    def source_current_lim_state(self, state):
        self.instrument.write(':CURR1:LIM:STAT {:d}'.format(state))

    @source_current_lim_state.getter
    def source_current_lim_state(self):
        """
        Switches the output limits on or off.
        When you switch on the output limits cannot program the output-levels
        beyond the programmed limits, until you switch off the output limits.
        The limits apply whether you program high/low levels or amplitude/offset levels.

        Argument:
        state -- integer, (0 | 1)
        """
        return self.instrument.query(':CURR1:LIM:STAT?')
##########################

    @property
    def source_frequency(self):
        return

    @source_frequency.setter
    def source_frequency(self, frequency):
        self.instrument.write(':FREQ {:g}'.format(frequency))

    @source_frequency.getter
    def source_frequency(self):
        """
        Set the pulse frequency. Select the frequency source for the pulse frequency using :TRIGger:SOURce.
        The currently selected source is programmed by this command.
        Note that the specified limits and available resolution depend on the selected source.

        You cannot set the pulse frequency if you have selected the CLK IN connector
        as the frequency source (:TRIG:SOUR EXT2).

        Argument:
        frequency -- float, from 1 MHz to 330 MHz
        """
        return self.instrument.query(':FREQ?')
###########################

    def source_frequency_auto(self):
        """
        Measure the frequency at the CLK IN connector.
        If the CLK IN connector is the selected pulse frequency source, you can then read the measured value with :FREQ?
        """
        self.instrument.write(':FREQ:AUTO ONCE')

###########################

    @property
    def source_hold(self):
        return

    @source_hold.setter
    def source_hold(self, hold):
        self.instrument.write(':HOLD {:s}'.format(hold))

    @source_hold.getter
    def source_hold(self):
        """
        Enable either of the [:SOURce]:VOLTage or [:SOURce]:CURRent subsystems.

        You can control the signal levels of the instrument outputs in terms of voltage or current.

        Argument:
        hold -- string, (VOLTage | CURRent)
        """
        return self.instrument.query(':HOLD?')
##########################

    @property
    def source_phase(self):
        return

    @source_phase.setter
    def source_phase(self, phase):
        self.instrument.write(':PHAS1 {:g}'.format(phase))

    @source_phase.getter
    def source_phase(self):
        """
        Use this command to set/read the relative phase delay of the output signal.
        This is equivalent to setting an absolute or percentage pulse delay with [:SOURce]:PULSe:DELay.

        If you want the phase delay to remain constant when the pulse period is
        varied (rather than the absolute pulse delay) use [:SOURce]:PULSe:DELay[1|2]:HOLD PRATio.

        Programming the pulse phase also executes [:SOURce]:PULSe:HOLD PHASe so
        that the pulse phase is held constant when the signal frequency is changed.

        Argument:
        phase -- float, without a suffix is interpreted as RAD
        """
        return self.instrument.query(':PHAS1?')
##########################

    @property
    def source_pulse_dcycle(self):
        return

    @source_pulse_dcycle.setter
    def source_pulse_dcycle(self, dcyc):
        self.instrument.write(':PULS:DCYC1 {:g}'.format(dcyc))

    @source_pulse_dcycle.getter
    def source_pulse_dcycle(self):
        """
        Set the dutycycle of the pulse signal. If you want to set an absolute 
        pulse width use [:SOURce]:PULSe:WIDTh[1|2].

        If you want the pulse dutycycle to remain constant when the pulse period 
        is varied (rather than the absolute pulse width), use :SOURce]:PULSe:HOLD[1|2] DCYCle

        Argument:
        dcyc -- float, from 0.001 to 99.9
        """
        return self.instrument.query(':PULS:DCYC1?')
##########################

    @property
    def source_pulse_delay(self):
        return

    @source_pulse_delay.setter
    def source_pulse_delay(self, delay):
        self.instrument.write(':PULS:DEL1 {:g}'.format(delay))

    @source_pulse_delay.getter
    def source_pulse_delay(self):
        """
        Set the pulse delay. Delay is the time between the start of the pulse 
        period and the start of the leading edge of the pulse.

        If you want the pulse delay to remain constant when the pulse period is
        varied (rather than the phase delay) use [:SOURce]:PULSe:DELay[1|2]:HOLD TIME.      

        Argument:
        delay -- float, from 0.00 ns to 999 s
        """
        return self.instrument.query(':PULS:DEL1?')
##########################

    @property
    def source_pulse_delay_hold(self):
        return

    @source_pulse_delay_hold.setter
    def source_pulse_delay_hold(self, hold):
        self.instrument.write(':PULS:DEL1:HOLD {:s}'.format(hold))

    @source_pulse_delay_hold.getter
    def source_pulse_delay_hold(self):
        """
        Set the coupling between the pulse period and the pulse delay:
        TIME    The absolute pulse delay is held fixed when the pulse period is varied (Pulse phase varies).
        PRATio  The pulse phase delay (delay as ratio of period) is held fixed when the pulse period is varied (Pulse delay varies.

        Argument:
        hold -- string, (TIME | PRATio)
        """
        return self.instrument.query(':PULS:DEL1:HOLD?')
##########################

    @property
    def source_pulse_delay_unit(self):
        return

    @source_pulse_delay_unit.setter
    def source_pulse_delay_unit(self, unit):
        self.instrument.write(':PULS:DEL1:UNIT {:s}'.format(unit))

    @source_pulse_delay_unit.getter
    def source_pulse_delay_unit(self):
        """
        Set the default units for the pulse-delay parameter. 
        The default unit of a parameter is the unit used when the parameter is 
        programmed to a value without a unit suffix.

        Argument:
        unit -- string, (S| SEC | PCT | DEG | RAD)
        """
        return self.instrument.query(':PULS:DEL1:UNIT?')
##########################

    @property
    def source_pulse_double(self):
        return

    @source_pulse_double.setter
    def source_pulse_double(self, state):
        self.instrument.write(':PULS:DOUB1 {:d}'.format(state))

    @source_pulse_double.getter
    def source_pulse_double(self):
        """
        Switch double-pulse mode on or off. In double- pulse mode two pulses 
        are generated per pulse period and the delay between the leading edges 
        of the first and second pulse can be adjusted.

        Argument:
        state -- integer, (0 | 1)
        """
        return self.instrument.query(':PULS:DOUB1?')
##########################

    @property
    def source_pulse_double_delay(self):
        return

    @source_pulse_double_delay.setter
    def source_pulse_double_delay(self, delay):
        self.instrument.write(':PULS:DOUB1:DEL {:g}'.format(delay))

    @source_pulse_double_delay.getter
    def source_pulse_double_delay(self):
        """
        Set the delay between the leading edges of the two pulses in double-pulse mode.
        The first pulse always starts at the start of the pulse period.

        If you want the double-delay to remain constant when the pulse period is
        varied (rather than the double-delay as percentage of period) use [:SOURce]:PULSe:DOUBle[1|2]:DELay:HOLD TIME.

        Argument:
        delay -- float, from 3.03 ns to 999.5 s (period - width - 1.5 ns). min period 6.06 ns
        """
        return self.instrument.query(':PULS:DOUB1:DEL?')
##########################

    @property
    def source_pulse_double_hold(self):
        return

    @source_pulse_double_hold.setter
    def source_pulse_double_hold(self, hold):
        self.instrument.write(':PULS:DOUB1:DEL:HOLD {:g}'.format(hold))

    @source_pulse_double_hold.getter
    def source_pulse_double_hold(self):
        """
        Set the coupling between the pulse period and the double-pulse delay:
        TIME    The absolute double-pulse delay is held fixed when the pulse period is varied (Pulse phase varies).
        PRATio  The double-pulse phase delay (delay as ratio of period) is held fixed when the pulse period is varied (Pulse delay varies.

        Argument:
        hold -- string, (TIME | PRATio)
        """
        return self.instrument.query(':PULS:DOUB1:DEL:HOLD?')
##########################

    @property
    def source_pulse_double_unit(self):
        return

    @source_pulse_double_unit.setter
    def source_pulse_double_unit(self, unit):
        self.instrument.write(':PULS:DOUB1:DEL:UNIT {:s}'.format(unit))

    @source_pulse_double_unit.getter
    def source_pulse_double_unit(self):
        """
        Set the default units for the double-delay parameter. 
        The default unit of a parameter is the unit used when the parameter is 
        programmed to a value without a unit suffix.

        Argument:
        unit -- string, (S| SEC | PCT)
        """
        return self.instrument.query(':PULS:DOUB1:DEL:UNIT?')
##########################

    @property
    def source_pulse_hold(self):
        return

    @source_pulse_hold.setter
    def source_pulse_hold(self, hold):
        self.instrument.write(':PULS:HOLD {:s}'.format(hold))

    @source_pulse_hold.getter
    def source_pulse_hold(self):
        """
        Set whether the pulse width, the pulse-dutycycle or the pulse-trailing-edge 
        delay is held constant when the pulse period is changed.

        Argument:
        hold -- string, (WIDTh | DCYCle | TDELay)
        """
        return self.instrument.query(':PULS:HOLD?')
##########################

    @property
    def source_pulse_period(self):
        return

    @source_pulse_period.setter
    def source_pulse_period(self, period):
        self.instrument.write(':PULS:PER {:g}'.format(period))

    @source_pulse_period.getter
    def source_pulse_period(self):
        """
        Set the pulse period. Select the pulse-period source using :TRIGger:SOURce. 
        The currently selected source is programmed by this command.
        Note that the specified limits and available resolution depend on the selected source.

        You cannot set the pulse period if you have selected the CLK IN
        connector as the frequency source (:TRIG:SOUREXT2).

        Argument:
        period -- float, from 3.03 ns to 999.5 s
        """
        return self.instrument.query(':PULS:PER?')
##########################

    def source_pulse_period_auto(self):
        """
        Measure the period at the CLK IN connector. 
        If the CLK IN connector is the selected pulse-period source,
        you can then read the measured value with :PULS:PER?
        """
        self.instrument.write(':PULS:PER ONCE')
##########################

    @property
    def source_pulse_tdelay(self):
        return

    @source_pulse_tdelay.setter
    def source_pulse_tdelay(self, tdelay):
        self.instrument.write(':PULS:TDEL1 {:g}'.format(tdelay))

    @source_pulse_tdelay.getter
    def source_pulse_tdelay(self):
        """
        Set the delay of the trailing edge of the pulse relative to the start of the pulse period. 
        This is an alternative method of programming the pulse width.

        Argument:
        tdelay -- float, from 1.5 ns to 999.5 s (period - 1.5 ns)
        """
        return self.instrument.query(':PULS:TDEL1?')
##########################

    @property
    def source_pulse_transition_hold(self):
        return

    @source_pulse_transition_hold.setter
    def source_pulse_transition_hold(self, hold):
        self.instrument.write(':PULS:TRAN1:HOLD {:s}'.format(hold))

    @source_pulse_transition_hold.getter
    def source_pulse_transition_hold(self):
        """
        Set the coupling between transition times and the pulse width:
        TIME    The absolute transition times are held when the pulse width is varied.
        WRATio  The ratio of transition time to pulse width is held when the pulse width is varied.

        Argument:
        hold -- string, (TIME | WRATio)
        """
        return self.instrument.query(':PULS:TRAN1:HOLD?')
##########################

    @property
    def source_pulse_transition_unit(self):
        return

    @source_pulse_transition_unit.setter
    def source_pulse_transition_unit(self, unit):
        self.instrument.write(':PULS:TRAN1:UNIT {:s}'.format(unit))

    @source_pulse_transition_unit.getter
    def source_pulse_transition_unit(self):
        """
        Set the default units for the pulse transition-times. The default unit is
        used when the parameter is programmed to a value without a unit suffix.

        Argument:
        unit -- string, (S| SEC | PCT)
        """
        return self.instrument.query(':PULS:TRAN1:UNIT?')
##########################

    @property
    def source_pulse_transition(self):
        return

    @source_pulse_transition.setter
    def source_pulse_transition(self, time):
        self.instrument.write(':PULS:TRAN1 {:g}'.format(time))

    @source_pulse_transition.getter
    def source_pulse_transition(self):
        """
        Set the transition time of the pulse-leading- edge.
        Note that the leading and trailing edges of the pulse have to fit within the defined pulse width.

        Trailing edge = Leading edge if :PULS:TRAN:TRA:AUTO ON.
        This is the default condition.
        Use :PULS:TRAN:TRA:AUTO OFF to enable independent programming of the
        trailing edge within a 1:20 ratio for the ranges.

        Argument:
        time -- float, (0.8 ns | 1.6 ns)
        """
        return self.instrument.query(':PULS:TRAN1?')
##########################

    @property
    def source_pulse_transition_trailing(self):
        return

    @source_pulse_transition_trailing.setter
    def source_pulse_transition_trailing(self, time):
        self.instrument.write(':PULS:TRAN1:TRA {:g}'.format(time))

    @source_pulse_transition_trailing.getter
    def source_pulse_transition_trailing(self):
        """
        Set the transition time of the pulse-trailing- edge. 
        Note that the leading and trailing edges of the pulse have to fit within the defined pulse width.

        Trailing edge = Leading edge if :PULS:TRAN:TRA:AUTO ON.
        This is the default condition.
        Use :PULS:TRAN:TRA:AUTO OFF to enable independent programming of the
        trailing edge within a 1:20 ratio for the ranges.

        Argument:
        time -- float, (0.8 ns | 1.6 ns)
        """
        return self.instrument.query(':PULS:TRAN1:TRA?')
##########################

    @property
    def source_pulse_transition_automatic(self):
        return

    @source_pulse_transition_automatic.setter
    def source_pulse_transition_automatic(self, state):
        self.instrument.write(':PULS:TRAN1:TRA:AUTO {:s}'.format(state))

    @source_pulse_transition_automatic.getter
    def source_pulse_transition_automatic(self):
        """
        Set the automatic coupling of the pulse- trailing-edge transition time to the leading-edge transition time.

        ON    The trailing-edge transition time is automatically set to the
              same value as the leading edge, and is updated automatically each
              time the leading-edge transition time changes.

        OFF   The trailing-edge transition time is independently programmable.

        ONCE  The trailing-edge transition time is set ONCE to the same value as the leading edge.

        Argument:
        state -- string, (ON | OFF | ONCE)
        """
        return self.instrument.query(':PULS:TRAN1:TRA:AUTO?')
##########################

    @property
    def source_pulse_trigger_level(self):
        return

    @source_pulse_trigger_level.setter
    def source_pulse_trigger_level(self, state):
        self.instrument.write(':PULS:TRIG1:VOLT {:s}'.format(state))

    @source_pulse_trigger_level.getter
    def source_pulse_trigger_level(self):
        """
        Set the output levels at the TRIGGER OUT connector.

        Argument:
        state -- string, (TTL | ECL)
        """
        return self.instrument.query(':PULS:TRIG1:VOLT?')
##########################

    @property
    def source_pulse_width(self):
        return

    @source_pulse_width.setter
    def source_pulse_width(self, width):
        self.instrument.write(':PULS:WIDT1 {:g}'.format(width))

    @source_pulse_width.getter
    def source_pulse_width(self):
        """
        Set the width of the pulse signal. If you want to set width as
        dutycycle use [:SOURce]:PULSe:DCYCle[1|2].

        If you want the pulse width to remain constant when the pulse period is
        varied (rather than the dutycycle) use [:SOURce]:PULSe:HOLD[1|2] WIDTh.

        Argument:
        width -- float, from 3.03 ns to 999.0 s (period - 3.03 ns)
        """
        return self.instrument.query(':PULS:WIDT1?')
##########################

    @property
    def pll_reference_source(self):
        return

    @pll_reference_source.setter
    def pll_reference_source(self, source):
        self.instrument.write(':ROSC:SOUR {:s}'.format(source))

    @pll_reference_source.getter
    def pll_reference_source(self):
        """
        Set the reference source for the PLL. If you select the external reference 
        (CLK IN connector) you can choose to use a 5 MHz or 10 MHz reference signal using :ROSC:EXT:FREQ.

        INTernal    Lock the PLL to its internal reference
        EXTernal    Lock the PLL to a reference signal at the CLK IN connector. 
                    The external refer- ence signal can be 5 or 10 MHz.

        Argument:
        source -- string, (INTernal | EXTernal)
        """
        return self.instrument.query(':ROSC:SOUR?')
##########################

    @property
    def pll_reference_source_frequency(self):
        return

    @pll_reference_source_frequency.setter
    def pll_reference_source_frequency(self, frequency):
        self.instrument.write(':ROSC:EXT:FREQ {:g}'.format(frequency))

    @pll_reference_source_frequency.getter
    def pll_reference_source_frequency(self):
        """
        Set the expected reference frequency for the PLL at the CLK IN connector. 
        The external reference can be a 5 or 10 MHz signal. 
        Note that if you program any value other than the two specified values,
        the value will be set to the nearest of the two specified values.

        Argument:
        frequency -- float, (5 MHz | 10 MHz)
        """
        return self.instrument.query(':ROSC:EXT:FREQ?')
##########################

    @property
    def output_voltage_amplitude(self):
        return

    @output_voltage_amplitude.setter
    def output_voltage_amplitude(self, amplitude):
        self.instrument.write(':VOLT1 {:g}'.format(amplitude))

    @output_voltage_amplitude.getter
    def output_voltage_amplitude(self):
        """
        Set the amplitude voltage of the output signal. Note that to set the 
        output levels in terms of voltage, you first have to execute
        the [:SOURce]:HOLD VOLTage command to enable the [:SOURce]:VOLTage subsystem.

        The available voltage range is limited by the combination of:
            - Specified current limits
            - Actual output Impedance setting :OUTPut:IMPedance
            - Actual expected load impedance setting: :OUTput:IMPedance:EXTernal

        Argument:
        amplitude -- float, from 100 mVpp to 10 Vpp
        """
        return self.instrument.query(':VOLT1?')
##########################

    @property
    def output_voltage_offset(self):
        return

    @output_voltage_offset.setter
    def output_voltage_offset(self, offset):
        self.instrument.write(':VOLT1:OFFS {:g}'.format(offset))

    @output_voltage_offset.getter
    def output_voltage_offset(self):
        """
        Set the offset voltage of the output signal. Note that to set the
        output levels in terms of voltage, you first have to execute
        the [:SOURce]:HOLD VOLTage command to enable the [:SOURce]:VOLtage subsystem.

        The available voltage range is limited by the combination of:
            - Specified current limits
            - Actual output Impedance setting :OUTPut:IMPedance
            - Actual expected load impedance setting: :OUTput:IMPedance:EXTernal

        Argument:
        offset -- float, from -10V to +10Vp
        """
        return self.instrument.query(':VOLT1:OFFS?')
##########################

    @property
    def output_voltage_high(self):
        return

    @output_voltage_high.setter
    def output_voltage_high(self, high):
        self.instrument.write(':VOLT1:HIGH {:g}'.format(high))

    @output_voltage_high.getter
    def output_voltage_high(self):
        """
        Set the high-level voltage of the output signal. Note that to set the
        output levels in terms of voltage, you first have to execute
        the [:SOURce]:HOLD VOLTage command to enable the [:SOURce]:VOLTage subsystem.

        The available voltage range is limited by the combination of:
            - Specified current limits
            - Actual output Impedance setting :OUTPut:IMPedance
            - Actual expected load impedance setting: :OUTput:IMPedance:EXTernal

        Argument:
        high -- float, from -9.90V to +10Vp
        """
        return self.instrument.query(':VOLT1:HIGH?')
##########################

    @property
    def output_voltage_low(self):
        return

    @output_voltage_low.setter
    def output_voltage_low(self, low):
        self.instrument.write(':VOLT1:LOW {:g}'.format(low))

    @output_voltage_low.getter
    def output_voltage_low(self):
        """
        Set the low-level voltage of the output signal. Note that to set the
        output levels in terms of voltage, you first have to execute
        the [:SOURce]:HOLD VOLTage command to enable the [:SOURce]:VOLTage subsystem.

        The available voltage range is limited by the combination of:
            - Specified current limits
            - Actual output Impedance setting :OUTPut:IMPedance
            - Actual expected load impedance setting: :OUTput:IMPedance:EXTernal

        Argument:
        high -- float, from -10V to +9.90Vp
        """
        return self.instrument.query(':VOLT1:LOW?')
##########################

    @property
    def output_voltage_limit_high(self):
        return

    @output_voltage_limit_high.setter
    def output_voltage_limit_high(self, limit):
        self.instrument.write(':VOLT1:LIM {:g}'.format(limit))

    @output_voltage_limit_high.getter
    def output_voltage_limit_high(self):
        """
        Set the high-level voltage limit. If you switch on voltage limiting,
        the high-level voltage cannot be set above the programmed limit.

        Note that the voltage is not limited by the output hardware, this is a software limit.

        Argument:
        limit -- float
        """
        return self.instrument.query(':VOLT1:LIM?')
##########################

    @property
    def output_voltage_limit_low(self):
        return

    @output_voltage_limit_low.setter
    def output_voltage_limit_low(self, limit):
        self.instrument.write(':VOLT1:LIM:LOW {:g}'.format(limit))

    @output_voltage_limit_low.getter
    def output_voltage_limit_low(self):
        """
        Set the low-level voltage limit. If you switch on voltage limiting,
        the low-level voltage cannot be set above the programmed limit.

        Note that the voltage is not limited by the output hardware, this is a software limit.

        Argument:
        limit -- float
        """
        return self.instrument.query(':VOLT1:LIM:LOW?')
##########################

    @property
    def output_voltage_limit_state(self):
        return

    @output_voltage_limit_state.setter
    def output_voltage_limit_state(self, state):
        self.instrument.write(':VOLT1:LIM:STAT {:d}'.format(state))

    @output_voltage_limit_state.getter
    def output_voltage_limit_state(self):
        """
        Switch the output limits on or off. When you switch on the output limits 
        cannot program the output levels beyond the programmed limits,
        until you switch off the voltage limits. 
        The limits apply whether you program high/low levels or amplitude/offset levels.

        Argument:
        state -- integer, (0 | 1)
        """
        return self.instrument.query(':VOLT1:LIM:STAT?')
