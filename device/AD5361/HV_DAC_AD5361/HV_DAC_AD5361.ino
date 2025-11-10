#include <SPI.h>
#include "Arduino.h"
#include "Vrekrer_scpi_parser.h"

// Set SPI Settings
// Max SCLK Freq: 50 MHz -> Arduino will automatically use the best speed that is equal to or less than the number you use with SPISettings.
// Most-Siginificant Bit First
// SPI_MODE0 -> Clock Polarity 0, Clock Phase 0, Output Edge Falling
SPISettings AD5361(50000000, MSBFIRST, SPI_MODE1);
SCPI_Parser hvdac;

const int DAC_PER_GROUP = 8;
const int busyPin = 5;
const int resetPin = 4;
const int clrPin = 3;
const int ldacPin = 2;
const int OFFSET0 = 8193;
const int OFFSET1 = 8192;
const int OFFSET2 = 8193;
const int OFFSET3 = 8194;
const int OFFSET4 = 8193;
const int OFFSET5 = 8194;
const int OFFSET6 = 8194;
const int OFFSET7 = 8193;

void setup() {
  pinMode(busyPin, INPUT);

  pinMode(resetPin, OUTPUT);
  digitalWrite(resetPin, LOW);

  pinMode(clrPin, OUTPUT);
  digitalWrite(clrPin, HIGH);

  pinMode(ldacPin, OUTPUT);
  digitalWrite(ldacPin, LOW);

  SPI.begin();

  digitalWrite(resetPin, HIGH);
  delay(1);
  digitalWrite(resetPin, LOW);

  Serial.begin(115200);
  hvdac.RegisterCommand(F("*IDN?"), &Identify);
  hvdac.RegisterCommand(F("RESEt"), &Reset);
  hvdac.SetCommandTreeBase(F("CHANnel#"));
   hvdac.RegisterCommand(F(":VALUE"), &SetValue);
   hvdac.RegisterCommand(F(":GAIN"), &SetGain);
   hvdac.RegisterCommand(F(":OFFset"), &SetOffset);
   hvdac.RegisterCommand(F(":VALUE?"), &GetValue);
   hvdac.RegisterCommand(F(":GAIN?"), &GetGain);
   hvdac.RegisterCommand(F(":OFFSET?"), &GetOffset);
  //  hvdac.RegisterCommand(F(":SET:ALL"), &SetAllChannels);    
  digitalWrite(resetPin, HIGH);
  delay(1);
  digitalWrite(resetPin, LOW);
  delay(1);
  WriteData(2, 0, 1, OFFSET0);
  WriteData(2, 1, 1, OFFSET1);
  WriteData(2, 2, 1, OFFSET2);
  WriteData(2, 3, 1, OFFSET3);
  WriteData(2, 4, 1, OFFSET4);  
  WriteData(2, 5, 1, OFFSET5);    
  WriteData(2, 6, 1, OFFSET6);  
  WriteData(2, 7, 1, OFFSET7);  
}

void loop() {
  hvdac.ProcessInput(Serial, "\n");
}

void Reset(SCPI_C commands, SCPI_P parameters, Stream& interface) {
  digitalWrite(resetPin, HIGH);
  delay(1);
  digitalWrite(resetPin, LOW);
  delay(1);
  WriteData(2, 0, 1, OFFSET0);
  WriteData(2, 1, 1, OFFSET1);
  WriteData(2, 2, 1, OFFSET2);
  WriteData(2, 3, 1, OFFSET3);
  WriteData(2, 4, 1, OFFSET4);  
  WriteData(2, 5, 1, OFFSET5);    
  WriteData(2, 6, 1, OFFSET6);  
  WriteData(2, 7, 1, OFFSET7); 
}

void Identify(SCPI_C commands, SCPI_P parameters, Stream& interface) {
  interface.println("HV DAC v00 (2023)");
}

void SetValue(SCPI_C commands, SCPI_P parameters, Stream& interface) {
  int outputDAC = GetChannel(String(commands[0]));
  if (outputDAC==-1) {
    return;
  }
  if (parameters.Size()>0) {
    if ((String(parameters[0]).toInt()<0) || (String(parameters[0]).toInt()>1<<14)) {
      Serial.println("Value out of range.");
      return;
    }
    uint8_t regst = 3;
    uint8_t channel = outputDAC % DAC_PER_GROUP;
    uint8_t group = (outputDAC / DAC_PER_GROUP) + 1;
    WriteData(regst, channel, group, String(parameters[0]).toInt());
  }
}

void SetOffset(SCPI_C commands, SCPI_P parameters, Stream& interface) {
  int outputDAC = GetChannel(String(commands[0]));
  if (outputDAC==-1) {
    return;
  }
  if (parameters.Size()>0) {
    if ((String(parameters[0]).toInt()<0) || (String(parameters[0]).toInt()>1<<14)) {
      Serial.println("Value out of range.");
      return;
    }
    uint8_t regst = 2;
    uint8_t channel = outputDAC % DAC_PER_GROUP;
    uint8_t group = (outputDAC / DAC_PER_GROUP) +1;
    WriteData(regst, channel, group, String(parameters[0]).toInt());
  }
}

