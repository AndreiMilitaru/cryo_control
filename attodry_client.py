# author: Andrei Militaru
# date: 13th February 2023
"""
Client side of the socket-based server-client control of the AttoDRY800 cryostat.
I started with the original design found in the optomechanics library, expanded it
and adapted it for our new purposes.
"""

#!/usr/bin/env python3
import time
import socket
import json


class attoDRYMonitorClient(object):
    HOST = '10.144.56.95'  # used to be '10.144.56.73'
    PORT = 65433        # The port used by the server
    sock = None
    
    def __del__(self):
        self.sock.sendall(b'SHUT_DOWN')
        self.sock.close()

    def __init__(self, HOST=None, PORT=None):
        if HOST is not None:
            self.HOST = HOST
        if PORT is not None:
            self.PORT = PORT
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.connect((self.HOST, self.PORT))

    @staticmethod
    def decode_reception(msg):
        if msg is None:
            print('Connection to the attoDRY python server failed.')
            return None
        msg = msg.decode('utf-8')
        tmp = msg.split('DP_START')
        if len(tmp) == 2:
            tmp = tmp[1].split('DP_STOP')
            if len(tmp) == 2:
                return json.loads(tmp[0])
        else:
            print('Received message from the attoDRY pyhton server has unexpected format.')
            return None

    @property
    def thyra_pressure(self):
        self.sock.sendall(b'ASK_THYRA_PRESSURE')
        msg = self.sock.recv(1024)
        dic = self.decode_reception(msg)
        if dic is not None:
            return dic['thyra_pressure']
        else:
            print('Could not get anything.')
            return None

    def ask_datapoint(self):
        self.sock.sendall(b'ASK_ATTO_DATAPOINT')
        msg = self.sock.recv(1024)
        return self.decode_reception(msg)

    @property
    def temperature4K(self):
        self.sock.sendall(b'ASK_4K_TEMPERATURE')
        msg = self.sock.recv(1024)
        dic = self.decode_reception(msg)
        if dic is not None:
            return dic['4KstageTemp']
        else:
            print('Could not get anything.')
            return None

    @property
    def temperature_sample(self):
        self.sock.sendall(b'ASK_SAMPLE_TEMPERATURE')
        msg = self.sock.recv(1024)
        dic = self.decode_reception(msg)
        if dic is not None:
            return dic['SampleTemp']
        else:
            print('Could not get anything.')
            return None

    @property
    def pressure(self):
        self.sock.sendall(b'ASK_PRESSURE')
        msg = self.sock.recv(1024)
        dic = self.decode_reception(msg)
        if dic is not None:
            return dic['pressure']
        else:
            print('Could not get anything.')
            return None

    @property
    def is_reaching_base_temperature(self):
        self.sock.sendall(b'IS_COOLING')
        msg = self.sock.recv(1024)
        dic = self.decode_reception(msg)
        if dic is not None:
            return dic['is_reaching_base_temperature']
        else:
            print('Could not get anything.')
            return None

    @property
    def is_pumping(self):
        self.sock.sendall(b'IS_PUMPING')
        msg = self.sock.recv(1024)
        dic = self.decode_reception(msg)
        if dic is not None:
            return dic['is_pumping']
        else:
            print('Could not get anything.')
            return None

    @property
    def is_exchanging_sample(self):
        self.sock.sendall(b'IS_EXCHANGING_SAMPLE')
        msg = self.sock.recv(1024)
        dic = self.decode_reception(msg)
        if dic is not None:
            return dic['is_exchanging_sample']
        else:
            print('Could not get anything.')
            return None

    @property
    def is_heater_on(self):
        self.sock.sendall(b'IS_HEATER_ON')
        msg = self.sock.recv(1024)
        dic = self.decode_reception(msg)
        if dic is not None:
            return dic['is_heater_on']
        else:
            print('Could not get anything.')
            return None

    @property
    def is_sample_exchange_ready(self):
        self.sock.sendall(b'IS_SAMPLE_EXCHANGE_READY')
        msg = self.sock.recv(1024)
        dic = self.decode_reception(msg)
        if dic is not None:
            return dic['is_sample_exchange_ready']
        else:
            print('Could not get anything.')
            return None

    @property
    def outlet_pressure(self):
        self.sock.sendall(b'OUTLET_PRESSURE')
        msg = self.sock.recv(1024)
        dic = self.decode_reception(msg)
        if dic is not None:
            return dic['outlet_pressure']
        else:
            print('Could not get anything.')
            return None

    @property
    def heater_power(self):
        self.sock.sendall(b'HEATER_POWER')
        msg = self.sock.recv(1024)
        dic = self.decode_reception(msg)
        if dic is not None:
            return dic['heater_power']
        else:
            print('Could not get anything.')
            return None
        
    @property
    def turbo_pump_frequency(self):
        self.sock.sendall(b'TURBO_PUMP_FREQUENCY')
        msg = self.sock.recv(1024)
        dic = self.decode_reception(msg)
        if dic is not None:
            return dic['turbo_pump_frequency']
        else:
            print('Could not get anything.')
            return None
        
    @property
    def helium_temperature(self):
        self.sock.sendall(b'HELIUM_TEMPERATURE')
        msg = self.sock.recv(1024)
        dic = self.decode_reception(msg)
        if dic is not None:
            return dic['helium_temperature']
        else:
            print('Could not get anything.')
            return None
        
    @property
    def is_break_vacuum_valve_open(self):
        self.sock.sendall(b'IS_BREAK_VACUUM_VALVE_OPEN')
        msg = self.sock.recv(1024)
        dic = self.decode_reception(msg)
        if dic is not None:
            return dic['is_break_vacuum_valve_open']
        else:
            print('Could not get anything.')
            return None
        
    def toggle_pump(self):
        self.sock.sendall(b'TOGGLE_PUMP')
        msg = self.sock.recv(1024)
        dic = self.decode_reception(msg)
        if dic is not None:
            return dic['successful']
        else:
            print('Could not get anything.')
            return None
        
    def toggle_pump_valve(self):
        self.sock.sendall(b'TOGGLE_PUMP_VALVE')
        msg = self.sock.recv(1024)
        dic = self.decode_reception(msg)
        if dic is not None:
            return dic['successful']
        else:
            print('Could not get anything.')
            return None
        
    @property
    def is_pump_valve_open(self):
        self.sock.sendall(b'IS_PUMP_VALVE_OPEN')
        msg = self.sock.recv(1024)
        dic = self.decode_reception(msg)
        if dic is not None:
            return dic['is_pump_valve_open']
        else:
            print('Could not get anything.')
            return None
        
    @property
    def is_sample_space_valve_open(self):
        self.sock.sendall(b'IS_PUMP_VALVE_OPEN')
        msg = self.sock.recv(1024)
        dic = self.decode_reception(msg)
        if dic is not None:
            return dic['is_pump_valve_open']
        else:
            print('Could not get anything.')
            return None
        
    def toggle_sample_space_valve(self):
        self.sock.sendall(b'TOGGLE_SAMPLE_SPACE_VALVE')
        msg = self.sock.recv(1024)
        dic = self.decode_reception(msg)
        if dic is not None:
            return dic['successful']
        else:
            print('Could not get anything.')
            return None
        
    def toggle_break_vacuum_valve(self):
        self.sock.sendall(b'TOGGLE_BREAK_VACUUM_VALVE')
        msg = self.sock.recv(1024)
        dic = self.decode_reception(msg)
        if dic is not None:
            return dic['successful']
        else:
            print('Could not get anything.')
            return None
        
    def start_sample_exchange(self):
        self.sock.sendall(b'START_SAMPLE_EXCHANGE')
        msg = self.sock.recv(1024)
        dic = self.decode_reception(msg)
        if dic is not None:
            return dic['successful']
        else:
            print('Could not get anything.')
            return None
        
    def reach_base_temperature(self):
        self.sock.sendall(b'REACH_BASE_TEMPERATURE')
        msg = self.sock.recv(1024)
        dic = self.decode_reception(msg)
        if dic is not None:
            return dic['successful']
        else:
            print('Could not get anything.')
            return None
        
    def confirm(self):
        self.sock.sendall(b'CONFIRM')
        msg = self.sock.recv(1024)
        dic = self.decode_reception(msg)
        if dic is not None:
            return dic['successful']
        else:
            print('Could not get anything.')
            return None
        
    def cancel(self):
        self.sock.sendall(b'CANCEL')
        msg = self.sock.recv(1024)
        dic = self.decode_reception(msg)
        if dic is not None:
            return dic['successful']
        else:
            print('Could not get anything.')
            return None
        
if __name__ == '__main__':
    client = attoDRYMonitorClient()
    for i in range(10):
        time.sleep(1)
        print(client.ask_datapoint())