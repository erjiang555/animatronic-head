#include "serial_command.h"
#include "pca9685_board.h"

static UART_HandleTypeDef command_uart;
static uint8_t line_length, line_invalid;
static char line_buffer[24];
static uint32_t line_started_ms;
static void ResetPending(void);
#define RX_RING_SIZE 64U
static volatile uint8_t rx_ring[RX_RING_SIZE];
static volatile uint8_t rx_head, rx_tail, rx_fault, rx_discard;
volatile uint32_t g_serial_command_count = 0U;
volatile uint32_t g_serial_last_command = 0U;
volatile uint32_t g_serial_rx_error_count = 0U;

HAL_StatusTypeDef SerialCommand_Init(void)
{
    HAL_StatusTypeDef status;
    HAL_NVIC_DisableIRQ(USART1_IRQn);
    rx_head = rx_tail = rx_fault = rx_discard = 0U;
    line_length = line_invalid = 0U;
    ResetPending();
    command_uart.Instance = USART1;
    command_uart.Init.BaudRate = SERIAL_COMMAND_BAUD;
    command_uart.Init.WordLength = UART_WORDLENGTH_8B;
    command_uart.Init.StopBits = UART_STOPBITS_1;
    command_uart.Init.Parity = UART_PARITY_NONE;
    command_uart.Init.Mode = UART_MODE_TX_RX;
    command_uart.Init.HwFlowCtl = UART_HWCONTROL_NONE;
    command_uart.Init.OverSampling = UART_OVERSAMPLING_16;
    status = HAL_UART_Init(&command_uart);
    if (status == HAL_OK) {
        __HAL_UART_CLEAR_OREFLAG(&command_uart);
        HAL_NVIC_SetPriority(USART1_IRQn, 2U, 0U);
        HAL_NVIC_EnableIRQ(USART1_IRQn);
        SET_BIT(USART1->CR1, USART_CR1_RXNEIE);
    }
    return status;
}

/* Receive while main is doing I2C writes or synchronous UART replies. No
   commands or motion run in the interrupt. Errors discard through newline. */
void USART1_IRQHandler(void)
{
    uint32_t flags = USART1->SR;
    uint8_t byte, next;
    if (!(flags & (USART_SR_RXNE | USART_SR_ORE | USART_SR_NE | USART_SR_FE | USART_SR_PE))) { return; }
    byte = (uint8_t)USART1->DR;
    if (flags & (USART_SR_ORE | USART_SR_NE | USART_SR_FE | USART_SR_PE)) {
        rx_fault = 1U; rx_discard = 1U; return;
    }
    if (rx_discard) {
        if (byte == '\n') { rx_discard = 0U; }
        return;
    }
    next = (uint8_t)((rx_head + 1U) % RX_RING_SIZE);
    if (next == rx_tail) { rx_fault = 1U; rx_discard = 1U; return; }
    rx_ring[rx_head] = byte;
    rx_head = next;
}

HAL_StatusTypeDef SerialCommand_ReadByte(uint8_t *byte)
{
    if (rx_fault) {
        /* Atomic flush: an interrupt cannot append between flush and reset. */
        HAL_NVIC_DisableIRQ(USART1_IRQn);
        rx_tail = rx_head; rx_fault = 0U;
        HAL_NVIC_EnableIRQ(USART1_IRQn);
        return HAL_ERROR;
    }
    if (rx_tail == rx_head) { return HAL_TIMEOUT; }
    *byte = rx_ring[rx_tail];
    rx_tail = (uint8_t)((rx_tail + 1U) % RX_RING_SIZE);
    return HAL_OK;
}

