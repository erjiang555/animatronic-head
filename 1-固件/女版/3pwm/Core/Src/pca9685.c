#include "pca9685.h"

#define REG_MODE1       0x00U
#define REG_MODE2       0x01U
#define REG_LED0_ON_L   0x06U
#define REG_ALL_ON_L    0xFAU
#define REG_ALL_OFF_H   0xFDU
#define REG_PRE_SCALE   0xFEU
#define MODE1_AI        0x20U
#define MODE1_SLEEP     0x10U
#define MODE1_EXTCLK    0x40U
#define FULL_OFF        0x10U

static uint8_t Configured(const PCA9685_HandleTypeDef *device)
{
    return device != NULL && device->i2c != NULL &&
           device->address_7bit >= 0x40U && device->address_7bit <= 0x77U &&
           device->oscillator_hz != 0U && device->oscillator_hz <= 50000000UL;
}

static HAL_StatusTypeDef Result(PCA9685_HandleTypeDef *device,
                               HAL_StatusTypeDef status)
{
    device->last_status = status;
    if (status != HAL_OK) {
        /* A failed transfer may have partially changed the chip. Re-init it. */
        device->initialized = 0U;
    }
    return status;
}

static HAL_StatusTypeDef Write(PCA9685_HandleTypeDef *device, uint8_t reg,
                              uint8_t *data, uint16_t length)
{
    return Result(device, HAL_I2C_Mem_Write(device->i2c,
                  (uint16_t)(device->address_7bit << 1), reg,
                  I2C_MEMADD_SIZE_8BIT, data, length, PCA9685_I2C_TIMEOUT_MS));
}

static HAL_StatusTypeDef WriteByte(PCA9685_HandleTypeDef *device,
                                  uint8_t reg, uint8_t value)
{
    return Write(device, reg, &value, 1U);
}

static HAL_StatusTypeDef PrescaleFor(const PCA9685_HandleTypeDef *device,
                                    uint16_t hz, uint8_t *prescale)
{
    uint32_t denominator;
    uint32_t divider;
    if (!Configured(device) || hz == 0U) {
        return HAL_ERROR;
    }
    denominator = 4096UL * hz;
    divider = (device->oscillator_hz + denominator / 2U) / denominator;
    if (divider < 4U || divider > 256U) {
        return HAL_ERROR;
    }
    *prescale = (uint8_t)(divider - 1U);
    return HAL_OK;
}

static HAL_StatusTypeDef ConfigureFrequency(PCA9685_HandleTypeDef *device,
                                           uint8_t prescale)
{
    HAL_StatusTypeDef status;
    uint8_t mode;
    uint8_t off[4] = {0U, 0U, 0U, FULL_OFF};
    device->initialized = 0U;
    status = HAL_I2C_Mem_Read(device->i2c,
                             (uint16_t)(device->address_7bit << 1), REG_MODE1,
                             I2C_MEMADD_SIZE_8BIT, &mode, 1U, PCA9685_I2C_TIMEOUT_MS);
    if (Result(device, status) != HAL_OK) {
        return status;
    }
    /* EXTCLK is sticky. This board grounds EXTCLK; require a power cycle. */
    if ((mode & MODE1_EXTCLK) != 0U) {
        return Result(device, HAL_ERROR);
    }
    /* Single-byte shutdown works even when auto-increment was disabled. */
    if (WriteByte(device, REG_ALL_OFF_H, FULL_OFF) != HAL_OK ||
        WriteByte(device, REG_MODE2, 0x04U) != HAL_OK ||
        WriteByte(device, REG_MODE1, MODE1_AI | MODE1_SLEEP) != HAL_OK ||
        WriteByte(device, REG_PRE_SCALE, prescale) != HAL_OK ||
        WriteByte(device, REG_MODE1, MODE1_AI) != HAL_OK) {
        return device->last_status;
    }
    HAL_Delay(1U);
    /* Orderly shutdown clears RESTART. Reload PWM only after oscillator wake. */
    if (Write(device, REG_ALL_ON_L, off, sizeof(off)) != HAL_OK) {
        return device->last_status;
    }
    device->prescale = prescale;
    device->initialized = 1U;
    return HAL_OK;
}

