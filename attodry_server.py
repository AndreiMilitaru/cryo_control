# author: Andrei Militaru
# date: 13th February 2023
"""
Server side of the socket-based server-client control of the AttoDRY800 cryostat.
I started with the original design found in the optomechanics library, expanded it
and adapted it for our new purposes.
"""

#!/usr/bin/env python3

import socket
from attoDLLwrapper import AttoDryAPI
import json
import sys
sys.path.append('C:\\')
from cryolev.experiment_monitor.drivers.Thyra import measure
from threading import Thread, Lock


class ConnectionHandler(Thread):
    def __init__(self, conn, addr, lock, attoDLLwrapper):
        Thread.__init__(self)
        self.conn = conn
        self.addr = addr
        self.lock = lock
        self.attoDLLwrapper = attoDLLwrapper

    def send_msg(self, dic):
        msg = b'DP_START' + json.dumps(dic).encode('utf-8') + b'DP_STOP'
        self.conn.sendall(msg)

    def run(self):
        while True:
            print('Connected by', self.addr)
            while True:
                data_full = self.conn.recv(1024)
                if not data_full:
                    break

                if data_full == b'ASK_ATTO_DATAPOINT':
                    self.lock.acquire()
                    _4Ktemp = self.attoDLLwrapper.get4KStageTemperature()
                    sampleTemp = self.attoDLLwrapper.getSampleTemperature()
                    pressure = self.attoDLLwrapper.getPressure()
                    self.lock.release()
                    tmp = {'4KstageTemp': _4Ktemp, 'pressure': pressure, 'SampleTemp': sampleTemp}
                    msg = b'DP_START' + json.dumps(tmp).encode('utf-8') + b'DP_STOP'
                    self.conn.sendall(msg)

                elif data_full == b'ASK_4K_TEMPERATURE':
                    self.lock.acquire()
                    _4Ktemp = self.attoDLLwrapper.get4KStageTemperature()
                    self.lock.release()
                    tmp = {'4KstageTemp': _4Ktemp}
                    self.send_msg(tmp)

                elif data_full == b'ASK_SAMPLE_TEMPERATURE':
                    self.lock.acquire()
                    _sampleTemp = self.attoDLLwrapper.getSampleTemperature()
                    self.lock.release()
                    tmp = {'SampleTemp': _sampleTemp}
                    self.send_msg(tmp)

                elif data_full == b'ASK_PRESSURE':
                    self.lock.acquire()
                    _pressure = self.attoDLLwrapper.getPressure()
                    self.lock.release()
                    tmp = {'pressure': _pressure}
                    self.send_msg(tmp)

                elif data_full == b'ASK_THYRA_PRESSURE':
                    self.lock.acquire()
                    try:
                        _thyra = measure.measure('COM9', verbose=False)
                    except:
                        _thyra = -1
                    self.lock.release()
                    tmp = {'thyra_pressure': _thyra}
                    self.send_msg(tmp)

                elif data_full == b'IS_COOLING':
                    self.lock.acquire()
                    _is_reaching_base_temperature = self.attoDLLwrapper.is_reaching_base_temperature()
                    self.lock.release()
                    tmp = {'is_reaching_base_temperature': _is_reaching_base_temperature}
                    self.send_msg(tmp)

                elif data_full == b'IS_PUMPING':
                    self.lock.acquire()
                    _is_pumping = self.attoDLLwrapper.is_pumping()
                    self.lock.release()
                    tmp = {'is_pumping': _is_pumping}
                    self.send_msg(tmp)

                elif data_full == b'IS_EXCHANGING_SAMPLE':
                    self.lock.acquire()
                    _is_exchanging_sample = self.attoDLLwrapper.is_exchanging_sample()
                    self.lock.release()
                    tmp = {'is_exchanging_sample': _is_exchanging_sample}
                    self.send_msg(tmp)

                elif data_full == b'IS_HEATER_ON':
                    self.lock.acquire()
                    _is_heater_on = self.attoDLLwrapper.is_exchange_heater_on()
                    self.lock.release()
                    tmp = {'is_heater_on': _is_heater_on}
                    self.send_msg(tmp)

                elif data_full == b'HELIUM_TEMPERATURE':
                    self.lock.acquire()
                    _helium_temperature = self.attoDLLwrapper.helium_temperature()
                    self.release()
                    tmp = {'helium_temperature': _helium_temperature}
                    self.send_msg(tmp)

                elif data_full == b'IS_SAMPLE_EXCHANGE_READY':
                    self.lock.acquire()
                    _is_sample_exchange_ready = self.attoDLLwrapper.is_sample_exchange_ready()
                    self.lock.release()
                    tmp = {'is_sample_exchange_ready': _is_sample_exchange_ready}
                    self.send_msg(tmp)

                elif data_full == b'OUTLET_PRESSURE':
                    self.lock.acquire()
                    _outlet_pressure = self.attoDLLwrapper.outlet_pressure()
                    self.lock.release()
                    tmp = {'outlet_pressure': _outlet_pressure}
                    self.send_msg(tmp)

                elif data_full == b'TURBO_PUMP_FREQUENCY':
                    self.lock.acquire()
                    _turbo_pump_frequency = self.attoDLLwrapper.turbo_pump_frequency()
                    self.lock.release()
                    tmp = {'turbo_pump_frequency': _turbo_pump_frequency}
                    self.send_msg(tmp)

                elif data_full == b'HEATER_POWER':
                    self.lock.acquire()
                    _heater_power = self.attoDLLwrapper.heater_power()
                    self.lock.release()
                    tmp = {'heater_power': _heater_power}
                    self.send_msg(tmp)

                elif data_full == b'IS_BREAK_VACUUM_VALVE_OPEN':
                    self.lock.acquire()
                    _is_break_vacuum_valve_open = self.attoDLLwrapper.is_break_vacuum_valve_open()
                    self.lock.release()
                    tmp = {'is_break_vacuum_valve_open': _is_break_vacuum_valve_open}
                    self.send_msg(tmp)

                elif data_full == b'IS_SAMPLE_SPACE_VALVE_OPEN':
                    self.lock.acquire()
                    _is_sample_space_valve_open = self.attoDLLwrapper.is_sample_space_valve_open()
                    self.lock.release()
                    tmp = {'is_sample_space_valve_open': _is_sample_space_valve_open}
                    self.send_msg(tmp)

                elif data_full == b'IS_PUMP_VALVE_OPEN':
                    self.lock.acquire()
                    _is_pump_valve_open = self.attoDLLwrapper.is_pump_valve_open()
                    self.lock.release()
                    tmp = {'is_pump_valve_open': _is_pump_valve_open}
                    self.send_msg(tmp)

                elif data_full == b'TOGGLE_PUMP':
                    self.lock.acquire()
                    _ = self.attoDLLwrapper.toggle_pump()
                    self.lock.release()
                    tmp = {'successful': True}
                    self.send_msg(tmp)

                elif data_full == b'TOGGLE_PUMP_VALVE':
                    self.lock.acquire()
                    _ = self.attoDLLwrapper.toggle_pump_valve()
                    self.lock.release()
                    tmp = {'successful': True}
                    self.send_msg(tmp)

                elif data_full == b'TOGGLE_SAMPLE_SPACE_VALVE':
                    self.lock.acquire()
                    _ = self.attoDLLwrapper.toggle_sample_space_valve()
                    self.lock.release()
                    tmp = {'successful': True}
                    self.send_msg(tmp)

                elif data_full == b'TOGGLE_BREAK_VACUUM_VALVE':
                    self.lock.acquire()
                    _ = self.attoDLLwrapper.toggle_break_vacuum_valve()
                    self.lock.release()
                    tmp = {'successful': True}
                    self.send_msg(tmp)

                elif data_full == b'START_SAMPLE_EXCHANGE':
                    self.lock.acquire()
                    _ = self.attoDLLwrapper.start_sample_exchange()
                    self.lock.release()
                    tmp = {'successful': True}
                    self.send_msg(tmp)

                elif data_full == b'REACH_BASE_TEMPERATURE':
                    self.lock.acquire()
                    _ = self.attoDLLwrapper.go_to_base_temperature()
                    self.lock.release()
                    tmp = {'successful': True}
                    self.send_msg(tmp)

                elif data_full == b'CONFIRM':
                    self.lock.acquire()
                    _ = self.attoDLLwrapper.confirm()
                    self.lock.release()
                    tmp = {'successful': True}
                    self.send_msg(tmp)

                elif data_full == b'CANCEL':
                    self.lock.acquire()
                    _ = self.attoDLLwrapper.cancel()
                    self.lock.release()
                    tmp = {'successful': True}
                    self.send_msg(tmp)

                else:
                    self.conn.sendall(b'Did not understand request')