void HAL_UART_MspInit(UART_HandleTypeDef *uart)
{
    GPIO_InitTypeDef pin = {0};
    if (uart->Instance != USART1) {
        return;
    }
    __HAL_RCC_AFIO_CLK_ENABLE();
    __HAL_RCC_GPIOA_CLK_ENABLE();
    __HAL_RCC_USART1_CLK_ENABLE();
    __HAL_AFIO_REMAP_USART1_DISABLE();
    pin.Pin = GPIO_PIN_9;
    pin.Mode = GPIO_MODE_AF_PP;
    pin.Speed = GPIO_SPEED_FREQ_HIGH;
    HAL_GPIO_Init(GPIOA, &pin);
    pin.Pin = GPIO_PIN_10;
    pin.Mode = GPIO_MODE_INPUT;
    pin.Pull = GPIO_PULLUP;
    HAL_GPIO_Init(GPIOA, &pin);
}

void SerialCommand_Reply(const char *text)
{
    uint16_t length = 0U;
    while (text[length] != '\0') {
        ++length;
    }
    (void)HAL_UART_Transmit(&command_uart, (uint8_t *)text, length, 30U);
}

/* Protocol2: two decimal command characters, optional decimal parameter, LF.
   No prefix is executed before the complete line has been validated. */
typedef struct { uint8_t active, code, parameter; uint16_t value; } PendingAction;
enum { DOMAIN_EYES, DOMAIN_BROW, DOMAIN_CHEEK, DOMAIN_JAW, DOMAIN_CORNER, DOMAIN_SPEECH, DOMAIN_GAZE_H, DOMAIN_GAZE_V, DOMAIN_HOME, DOMAIN_SMILE, DOMAIN_YAWN, DOMAIN_SURPRISE, DOMAIN_LAUGH, DOMAIN_WINK, DOMAIN_COUNT };
static PendingAction pending[DOMAIN_COUNT];
static void ResetPending(void)
{
    uint8_t i;
    for (i = 0U; i < DOMAIN_COUNT; ++i) { pending[i].active = 0U; }
}

static char *AppendNumber(char *out, uint32_t value)
{
    char digits[10]; uint8_t n = 0U;
    do { digits[n++] = (char)('0' + value % 10U); value /= 10U; } while (value);
    while (n) { *out++ = digits[--n]; }
    return out;
}

static void Reply(uint8_t code, const char *kind, uint8_t parameter, uint16_t value)
{
    char line[96], *out = line;
    *out++ = (char)('0' + code / 10U); *out++ = (char)('0' + code % 10U); *out++ = ' ';
    while (*kind) { *out++ = *kind++; }
    if (parameter) {
        *out++ = ' '; out = AppendNumber(out, value / 10U);
        if (value % 10U) { *out++ = '.'; *out++ = (char)('0' + value % 10U); }
    }
    *out++ = '\r'; *out++ = '\n'; *out = 0;
    SerialCommand_Reply(line);
}

static uint8_t Domain(uint8_t code)
{
    if (code == 13U || code == 14U) { return DOMAIN_GAZE_H; }
    if (code == 15U || code == 16U) { return DOMAIN_GAZE_V; }
    if (code == 17U || code == 18U) { return DOMAIN_WINK; }
    if (code == 88U || code == 89U) { return DOMAIN_LAUGH; }
    if (code == 86U || code == 87U) { return DOMAIN_SURPRISE; }
    if (code == 84U || code == 85U) { return DOMAIN_YAWN; }
    if (code == 99U) { return DOMAIN_HOME; }
    if (code == 82U || code == 83U) { return DOMAIN_SMILE; }
    if (code >= 10U && code <= 12U) { return DOMAIN_EYES; }
    if (code >= 20U && code <= 25U) { return DOMAIN_BROW; }
    if (code == 30U || code == 31U) { return DOMAIN_CHEEK; }
    if (code >= 40U && code <= 42U) { return DOMAIN_JAW; }
    if (code >= 70U && code <= 72U) { return DOMAIN_CORNER; }
    if (code == 80U || code == 81U) { return DOMAIN_SPEECH; }
    return DOMAIN_COUNT;
}