HAL_StatusTypeDef PCA9685_Init(PCA9685_HandleTypeDef *device,
                             I2C_HandleTypeDef *i2c, uint16_t address_7bit,
                             uint32_t oscillator_hz, uint16_t frequency_hz)
{
    uint8_t prescale;
    if (device == NULL) {
        return HAL_ERROR;
    }
    device->initialized = 0U;
    device->i2c = i2c;
    device->address_7bit = address_7bit;
    device->oscillator_hz = oscillator_hz;
    device->prescale = 0U;
    device->last_status = HAL_ERROR;
    if (PrescaleFor(device, frequency_hz, &prescale) != HAL_OK) {
        return HAL_ERROR;
    }
    return ConfigureFrequency(device, prescale);
}

HAL_StatusTypeDef PCA9685_SetFrequency(PCA9685_HandleTypeDef *device,
                                     uint16_t frequency_hz)
{
    uint8_t prescale;
    if (PrescaleFor(device, frequency_hz, &prescale) != HAL_OK ||
        !device->initialized) {
        return HAL_ERROR;
    }
    return ConfigureFrequency(device, prescale);
}

HAL_StatusTypeDef PCA9685_ChannelOff(PCA9685_HandleTypeDef *device, uint8_t channel)
{
    uint8_t off[4] = {0U, 0U, 0U, FULL_OFF};
    if (!Configured(device) || !device->initialized || channel >= PCA9685_CHANNEL_COUNT) {
        return HAL_ERROR;
    }
    return Write(device, (uint8_t)(REG_LED0_ON_L + 4U * channel), off, sizeof(off));
}

HAL_StatusTypeDef PCA9685_AllOff(PCA9685_HandleTypeDef *device)
{
    if (!Configured(device)) {
        return HAL_ERROR;
    }
    return WriteByte(device, REG_ALL_OFF_H, FULL_OFF);
}

HAL_StatusTypeDef PCA9685_SetPWM(PCA9685_HandleTypeDef *device, uint8_t channel,
                               uint16_t on_count, uint16_t off_count)
{
    uint8_t data[4];
    if (!Configured(device) || !device->initialized || channel >= PCA9685_CHANNEL_COUNT ||
        on_count > 4095U || off_count > 4095U) {
        return HAL_ERROR;
    }
    if (on_count == 0U && off_count == 0U) {
        return PCA9685_ChannelOff(device, channel);
    }
    if (on_count == off_count) {
        return HAL_ERROR;
    }
    data[0] = (uint8_t)on_count;
    data[1] = (uint8_t)(on_count >> 8);
    data[2] = (uint8_t)off_count;
    data[3] = (uint8_t)(off_count >> 8);
    return Write(device, (uint8_t)(REG_LED0_ON_L + 4U * channel), data, sizeof(data));
}

HAL_StatusTypeDef PCA9685_SetPulseUs(PCA9685_HandleTypeDef *device,
                                   uint8_t channel, uint16_t pulse_us)
{
    uint32_t denominator;
    uint64_t count;
    if (!Configured(device) || !device->initialized || channel >= PCA9685_CHANNEL_COUNT) {
        return HAL_ERROR;
    }
    if (pulse_us == 0U) {
        return PCA9685_ChannelOff(device, channel);
    }
    denominator = ((uint32_t)device->prescale + 1U) * 1000000UL;
    count = ((uint64_t)pulse_us * device->oscillator_hz + denominator / 2U) / denominator;
    if (count == 0U || count > 4095U) {
        return HAL_ERROR;
    }
    return PCA9685_SetPWM(device, channel, 0U, (uint16_t)count);
}

HAL_StatusTypeDef PCA9685_SetServoAngle(PCA9685_HandleTypeDef *device,
                                      uint8_t channel, uint16_t angle_deg,
                                      uint16_t min_us, uint16_t max_us)
{
    uint32_t pulse;
    if (angle_deg > 180U || min_us == 0U || max_us < min_us) {
        return HAL_ERROR;
    }
    pulse = min_us + ((uint32_t)(max_us - min_us) * angle_deg + 90U) / 180U;
    return PCA9685_SetPulseUs(device, channel, (uint16_t)pulse);
}
