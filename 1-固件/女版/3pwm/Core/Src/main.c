#include "serial_command.h"
#include "pca9685_board.h"

volatile uint32_t g_error_code = 0U;
static void Error_Handler(uint32_t code);
static HAL_StatusTypeDef SystemClock_Config(void);

int main(void)
{
    if (HAL_Init() != HAL_OK) { Error_Handler(1U); }
    if (SystemClock_Config() != HAL_OK) { Error_Handler(2U); }
    if (SerialCommand_Init() != HAL_OK) { Error_Handler(3U); }
    if (PCA9685_BoardInit() == HAL_OK) {
        SerialCommand_Reply("READY PROTOCOL=2 FW=20261127.1\r\n");
        if (g_pca9685_extra_status != HAL_OK) { SerialCommand_Reply("00 ERROR EXTRA INIT ADDR=0x41\r\n"); }
    } else { SerialCommand_Reply("00 ERROR PRIMARY INIT ADDR=0x40\r\n"); }
    while (1) {
        SerialCommand_Poll();
        PCA9685_BoardUpdate();
        SerialCommand_ReportCompletions();
    }
}

static HAL_StatusTypeDef SystemClock_Config(void)
{
    RCC_OscInitTypeDef oscillator = {0};
    RCC_ClkInitTypeDef clocks = {0};
    /* 1pwm clock: internal HSI 8 MHz, independent of board crystal. */
    oscillator.OscillatorType = RCC_OSCILLATORTYPE_HSI;
    oscillator.HSIState = RCC_HSI_ON;
    oscillator.HSICalibrationValue = RCC_HSICALIBRATION_DEFAULT;
    oscillator.PLL.PLLState = RCC_PLL_NONE;
    if (HAL_RCC_OscConfig(&oscillator) != HAL_OK) { return HAL_ERROR; }
    clocks.ClockType = RCC_CLOCKTYPE_SYSCLK | RCC_CLOCKTYPE_HCLK |
                       RCC_CLOCKTYPE_PCLK1 | RCC_CLOCKTYPE_PCLK2;
    clocks.SYSCLKSource = RCC_SYSCLKSOURCE_HSI;
    clocks.AHBCLKDivider = RCC_SYSCLK_DIV1;
    clocks.APB1CLKDivider = RCC_HCLK_DIV1;
    clocks.APB2CLKDivider = RCC_HCLK_DIV1;
    return HAL_RCC_ClockConfig(&clocks, FLASH_LATENCY_0);
}

static void Error_Handler(uint32_t code)
{
    /* Do not attempt a blocking I2C transfer inside a CPU fault. PCA9685
       is autonomous and may retain its previous output until OE/power off. */
    g_error_code = code;
    __disable_irq();
    while (1) { __NOP(); }
}

void SysTick_Handler(void) { HAL_IncTick(); }
void HardFault_Handler(void) { Error_Handler(4U); }
void MemManage_Handler(void) { Error_Handler(5U); }
void BusFault_Handler(void) { Error_Handler(6U); }
void UsageFault_Handler(void) { Error_Handler(7U); }