static uint8_t SpeechRunning(void)
{
    return g_pca9685_speech_state == PCA9685_SPEECH_RUNNING || g_pca9685_speech_state == PCA9685_SPEECH_RETURNING;
}

static uint8_t AnyBusy(void)
{
    uint8_t i;
    for (i = 0U; i < DOMAIN_COUNT; ++i) { if (pending[i].active) { return 1U; } }
    return g_pca9685_gaze_state[0] == PCA9685_GAZE_MOVING || g_pca9685_gaze_state[1] == PCA9685_GAZE_MOVING || SpeechRunning() || g_pca9685_blink_state == PCA9685_BLINK_HOLD ||
        g_pca9685_brow_slider_state == PCA9685_BROW_SLIDER_MOVING ||
        g_pca9685_cheek_state == PCA9685_CHEEK_MOVING ||
        g_pca9685_jaw_slider_state == PCA9685_JAW_SLIDER_MOVING ||
        (g_pca9685_mouth_state != PCA9685_MOUTH_IDLE && g_pca9685_mouth_state != PCA9685_MOUTH_ERROR) ||
        g_pca9685_corner_state == PCA9685_CORNER_MOVING;
}

static void ReplyStatus(void)
{
    char line[96], *out = line;
    const char *prefix = g_pca9685_test_state == PCA9685_TEST_ERROR || g_pca9685_extra_state == PCA9685_EXTRA_ERROR ?
        "91 STATUS STATE=ERROR ACTIVE=" : (AnyBusy() ? "91 STATUS STATE=BUSY ACTIVE=" : "91 STATUS STATE=IDLE ACTIVE=");
    uint8_t i, count = 0U;
    while (*prefix) { *out++ = *prefix++; }
    for (i = 0U; i < DOMAIN_COUNT; ++i) {
        if (!pending[i].active) { continue; }
        if (count++) { *out++ = ','; }
        out = AppendNumber(out, pending[i].code);
    }
    if (!count) { *out++ = '-'; }
    *out++ = '\r'; *out++ = '\n'; *out = 0; SerialCommand_Reply(line);
}

static HAL_StatusTypeDef HomeAll(void)
{
    HAL_StatusTypeDef status;
    if (AnyBusy()) { return HAL_BUSY; }
    if (!g_pca9685.initialized || g_pca9685_test_state == PCA9685_TEST_ERROR ||
        g_pca9685_extra_state == PCA9685_EXTRA_ERROR) { return HAL_ERROR; }
    status = PCA9685_OpenBothEyes(); if (status != HAL_OK) { return status; }
    status = PCA9685_RestoreEyebrows(); if (status != HAL_OK) { return status; }
    status = PCA9685_RestoreCheeks(); if (status != HAL_OK) { return status; }
    status = PCA9685_RestoreNose(); if (status != HAL_OK) { return status; }
    status = PCA9685_CloseMouth(); if (status != HAL_OK) { return status; }
    status = PCA9685_RestoreTeeth(); if (status != HAL_OK) { return status; }
    status = PCA9685_RestoreMouthCorners(); if (status != HAL_OK) { return status; }
    status = PCA9685_RestoreLowerLip(); if (status != HAL_OK) { return status; }
    return PCA9685_RestoreGaze();
}