void SetGain(SCPI_C commands, SCPI_P parameters, Stream& interface) {
  int outputDAC = GetChannel(String(commands[0]));
  if (outputDAC==-1) {
    return;
  }
  if (parameters.Size()>0) {
    if ((String(parameters[0]).toInt()<0) || (String(parameters[0]).toInt()>1<<14)) {
      Serial.println("Value out of range.");
      return;
    }
    uint8_t regst = 1;
    uint8_t channel = outputDAC % DAC_PER_GROUP;
    uint8_t group = (outputDAC / DAC_PER_GROUP) +1;
    WriteData(regst, channel, group, String(parameters[0]).toInt());
  }
}

void SetAllChannels(SCPI_C commands, SCPI_P parameters, Stream& interface) {
  if (parameters.Size()>0) {
    if ((String(parameters[0]).toInt()<0) || (String(parameters[0]).toInt()>1<<14)) {
      Serial.println("Value out of range.");
      return;
    }
    uint8_t regst=3;
    uint8_t channel = 0;
    uint8_t group = 0;
    WriteData(regst, channel, group, String(parameters[0]).toInt());
  }
}


uint16_t GetValue(SCPI_C commands, SCPI_P parameters, Stream& interface) {
  int outputDAC = GetChannel(String(commands[0]));
  if (outputDAC==-1) {
    return;    
  }
  uint8_t regst = 0;
  uint8_t channel = outputDAC % DAC_PER_GROUP;
  uint8_t group = (outputDAC / DAC_PER_GROUP) +1;
  uint16_t value = ReadData(regst, channel, group);
  Serial.println(value);
}

uint16_t GetOffset(SCPI_C commands, SCPI_P parameters, Stream& interface) {
  int outputDAC = GetChannel(String(commands[0]));
  if (outputDAC==-1) {
    return;
  }
  uint8_t regst = 2;
  uint8_t channel = outputDAC % DAC_PER_GROUP;
  uint8_t group = (outputDAC / DAC_PER_GROUP) +1;
  uint16_t value = ReadData(regst, channel, group);
  Serial.println(value);
}

uint16_t GetGain(SCPI_C commands, SCPI_P parameters, Stream& interface) {
  int outputDAC = GetChannel(String(commands[0]));
  if (outputDAC==-1) {
    return;
  }
  uint8_t regst = 3;
  uint8_t channel = outputDAC % DAC_PER_GROUP;
  uint8_t group = (outputDAC / DAC_PER_GROUP) +1;
  uint16_t value = ReadData(regst, channel, group);
  Serial.println(value);
}

////////
uint16_t ReadData(int regst, int channel, int group) {
  uint8_t bytesToSend[3], bytesToReceive[3];
  bytesToSend[0] = (0<<6) & 0xC0;
  bytesToSend[0] |= (5) & 0x3F;
  bytesToSend[1] =  (regst<<5) & 0xE0;
  bytesToSend[1] |=  (group<<2) & 0xC;
  bytesToSend[1] |= (channel>>1) & 0x3;
  bytesToSend[2] = (channel<<7) & 0x80;
  SPI.beginTransaction(AD5361);
  digitalWrite(SS, LOW);
  SPI.transfer(bytesToSend[0]);
  SPI.transfer(bytesToSend[1]);
  SPI.transfer(bytesToSend[2]);
  digitalWrite(SS, HIGH);
  digitalWrite(SS, LOW);
  bytesToReceive[0]=SPI.transfer(bytesToSend[0]);
  bytesToReceive[1]=SPI.transfer(bytesToSend[1]);
  bytesToReceive[2]=SPI.transfer(bytesToSend[2]);

  digitalWrite(SS, HIGH);
  SPI.endTransaction();
  uint16_t value = ((bytesToReceive[1]<<6) | (bytesToReceive[2]>>2) );
  return value;
}

void WriteData(uint8_t regst, uint8_t channel, uint8_t group, int value) {
  uint8_t bytesToSend[3];
  bytesToSend[0] = (regst<<6) & 0xC0;
  bytesToSend[0] |= (channel) & 0x7;
  bytesToSend[0] |= (group<<3) & 0x18;
  bytesToSend[1] = (value>>6) & 0xFF;
  bytesToSend[2] = (value<<2) & 0xFC;
  SPI.beginTransaction(AD5361);
  digitalWrite(SS, LOW);
  SPI.transfer(bytesToSend, 3);
  digitalWrite(SS, HIGH);
  SPI.endTransaction();
}

int GetChannel(String header) {
  header.toUpperCase();
  int suffix = -1;
  sscanf(header.c_str(),"%*[CHANNEL]%u", &suffix);
  if ((suffix<0) || (suffix>15)) {
    Serial.println("Channel not existing.");
    return -1;
  }
  return suffix;
}