class attoDRYMonitorServerThreaded(object):
    HOST = '10.144.56.95'  # used to be '10.144.56.73'
    PORT = 65433
    sock = None

    def __del__(self):
        self.sock.close()

    def __init__(self, N_listens=10):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.bind((self.HOST, self.PORT))
        self.sock.listen(N_listens)
        self.attoDLLwrapper = AttoDryAPI()
        self.cryostat_lock = Lock()
        self.clients = []
        self.handlers = []

    def start_server(self):
        while True:
            conn, addr = self.sock.accept()
            self.clients.append((conn, addr))
            handler = ConnectionHandler(conn, addr, self.cryostat_lock, self.attoDLLwrapper)
            self.handlers.append(handler)
            handler.start()


class attoDRYMonitorServer(object): 
    HOST = '10.144.56.95'  # used to be '10.144.56.73'
    PORT = 65433
    sock = None

    def __del__(self):
        self.sock.close()
        
    def __init__(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.bind((self.HOST, self.PORT))
        self.sock.listen()
        self.attoDLLwrapper = AttoDryAPI()
        self.cryostat_lock = Lock()

    def send_msg(self, dic):
        msg = b'DP_START' + json.dumps(dic).encode('utf-8') + b'DP_STOP'
        self.conn.sendall(msg)

    def start_server(self):
        while True:
            self.conn, addr = self.sock.accept()
            with self.conn:
                print('Connected by', addr)
                while True:
                    data_full = self.conn.recv(1024)
                    if not data_full:
                        break

                    if data_full == b'ASK_ATTO_DATAPOINT':
                        _4Ktemp = self.attoDLLwrapper.get4KStageTemperature()
                        sampleTemp = self.attoDLLwrapper.getSampleTemperature()
                        pressure = self.attoDLLwrapper.getPressure()
                        tmp = {'4KstageTemp': _4Ktemp, 'pressure': pressure, 'SampleTemp': sampleTemp}
                        msg = b'DP_START' + json.dumps(tmp).encode('utf-8') + b'DP_STOP'
                        self.conn.sendall(msg)

                    elif data_full == b'ASK_4K_TEMPERATURE':
                        _4Ktemp = self.attoDLLwrapper.get4KStageTemperature()
                        tmp = {'4KstageTemp' : _4Ktemp}
                        self.send_msg(tmp)

                    elif data_full == b'ASK_SAMPLE_TEMPERATURE':
                        _sampleTemp = self.attoDLLwrapper.getSampleTemperature()
                        tmp = {'SampleTemp': _sampleTemp}
                        self.send_msg(tmp)

                    elif data_full == b'ASK_PRESSURE':
                        _pressure = self.attoDLLwrapper.getPressure()
                        tmp = {'pressure': _pressure}
                        self.send_msg(tmp)

                    elif data_full == b'ASK_THYRA_PRESSURE':
                        _thyra = measure.measure('COM9', verbose=False)
                        tmp = {'thyra_pressure': _thyra}
                        self.send_msg(tmp)

                    elif data_full == b'IS_COOLING':
                        _is_reaching_base_temperature = self.attoDLLwrapper.is_reaching_base_temperature()
                        tmp = {'is_reaching_base_temperature': _is_reaching_base_temperature}
                        self.send_msg(tmp)

                    elif data_full == b'IS_PUMPING':
                        _is_pumping = self.attoDLLwrapper.is_pumping()
                        tmp = {'is_pumping': _is_pumping}
                        self.send_msg(tmp)

                    elif data_full == b'IS_EXCHANGING_SAMPLE':
                        _is_exchanging_sample = self.attoDLLwrapper.is_exchanging_sample()
                        tmp = {'is_exchanging_sample': _is_exchanging_sample}
                        self.send_msg(tmp)

                    elif data_full == b'IS_HEATER_ON':
                        _is_heater_on = self.attoDLLwrapper.is_exchange_heater_on()
                        tmp = {'is_heater_on': _is_heater_on}
                        self.send_msg(tmp)
                        
                    elif data_full == b'HELIUM_TEMPERATURE':
                        _helium_temperature = self.attoDLLwrapper.helium_temperature()
                        tmp = {'helium_temperature': _helium_temperature}
                        self.send_msg(tmp)

                    elif data_full == b'IS_SAMPLE_EXCHANGE_READY':
                        _is_sample_exchange_ready = self.attoDLLwrapper.is_sample_exchange_ready()
                        tmp = {'is_sample_exchange_ready': _is_sample_exchange_ready}
                        self.send_msg(tmp)

                    elif data_full == b'OUTLET_PRESSURE':
                        _outlet_pressure = self.attoDLLwrapper.outlet_pressure()
                        tmp = {'outlet_pressure': _outlet_pressure}
                        self.send_msg(tmp)
                        
                    elif data_full == b'TURBO_PUMP_FREQUENCY':
                        _turbo_pump_frequency = self.attoDLLwrapper.turbo_pump_frequency()
                        tmp = {'turbo_pump_frequency': _turbo_pump_frequency}
                        self.send_msg(tmp)

                    elif data_full == b'HEATER_POWER':
                        _heater_power = self.attoDLLwrapper.heater_power()
                        tmp = {'heater_power': _heater_power}
                        self.send_msg(tmp)
                        
                    elif data_full == b'IS_BREAK_VACUUM_VALVE_OPEN':
                        _is_break_vacuum_valve_open = self.attoDLLwrapper.is_break_vacuum_valve_open()
                        tmp = {'is_break_vacuum_valve_open': _is_break_vacuum_valve_open}
                        self.send_msg(tmp)
                        
                    elif data_full == b'IS_SAMPLE_SPACE_VALVE_OPEN':
                        _is_sample_space_valve_open = self.attoDLLwrapper.is_sample_space_valve_open()
                        tmp = {'is_sample_space_valve_open': _is_sample_space_valve_open}
                        self.send_msg(tmp)
                        
                    elif data_full == b'IS_PUMP_VALVE_OPEN':
                        _is_pump_valve_open = self.attoDLLwrapper.is_pump_valve_open()
                        tmp = {'is_pump_valve_open': _is_pump_valve_open}
                        self.send_msg(tmp)

                    elif data_full == b'TOGGLE_PUMP':
                        _ = self.attoDLLwrapper.toggle_pump()
                        tmp = {'successful': True}
                        self.send_msg(tmp)
                        
                    elif data_full == b'TOGGLE_PUMP_VALVE':
                        _ = self.attoDLLwrapper.toggle_pump_valve()
                        tmp = {'successful': True}
                        self.send_msg(tmp)
                        
                    elif data_full == b'TOGGLE_SAMPLE_SPACE_VALVE':
                        _ = self.attoDLLwrapper.toggle_sample_space_valve()
                        tmp = {'successful': True}
                        self.send_msg(tmp)
                        
                    elif data_full == b'TOGGLE_BREAK_VACUUM_VALVE':
                        _ = self.attoDLLwrapper.toggle_break_vacuum_valve()
                        tmp = {'successful': True}
                        self.send_msg(tmp)
                        
                    elif data_full == b'START_SAMPLE_EXCHANGE':
                        _ = self.attoDLLwrapper.start_sample_exchange()
                        tmp = {'successful': True}
                        self.send_msg(tmp)
                        
                    elif data_full == b'REACH_BASE_TEMPERATURE':
                        _ = self.attoDLLwrapper.go_to_base_temperature()
                        tmp = {'successful': True}
                        self.send_msg(tmp)
                        
                    elif data_full == b'CONFIRM':
                        _ = self.attoDLLwrapper.confirm()
                        tmp = {'successful': True}
                        self.send_msg(tmp)
                        
                    elif data_full == b'CANCEL':
                        _ = self.attoDLLwrapper.cancel()
                        tmp = {'successful': True}
                        self.send_msg(tmp)
                        
                    elif data_full == b'SHUT_DOWN':
                        self.sock.close()
                        break
                        
                    else:
                        self.conn.sendall(b'Did not understand request')


if __name__ == '__main__':
    #s = attoDRYMonitorServer()
    s = attoDRYMonitorServerThreaded()
    s.start_server()