static void ExecuteFrame(void)
{
    uint8_t code, domain, parameter = 0U, decimals = 0U, digits = 0U, i;
    uint16_t value = 0U, minimum = 0U, maximum = 0U, default_value = 0U;
    uint8_t allowed_parameter = 0U, timed = 0U;
    HAL_StatusTypeDef status = HAL_ERROR;
    if (line_length && line_buffer[line_length - 1U] == '\r') { --line_length; }
    if (line_invalid || line_length < 2U || line_buffer[0] < '0' || line_buffer[0] > '9' ||
        line_buffer[1] < '0' || line_buffer[1] > '9') { Reply(0U, "ERROR FRAME", 0U, 0U); return; }
    code = (uint8_t)((line_buffer[0] - '0') * 10U + line_buffer[1] - '0');
    switch (code) {
    case 13: allowed_parameter = 1U; minimum = PCA9685_GAZE_HORIZONTAL_MIN_X10; maximum = PCA9685_GAZE_HORIZONTAL_MAX_X10; default_value = PCA9685_GAZE_HORIZONTAL_HOME_X10; break;
    case 15: allowed_parameter = 1U; minimum = PCA9685_GAZE_VERTICAL_MIN_X10; maximum = PCA9685_GAZE_VERTICAL_MAX_X10; default_value = PCA9685_GAZE_VERTICAL_HOME_X10; break;
    case 82: allowed_parameter = 1U; maximum = 1000U; default_value = 1000U; break;
    case 20: allowed_parameter = 1U; maximum = 1000U; default_value = 1000U; break;
    case 22: allowed_parameter = 1U; maximum = PCA9685_BROW_INNER_MAX_X10; default_value = PCA9685_BROW_INNER_MAX_X10; break;
    case 24: allowed_parameter = 1U; maximum = 300U; default_value = 300U; break;
    case 30: allowed_parameter = 1U; maximum = 600U; default_value = 600U; break;
    case 40: allowed_parameter = 1U; minimum = PCA9685_JAW_MIN_DEG_X10; maximum = PCA9685_JAW_MAX_DEG_X10; default_value = 152U; break;
    case 70: case 72: allowed_parameter = 1U; maximum = 500U; default_value = 500U; break;
    case 10: case 11: case 12: case 14: case 16: case 17: case 18: case 21: case 23: case 25: case 31: case 32: case 33:
    case 41: case 42: case 50: case 51: case 60: case 61: case 71: case 80: case 81: case 83: case 84: case 85: case 86: case 87: case 88: case 89:
    case 90: case 91: case 98: case 99: break;
    default: Reply(code, "ERROR COMMAND", 0U, 0U); return;
    }
    value = default_value;
    if (line_length > 2U) {
        if (!allowed_parameter || line_buffer[2] != ',' || line_length < 4U) { Reply(code,"ERROR FRAME",0U,0U); return; }
        parameter = 1U; value = 0U;
        for (i = 3U; i < line_length && line_buffer[i] >= '0' && line_buffer[i] <= '9'; ++i) {
            if (++digits > 3U) { Reply(code,"ERROR RANGE",0U,0U); return; }
            value = (uint16_t)(value * 10U + line_buffer[i] - '0');
        }
        if (!digits) { Reply(code,"ERROR FRAME",0U,0U); return; }
        value *= 10U;
        if (i < line_length && line_buffer[i] == '.') {
            ++i;
            if (i < line_length && line_buffer[i] >= '0' && line_buffer[i] <= '9') {
                value += (uint16_t)(line_buffer[i++] - '0'); decimals = 1U;
            }
            if (!decimals) { Reply(code,"ERROR FRAME",0U,0U); return; }
        }
        if (i != line_length) { Reply(code,"ERROR FRAME",0U,0U); return; }
        if (value < minimum || value > maximum) { Reply(code,"ERROR RANGE",0U,0U); return; }
    }
    if (code == 90U) { SerialCommand_Reply(SERIAL_PROTOCOL_INFO); return; }
    if (code == 91U) { ReplyStatus(); return; }
    if (code == 98U) {
        /* Cancel received-but-not-executed lines. Already accepted movements finish. */
        HAL_NVIC_DisableIRQ(USART1_IRQn); rx_tail = rx_head; HAL_NVIC_EnableIRQ(USART1_IRQn);
        Reply(code,"ACK",0U,0U); Reply(code,"DONE",0U,0U); return;
    }
    if (pending[DOMAIN_WINK].active && code != 18U) { Reply(code,"BUSY",0U,0U); return; }
    if ((code == 17U || code == 18U) && AnyBusy() && !pending[DOMAIN_WINK].active) { Reply(code,"BUSY",0U,0U); return; }
    if (pending[DOMAIN_LAUGH].active && code != 89U) { Reply(code,"BUSY",0U,0U); return; }
    if ((code == 88U || code == 89U) && AnyBusy() && !pending[DOMAIN_LAUGH].active) { Reply(code,"BUSY",0U,0U); return; }
    if (pending[DOMAIN_SURPRISE].active && code != 87U) { Reply(code,"BUSY",0U,0U); return; }
    if ((code == 86U || code == 87U) && AnyBusy() && !pending[DOMAIN_SURPRISE].active) { Reply(code,"BUSY",0U,0U); return; }
    /* Yawn is exclusive: direct actions must not overwrite the shared pose. */
    if (pending[DOMAIN_YAWN].active && code != 85U) { Reply(code,"BUSY",0U,0U); return; }
    if ((code == 84U || code == 85U) && AnyBusy() && !pending[DOMAIN_YAWN].active) { Reply(code,"BUSY",0U,0U); return; }
    domain = Domain(code);
    if (pending[DOMAIN_HOME].active) { Reply(code,"BUSY",0U,0U); return; }
    if (domain < DOMAIN_COUNT && pending[domain].active &&
        !(parameter && pending[domain].parameter && pending[domain].code == code) &&
        !(code == 82U && pending[domain].code == 82U) && code != 81U && code != 83U && code != 85U && code != 87U && code != 89U && code != 18U) {
        Reply(code,"BUSY",0U,0U); return;
    }
    if ((code == 82U || code == 83U) && (pending[DOMAIN_CHEEK].active || pending[DOMAIN_CORNER].active)) {
        Reply(code,"BUSY",0U,0U); return;
    }
    if (pending[DOMAIN_SMILE].active && (code == 30U || code == 31U || (code >= 70U && code <= 72U))) {
        Reply(code,"BUSY",0U,0U); return;
    }
    /* Speech owns jaw + both lips; independent brows/eyes/corners may still run. */
    if (SpeechRunning() && ((code >= 40U && code <= 42U) || code == 50U || code == 51U || code == 60U || code == 61U)) {
        Reply(code,"BUSY",0U,0U); return;
    }
    switch (code) {
    case 13: status = PCA9685_SetGazeTarget(0U,value); timed = 1U; break;
    case 14: status = PCA9685_SetGazeTarget(0U,PCA9685_GAZE_HORIZONTAL_HOME_X10); timed = 1U; break;
    case 15: status = PCA9685_SetGazeTarget(1U,value); timed = 1U; break;
    case 16: status = PCA9685_SetGazeTarget(1U,PCA9685_GAZE_VERTICAL_HOME_X10); timed = 1U; break;
    case 10: status = PCA9685_StartBothEyesBlink(); timed = 1U; break;
    case 11: status = PCA9685_OpenBothEyes(); break;
    case 12: status = PCA9685_CloseBothEyes(); break;
    case 20: status = PCA9685_SetBrowTargetX10(0U,value); timed = 1U; break;
    case 21: status = PCA9685_RestoreEyebrows(); break;
    case 22: status = PCA9685_SetBrowTargetX10(1U,value); timed = 1U; break;
    case 23: status = PCA9685_RestoreInnerEyebrows(); break;
    case 24: status = PCA9685_SetBrowTargetX10(2U,value); timed = 1U; break;
    case 25: status = PCA9685_RestoreOuterEyebrows(); break;
    case 30: status = PCA9685_SetCheekTargetX10(value); timed = 1U; break;
    case 31: status = PCA9685_SetCheekTargetX10(0U); timed = 1U; break;
    case 32: status = PCA9685_RetractNose(); break;
    case 33: status = PCA9685_RestoreNose(); break;
    case 40: status = PCA9685_SetJawTarget(value); timed = 1U; break;
    case 41: status = PCA9685_SetJawTarget(PCA9685_MOUTH_CLOSED_DEG_X10); timed = 1U; break;
    case 42: status = PCA9685_StartMouthCycles(); timed = 1U; break;
    case 50: status = PCA9685_BareTeeth(); break;
    case 51: status = PCA9685_RestoreTeeth(); break;
    case 60: status = PCA9685_LowerLipDown(); break;
    case 61: status = PCA9685_RestoreLowerLip(); break;
    case 70: status = PCA9685_SetMouthPullTargetX10(value); timed = 1U; break;
    case 71: status = PCA9685_SetMouthPullTargetX10(0U); timed = 1U; break;
    case 72: status = PCA9685_SetMouthLiftTargetX10(value); timed = 1U; break;
    case 82: status = PCA9685_SetSmileTarget(value); timed = 1U; break;
    case 83: status = PCA9685_SetSmileTarget(0U); timed = 1U; break;
    case 17: status = PCA9685_StartWink(); timed = 1U; break;
    case 18: status = PCA9685_StopWink(); timed = 1U; break;
    case 88: status = PCA9685_StartLaugh(); timed = 1U; break;
    case 89: status = PCA9685_StopLaugh(); timed = 1U; break;
    case 86: status = PCA9685_StartSurprise(); timed = 1U; break;
    case 87: status = PCA9685_StopSurprise(); timed = 1U; break;
    case 84: status = PCA9685_StartYawn(); timed = 1U; break;
    case 85: status = PCA9685_StopYawn(); timed = 1U; break;
    case 80: status = PCA9685_StartSpeech(); timed = 1U; break;
    case 81: status = PCA9685_StopSpeech(); timed = 1U; break;
    case 99: status = HomeAll(); timed = 1U; break;
    default: break;
    }
    if (status != HAL_OK) {
        const char *reason = status == HAL_BUSY && g_pca9685_test_state != PCA9685_TEST_ERROR &&
            g_pca9685_extra_state != PCA9685_EXTRA_ERROR ? "BUSY" : "ERROR I2C; RESET AFTER CHECK";
        Reply(code,reason,0U,0U); return;
    }
    ++g_serial_command_count; g_serial_last_command = code;
    Reply(code,"ACK",parameter,value);
    if (timed) {
        pending[domain].active = 1U; pending[domain].code = code;
        pending[domain].parameter = parameter; pending[domain].value = value;
    } else { Reply(code,"DONE",parameter,value); }
}

