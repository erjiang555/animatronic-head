#ifndef PCA9685_H
#define PCA9685_H

#include "stm32f1xx_hal.h"

#define PCA9685_DEFAULT_ADDRESS 0x40U
#define PCA9685_DEFAULT_OSC_HZ  25000000UL
#define PCA9685_I2C_TIMEOUT_MS  10U
#define PCA9685_CHANNEL_COUNT   16U

typedef struct {
    I2C_HandleTypeDef *i2c;
    uint32_t oscillator_hz;
    uint16_t address_7bit;
    uint8_t prescale;
    uint8_t initialized;
    HAL_StatusTypeDef last_status;
} PCA9685_HandleTypeDef;

/* Blocking main-context APIs; SysTick must be running. No ISR use. */
HAL_StatusTypeDef PCA9685_Init(PCA9685_HandleTypeDef *device,
                             I2C_HandleTypeDef *i2c, uint16_t address_7bit,
                             uint32_t oscillator_hz, uint16_t frequency_hz);
/* Changes the common frequency and disables ALL channels. */
HAL_StatusTypeDef PCA9685_SetFrequency(PCA9685_HandleTypeDef *device,
                                     uint16_t frequency_hz);
/* Counts 0..4095, unequal except (0, 0), which means full off. */
HAL_StatusTypeDef PCA9685_SetPWM(PCA9685_HandleTypeDef *device, uint8_t channel,
                               uint16_t on_count, uint16_t off_count);
/* Zero pulse means full off; nonzero pulses must fit in one PWM period. */
HAL_StatusTypeDef PCA9685_SetPulseUs(PCA9685_HandleTypeDef *device,
                                   uint8_t channel, uint16_t pulse_us);
/* Explicit calibrated endpoints; 0..180 degrees are nominal, not feedback. */
HAL_StatusTypeDef PCA9685_SetServoAngle(PCA9685_HandleTypeDef *device,
                                      uint8_t channel, uint16_t angle_deg,
                                      uint16_t min_us, uint16_t max_us);
HAL_StatusTypeDef PCA9685_ChannelOff(PCA9685_HandleTypeDef *device, uint8_t channel);
/* May be attempted after a bus failure; does not restore initialized. */
HAL_StatusTypeDef PCA9685_AllOff(PCA9685_HandleTypeDef *device);

#endif
