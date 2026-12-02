#ifndef SERIAL_COMMAND_H
#define SERIAL_COMMAND_H
#include "stm32f1xx_hal.h"
#define SERIAL_COMMAND_BAUD 115200U
#define SERIAL_PROTOCOL_INFO "90 INFO PROTOCOL=2 FW=20261127.1\r\n"
/* ASCII NN[,decimal] CRLF. Complete validated lines only; legacy protocol removed. */
HAL_StatusTypeDef SerialCommand_Init(void);
void SerialCommand_Poll(void);
void SerialCommand_Reply(const char *text);
void SerialCommand_ReportCompletions(void);
extern volatile uint32_t g_serial_command_count;
extern volatile uint32_t g_serial_last_command;
extern volatile uint32_t g_serial_rx_error_count;
#endif