void SerialCommand_ReportCompletions(void)
{
    uint8_t i, done, failed;
    for (i = 0U; i < DOMAIN_COUNT; ++i) {
        if (!pending[i].active) { continue; }
        done = failed = 0U;
        switch (i) {
        case DOMAIN_GAZE_H: done = g_pca9685_gaze_state[0] == PCA9685_GAZE_IDLE; failed = g_pca9685_gaze_state[0] == PCA9685_GAZE_ERROR; break;
        case DOMAIN_GAZE_V: done = g_pca9685_gaze_state[1] == PCA9685_GAZE_IDLE; failed = g_pca9685_gaze_state[1] == PCA9685_GAZE_ERROR; break;
        case DOMAIN_HOME:
            done = g_pca9685_gaze_state[0] == PCA9685_GAZE_IDLE && g_pca9685_gaze_state[1] == PCA9685_GAZE_IDLE;
            failed = g_pca9685_test_state == PCA9685_TEST_ERROR || g_pca9685_extra_state == PCA9685_EXTRA_ERROR;
            break;
        case DOMAIN_WINK: done = g_pca9685_wink_state == PCA9685_WINK_IDLE; failed = g_pca9685_wink_state == PCA9685_WINK_ERROR; break;
        case DOMAIN_LAUGH: done = g_pca9685_laugh_state == PCA9685_LAUGH_IDLE; failed = g_pca9685_laugh_state == PCA9685_LAUGH_ERROR; break;
        case DOMAIN_SURPRISE: done = g_pca9685_surprise_state == PCA9685_SURPRISE_IDLE; failed = g_pca9685_surprise_state == PCA9685_SURPRISE_ERROR; break;
        case DOMAIN_YAWN: done = g_pca9685_yawn_state == PCA9685_YAWN_IDLE; failed = g_pca9685_yawn_state == PCA9685_YAWN_ERROR; break;
        case DOMAIN_SMILE:
            done = g_pca9685_cheek_state == PCA9685_CHEEK_IDLE && g_pca9685_corner_state == PCA9685_CORNER_IDLE;
            failed = g_pca9685_test_state == PCA9685_TEST_ERROR || g_pca9685_extra_state == PCA9685_EXTRA_ERROR;
            /* A failure on one board cancels the other pending half without further writes. */
            if (failed) { g_pca9685_cheek_state = PCA9685_CHEEK_ERROR; g_pca9685_corner_state = PCA9685_CORNER_ERROR; }
            break;
        case DOMAIN_EYES: done = g_pca9685_blink_state == PCA9685_BLINK_IDLE; failed = g_pca9685_blink_state == PCA9685_BLINK_ERROR; break;
        case DOMAIN_BROW: done = g_pca9685_brow_slider_state == PCA9685_BROW_SLIDER_IDLE; failed = g_pca9685_brow_slider_state == PCA9685_BROW_SLIDER_ERROR; break;
        case DOMAIN_CHEEK: done = g_pca9685_cheek_state == PCA9685_CHEEK_IDLE; failed = g_pca9685_cheek_state == PCA9685_CHEEK_ERROR; break;
        case DOMAIN_JAW:
            if (pending[i].code == 42U) { done = g_pca9685_mouth_state == PCA9685_MOUTH_IDLE; failed = g_pca9685_mouth_state == PCA9685_MOUTH_ERROR; }
            else { done = g_pca9685_jaw_slider_state == PCA9685_JAW_SLIDER_IDLE; failed = g_pca9685_jaw_slider_state == PCA9685_JAW_SLIDER_ERROR; } break;
        case DOMAIN_CORNER: done = g_pca9685_corner_state == PCA9685_CORNER_IDLE; failed = g_pca9685_corner_state == PCA9685_CORNER_ERROR; break;
        case DOMAIN_SPEECH: done = g_pca9685_speech_state == PCA9685_SPEECH_IDLE; failed = g_pca9685_speech_state == PCA9685_SPEECH_ERROR; break;
        default: break;
        }
        if (failed || done) {
            Reply(pending[i].code, failed ? "ERROR I2C; OUTPUT NOT GUARANTEED" : "DONE",
                  failed ? 0U : pending[i].parameter, pending[i].value);
            pending[i].active = 0U;
        }
    }
}

void SerialCommand_Poll(void)
{
    uint8_t byte; uint32_t now; HAL_StatusTypeDef status;
    if ((USART1->SR & (USART_SR_ORE | USART_SR_NE | USART_SR_FE | USART_SR_PE)) != 0U) {
        __HAL_UART_CLEAR_OREFLAG(&command_uart); line_invalid = 1U;
        ++g_serial_rx_error_count; return;
    }
    status = SerialCommand_ReadByte(&byte); now = HAL_GetTick();
    if (status != HAL_OK && status != HAL_TIMEOUT) { line_invalid = 1U; ++g_serial_rx_error_count; return; }
    if (line_length && (uint32_t)(now - line_started_ms) >= 2000U) { line_invalid = 1U; }
    if (status != HAL_OK) { return; }
    if (byte == '\n') {
        if (line_invalid || (line_length && !(line_length == 1U && line_buffer[0] == '\r'))) { ExecuteFrame(); }
        line_length = line_invalid = 0U; return;
    }
    if (!line_length) { line_started_ms = now; }
    if (line_length < sizeof(line_buffer)) { line_buffer[line_length++] = (char)byte; }
    else { line_invalid = 1U; }
}
