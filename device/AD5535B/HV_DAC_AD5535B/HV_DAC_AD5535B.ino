#include <SPI.h>
#include "Arduino.h"
#include "Vrekrer_scpi_parser.h"

// Set SPI Settings
// Max SCLK Freq: 30 MHz -> Arduino will automatically use the best speed that is equal to or less than the number you use with SPISettings.
// Most-Siginificant Bit First
// SPI_MODE0 -> Clock Polarity 0, Clock Phase 0, Output Edge Falling
SPISettings AD5535(500000, MSBFIRST, SPI_MODE1);
SCPI_Parser hvdac;


uint8_t bytesToSend[3];
// uint8_t address = 12; // -> 5bits A0-A4
// uint16_t v_set = 120; // Output voltage -> 14bits

// // DAC SECTION -> Binaray Value to load into into DAC register D0-D14
// // From the AD5535B Datasheet
// uint16_t v_out_bin = v_set*pow(2,14)/(50*4.096);

// set pin 10 as the slave select pin (SS)
const int slaveSelectPin = 10;
const int resetPin = 9;


void setup() {
  pinMode(slaveSelectPin, OUTPUT);
  pinMode(resetPin, OUTPUT);
  digitalWrite(resetPin, HIGH);

  SPI.begin();
  Serial.begin(115200);

  hvdac.RegisterCommand(F("*IDN?"), &Identify);
  hvdac.RegisterCommand(F("RESEt"), &Reset);
  hvdac.SetCommandTreeBase(F("CHANnel#"));
   hvdac.RegisterCommand(F(":VALUE"), &SetValue);
}

void loop() {
  hvdac.ProcessInput(Serial, "\n");
}

void Identify(SCPI_C commands, SCPI_P parameters, Stream& interface) {
  interface.println("Analog Device EVAL-AD5535B");
}

void Reset(SCPI_C commands, SCPI_P parameters, Stream& interface) {
  digitalWrite(resetPin, LOW);
  delay(50);
  digitalWrite(resetPin, HIGH);
}

void SetValue(SCPI_C commands, SCPI_P parameters, Stream& interface) {
  int channel = GetChannel(String(commands[0]));
  if (channel==-1) {
    return;
  }
  if (parameters.Size()>0) {
    if ((String(parameters[0]).toInt()<0) || (String(parameters[0]).toInt()>1<<14)) {
      Serial.println("Value out of range.");
      return;
    }
    WriteData(channel, String(parameters[0]).toInt());
  }
}
int GetChannel(String header) {
  header.toUpperCase();
  int suffix = -1;
  sscanf(header.c_str(),"%*[CHANNEL]%u", &suffix);
  if ((suffix<0) || (suffix>31)) {
    Serial.println("Channel not existing.");
    return -1;
  }
  return suffix;
}

void WriteData(uint8_t  address, uint16_t voltage) {
  // Write Data into byte array
  bytesToSend[0] = (address << 3) & 0xF8;
  bytesToSend[0] |= (voltage >> 11) & 0x7;
  bytesToSend[1] = (voltage >> 3) & 0xFF;
  bytesToSend[2] = (voltage << 5) & 0xE0;
  
  // Specify which SPI connected device to send data to
  SPI.beginTransaction(AD5535);
  // take the SS pin low to select the chip:
  digitalWrite(slaveSelectPin, LOW);
  // delay(100); // min 200ns -> Datasheet Ad5535
  SPI.transfer(bytesToSend, 3);
  // delay(100);
  // take the SS pin high to de-select the chip:
  digitalWrite(slaveSelectPin, HIGH);
  // 
  SPI.endTransaction();
}


// void SetChannel(SCPI_C commands, SCPI_P parameters, Stream& interface) {
//   String header = String(commands.Last());
//   header.toUpperCase();
//   uint8_t suffix = -1;
//   sscanf(header.c_str(),"%*[CHANNEL]%u", &suffix);

//   long first_parameter = String(parameters.First()).toInt();

//   if ( (suffix >= 0) && (suffix <= 31) ) {
//     if ( (first_parameter >=0) && (first_parameter<=pow(2,14)-1) ) {
//       // Serial.println(header);
//       // Serial.println(suffix);
//       // Serial.println(first_parameter);
//       channel_write(suffix, first_parameter);
//     }
//   }

// }


