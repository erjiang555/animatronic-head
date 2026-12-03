#include "pca9685_board.h"

static I2C_HandleTypeDef s_i2c1;
static PCA9685_HandleTypeDef extra_pca9685;
static uint32_t extra_phase_started_ms;
static uint32_t extra_last_update_ms;
static uint8_t smile_linked;
volatile uint32_t g_pca9685_extra_state = PCA9685_EXTRA_IDLE;
volatile uint32_t g_pca9685_extra_status = HAL_OK;
volatile uint32_t g_pca9685_extra_shutdown_status = HAL_OK;
volatile uint32_t g_pca9685_pwm17_pulse_us = 0U;
volatile uint32_t g_pca9685_pwm18_pulse_us = 0U;
volatile uint32_t g_pca9685_pwm19_pulse_us = 0U;
volatile uint32_t g_pca9685_pwm21_pulse_us = 0U;
volatile uint32_t g_pca9685_pwm22_pulse_us = 0U;
volatile uint32_t g_pca9685_pwm23_pulse_us = 0U;
volatile uint32_t g_pca9685_pwm24_pulse_us = 0U;
volatile uint32_t g_pca9685_pwm25_pulse_us = 0U;
volatile uint32_t g_pca9685_pwm26_pulse_us = 0U;
volatile uint32_t g_pca9685_pwm27_pulse_us = 0U;
volatile uint32_t g_pca9685_extra_started = 0U;
volatile uint32_t g_pca9685_extra_completed = 0U;
static void LatchExtraError(HAL_StatusTypeDef cause);
static HAL_StatusTypeDef InitExtraBoard(void);
static volatile uint32_t * const extra_pulse_caches[PCA9685_EXTRA_INITIAL_CHANNELS] = {
    &g_pca9685_pwm17_pulse_us, &g_pca9685_pwm18_pulse_us, &g_pca9685_pwm19_pulse_us
};
static const uint16_t extra_home_us[PCA9685_EXTRA_INITIAL_CHANNELS] = {
    PCA9685_PWM17_INITIAL_US, PCA9685_PWM18_INITIAL_US, PCA9685_PWM19_INITIAL_US
};
static const uint8_t corner_channels[PCA9685_CORNER_CHANNELS] = {
    PCA9685_PWM21_CHANNEL, PCA9685_PWM22_CHANNEL, PCA9685_PWM23_CHANNEL, PCA9685_PWM24_CHANNEL
};
static const uint16_t corner_home_us[PCA9685_CORNER_CHANNELS] = {
    PCA9685_PWM21_INITIAL_US, PCA9685_PWM22_INITIAL_US,
    PCA9685_PWM23_INITIAL_US, PCA9685_PWM24_INITIAL_US
};
static volatile uint32_t * const corner_pulse_caches[PCA9685_CORNER_CHANNELS] = {
    &g_pca9685_pwm21_pulse_us, &g_pca9685_pwm22_pulse_us,
    &g_pca9685_pwm23_pulse_us, &g_pca9685_pwm24_pulse_us
};
static const uint8_t lower_lip_channels[PCA9685_LOWER_LIP_CHANNELS] = {
    PCA9685_PWM25_CHANNEL, PCA9685_PWM26_CHANNEL, PCA9685_PWM27_CHANNEL
};
static const uint16_t lower_lip_home_us[PCA9685_LOWER_LIP_CHANNELS] = {
    PCA9685_PWM25_HOME_US, PCA9685_PWM26_INITIAL_US, PCA9685_PWM27_INITIAL_US
};
static volatile uint32_t * const lower_lip_pulse_caches[PCA9685_LOWER_LIP_CHANNELS] = {
    &g_pca9685_pwm25_pulse_us, &g_pca9685_pwm26_pulse_us, &g_pca9685_pwm27_pulse_us
};
static uint32_t blink_started_ms;
static uint32_t eye_phase_started_ms;
static uint32_t eye_last_update_ms;
static uint16_t eye_approach_start_us;
static uint32_t mouth_phase_started_ms;
static uint32_t mouth_last_update_ms;
static uint16_t mouth_start_us;
volatile uint32_t g_pca9685_jaw_slider_state = PCA9685_JAW_SLIDER_IDLE;
volatile uint32_t g_pca9685_jaw_slider_completed = 0U;
static uint32_t jaw_started_ms, jaw_last_update_ms, jaw_move_ms;
static uint16_t jaw_from_us, jaw_target_us;
static uint16_t blink_restore_upper_us;
static uint16_t blink_restore_lower_us;
static uint16_t blink_restore_right_upper_us;
static uint16_t blink_restore_right_lower_us;
PCA9685_HandleTypeDef g_pca9685;
volatile uint32_t g_pca9685_init_status = HAL_ERROR;
volatile uint32_t g_pca9685_test_state = PCA9685_TEST_IDLE;
volatile uint32_t g_pca9685_test_status = HAL_OK;
volatile uint32_t g_pca9685_shutdown_status = HAL_OK;
volatile uint32_t g_pca9685_ch15_pulse_us = 0U;
volatile uint32_t g_pca9685_left_upper_status = HAL_OK;
volatile uint32_t g_pca9685_ch0_pulse_us = 0U;
volatile uint32_t g_pca9685_left_lower_status = HAL_OK;
volatile uint32_t g_pca9685_ch1_pulse_us = 0U;
volatile uint32_t g_pca9685_third_status = HAL_OK;
volatile uint32_t g_pca9685_ch2_pulse_us = 0U;
volatile uint32_t g_pca9685_fourth_status = HAL_OK;
volatile uint32_t g_pca9685_ch3_pulse_us = 0U;
volatile uint32_t g_pca9685_ch4_pulse_us = 0U;
volatile uint32_t g_pca9685_ch5_pulse_us = 0U;
volatile uint32_t g_pca9685_gaze_state[2] = {PCA9685_GAZE_IDLE,PCA9685_GAZE_IDLE};
typedef struct { uint16_t from_us, target_us; uint32_t duration_ms, started_ms, updated_ms; } GazeTrack;
static GazeTrack gaze_track[2];
volatile uint32_t g_pca9685_eye_sweep_state = PCA9685_EYE_IDLE;
volatile uint32_t g_pca9685_eye_sweep_status = HAL_OK;
volatile uint32_t g_pca9685_eye_sweep_started = 0U;
volatile uint32_t g_pca9685_eye_sweep_completed = 0U;
volatile uint32_t g_pca9685_ch6_pulse_us = 0U;
volatile uint32_t g_pca9685_mouth_state = PCA9685_MOUTH_IDLE;
volatile uint32_t g_pca9685_mouth_status = HAL_OK;
volatile uint32_t g_pca9685_mouth_cycles_remaining = 0U;
volatile uint32_t g_pca9685_mouth_started = 0U;
volatile uint32_t g_pca9685_mouth_completed = 0U;
volatile uint32_t g_pca9685_blink_state = PCA9685_BLINK_IDLE;
volatile uint32_t g_pca9685_blink_status = HAL_OK;
volatile uint32_t g_pca9685_blink_started = 0U;
volatile uint32_t g_pca9685_blink_completed = 0U;
volatile uint32_t g_pca9685_eyebrow_status = HAL_OK;
volatile uint32_t g_pca9685_ch8_pulse_us = 0U;
volatile uint32_t g_pca9685_ch9_pulse_us = 0U;
volatile uint32_t g_pca9685_ch10_pulse_us = 0U;
volatile uint32_t g_pca9685_ch11_pulse_us = 0U;
volatile uint32_t g_pca9685_ch12_pulse_us = 0U;
volatile uint32_t g_pca9685_ch13_pulse_us = 0U;
volatile uint32_t g_pca9685_ch14_pulse_us = 0U;
volatile uint32_t g_pca9685_cheek_state = PCA9685_CHEEK_IDLE;
volatile uint32_t g_pca9685_cheek_command = 0U;
volatile uint32_t g_pca9685_cheek_completed = 0U;
static uint32_t cheek_started_ms;
static uint32_t cheek_last_update_ms;
static uint16_t cheek_from_us[2];
static uint16_t cheek_target_us[2];
static uint32_t cheek_move_ms = PCA9685_CHEEK_MOVE_MS;
volatile uint32_t g_pca9685_corner_state = PCA9685_CORNER_IDLE;
volatile uint32_t g_pca9685_corner_completed = 0U;
static uint32_t corner_started_ms, corner_last_update_ms, corner_move_ms;
static uint16_t corner_from_us[4], corner_target_us[4];
volatile uint32_t g_pca9685_brow_slider_state = PCA9685_BROW_SLIDER_IDLE;
volatile uint32_t g_pca9685_brow_slider_completed = 0U;
static uint32_t brow_started_ms, brow_last_update_ms, brow_move_ms;
static uint16_t brow_from_us[4], brow_target_us[4];
static uint8_t brow_mask;
volatile uint32_t g_pca9685_speech_state = PCA9685_SPEECH_IDLE;
volatile uint32_t g_pca9685_speech_completed = 0U;
volatile uint32_t g_pca9685_yawn_state = PCA9685_YAWN_IDLE;
volatile uint32_t g_pca9685_surprise_state = PCA9685_SURPRISE_IDLE;
volatile uint32_t g_pca9685_laugh_state = PCA9685_LAUGH_IDLE;
volatile uint32_t g_pca9685_wink_state = PCA9685_WINK_IDLE;
static uint8_t WinkActive(void) {return g_pca9685_wink_state==PCA9685_WINK_RUNNING || g_pca9685_wink_state==PCA9685_WINK_RETURNING;}
static uint8_t LaughActive(void) {return g_pca9685_laugh_state==PCA9685_LAUGH_RUNNING || g_pca9685_laugh_state==PCA9685_LAUGH_RETURNING;}
static uint8_t SurpriseActive(void) {return g_pca9685_surprise_state==PCA9685_SURPRISE_RUNNING || g_pca9685_surprise_state==PCA9685_SURPRISE_RETURNING;}
static uint8_t YawnActive(void) {return g_pca9685_yawn_state==PCA9685_YAWN_RUNNING || g_pca9685_yawn_state==PCA9685_YAWN_RETURNING;}
static uint8_t SpeechActive(void)
{
    return g_pca9685_speech_state == PCA9685_SPEECH_RUNNING ||
           g_pca9685_speech_state == PCA9685_SPEECH_RETURNING;
}

typedef struct {
    uint8_t channel;
    uint16_t initial_us;
    uint16_t active_us;
    volatile uint32_t *pulse_cache;
} FacePullChannel;

static const FacePullChannel face_pull_channels[] = {
    {PCA9685_LEFT_CHEEK_CHANNEL, PCA9685_FACE_PULL_PULSE_US(PCA9685_LEFT_CHEEK_INITIAL_DEG),
     PCA9685_FACE_PULL_PULSE_US(PCA9685_LEFT_CHEEK_ACTIVE_DEG),
     &g_pca9685_ch12_pulse_us},
    {PCA9685_LEFT_NOSE_CHANNEL, PCA9685_FACE_PULL_PULSE_US(PCA9685_LEFT_NOSE_INITIAL_DEG),
     PCA9685_FACE_PULL_PULSE_US(PCA9685_LEFT_NOSE_ACTIVE_DEG),
     &g_pca9685_ch13_pulse_us},
    {PCA9685_RIGHT_CHEEK_CHANNEL, PCA9685_FACE_PULL_PULSE_US(PCA9685_RIGHT_CHEEK_INITIAL_DEG),
     PCA9685_FACE_PULL_PULSE_US(PCA9685_RIGHT_CHEEK_ACTIVE_DEG),
     &g_pca9685_ch14_pulse_us},
    {PCA9685_RIGHT_NOSE_CHANNEL, PCA9685_FACE_PULL_PULSE_US(PCA9685_RIGHT_NOSE_INITIAL_DEG),
     PCA9685_FACE_PULL_PULSE_US(PCA9685_RIGHT_NOSE_ACTIVE_DEG),
     &g_pca9685_ch15_pulse_us}
};

typedef struct {
    uint8_t channel;
    uint16_t initial_us;
    uint16_t active_us;
    uint16_t frown_us;
    volatile uint32_t *pulse_cache;
} EyebrowChannel;

static const EyebrowChannel eyebrow_channels[] = {
    {PCA9685_BROW_1_CHANNEL, PCA9685_BROW_PULSE_US(PCA9685_BROW_1_INITIAL_DEG),
     PCA9685_BROW_PULSE_US(PCA9685_BROW_1_ACTIVE_DEG),
     PCA9685_BROW_PULSE_US(PCA9685_BROW_1_FROWN_DEG), &g_pca9685_ch8_pulse_us},
    {PCA9685_BROW_2_CHANNEL, PCA9685_BROW_PULSE_US(PCA9685_BROW_2_INITIAL_DEG),
     PCA9685_BROW_PULSE_US(PCA9685_BROW_2_ACTIVE_DEG),
     PCA9685_BROW_PULSE_US(PCA9685_BROW_2_FROWN_DEG), &g_pca9685_ch9_pulse_us},
    {PCA9685_BROW_3_CHANNEL, PCA9685_BROW_PULSE_US(PCA9685_BROW_3_INITIAL_DEG),
     PCA9685_BROW_PULSE_US(PCA9685_BROW_3_ACTIVE_DEG),
     PCA9685_BROW_PULSE_US(PCA9685_BROW_3_FROWN_DEG), &g_pca9685_ch10_pulse_us},
    {PCA9685_BROW_4_CHANNEL, PCA9685_BROW_PULSE_US(PCA9685_BROW_4_INITIAL_DEG),
     PCA9685_BROW_PULSE_US(PCA9685_BROW_4_ACTIVE_DEG),
     PCA9685_BROW_PULSE_US(PCA9685_BROW_4_FROWN_DEG), &g_pca9685_ch11_pulse_us}
};

typedef enum {
    BROW_POSE_INITIAL,
    BROW_POSE_ACTIVE,
    BROW_POSE_FROWN
} EyebrowPose;

static void LatchBusError(HAL_StatusTypeDef cause)
{
    g_pca9685_speech_state = PCA9685_SPEECH_ERROR;
    g_pca9685_yawn_state = PCA9685_YAWN_ERROR;
    g_pca9685_surprise_state = PCA9685_SURPRISE_ERROR;
    g_pca9685_laugh_state = PCA9685_LAUGH_ERROR;
    g_pca9685_wink_state = PCA9685_WINK_ERROR;
    /* A failed write may be partial. Do not advance or silently retry motion.
       Best-effort ALL_OFF remains available even after the driver faults. */
    g_pca9685_test_state = PCA9685_TEST_ERROR;
    g_pca9685_gaze_state[0] = g_pca9685_gaze_state[1] = PCA9685_GAZE_ERROR;
    g_pca9685_jaw_slider_state = PCA9685_JAW_SLIDER_ERROR;
    g_pca9685_brow_slider_state = PCA9685_BROW_SLIDER_ERROR;
    g_pca9685_cheek_state = PCA9685_CHEEK_ERROR;
    g_pca9685_corner_state = PCA9685_CORNER_ERROR;
    g_pca9685_test_status = (uint32_t)cause;
    g_pca9685_left_upper_status = (uint32_t)cause;
    g_pca9685_left_lower_status = (uint32_t)cause;
    g_pca9685_third_status = (uint32_t)cause;
    g_pca9685_fourth_status = (uint32_t)cause;
    g_pca9685_eye_sweep_state = PCA9685_EYE_ERROR;
    g_pca9685_eye_sweep_status = (uint32_t)cause;
    g_pca9685_mouth_state = PCA9685_MOUTH_ERROR;
    g_pca9685_mouth_status = (uint32_t)cause;
    g_pca9685_mouth_cycles_remaining = 0U;
    g_pca9685_blink_state = PCA9685_BLINK_ERROR;
    g_pca9685_blink_status = (uint32_t)cause;
    g_pca9685_eyebrow_status = (uint32_t)cause;
    g_pca9685_shutdown_status = (uint32_t)PCA9685_AllOff(&g_pca9685);
    if (g_pca9685_shutdown_status == HAL_OK) {
        g_pca9685_ch15_pulse_us = 0U;
        g_pca9685_ch0_pulse_us = 0U;
        g_pca9685_ch1_pulse_us = 0U;
        g_pca9685_ch2_pulse_us = 0U;
        g_pca9685_ch3_pulse_us = 0U;
        g_pca9685_ch4_pulse_us = 0U;
    g_pca9685_ch5_pulse_us = 0U;
        g_pca9685_ch6_pulse_us = 0U;
        g_pca9685_ch8_pulse_us = 0U;
        g_pca9685_ch9_pulse_us = 0U;
        g_pca9685_ch10_pulse_us = 0U;
        g_pca9685_ch11_pulse_us = 0U;
        g_pca9685_ch12_pulse_us = 0U;
        g_pca9685_ch13_pulse_us = 0U;
        g_pca9685_ch14_pulse_us = 0U;
    }
    g_pca9685.initialized = 0U;
    g_pca9685.last_status = cause;
    if (extra_pca9685.initialized) { LatchExtraError(cause); }
}

static HAL_StatusTypeDef SetFacePullPose(uint8_t nose, uint8_t active)
{
    uint32_t i;
    HAL_StatusTypeDef status;
    if (!g_pca9685.initialized || g_pca9685_test_state == PCA9685_TEST_ERROR) {
        return HAL_ERROR;
    }
    if (!nose) { g_pca9685_cheek_state = PCA9685_CHEEK_IDLE; }
    /* Alternating entries select left/right cheek (0,2) or nose (1,3). */
    for (i = nose ? 1U : 0U; i < sizeof(face_pull_channels) / sizeof(face_pull_channels[0]); i += 2U) {
        const FacePullChannel *pull = &face_pull_channels[i];
        uint16_t target = active ? pull->active_us : pull->initial_us;
        if (*pull->pulse_cache == target) { continue; }
        status = PCA9685_SetPulseUs(&g_pca9685, pull->channel, target);
        if (status != HAL_OK) {
            LatchBusError(status);
            return status;
        }
        *pull->pulse_cache = target;
    }
    return HAL_OK;
}

HAL_StatusTypeDef PCA9685_RaiseCheeks(void) { return SetFacePullPose(0U, 1U); }
HAL_StatusTypeDef PCA9685_RestoreCheeks(void) { return SetFacePullPose(0U, 0U); }
HAL_StatusTypeDef PCA9685_RetractNose(void) { return SetFacePullPose(1U, 1U); }
HAL_StatusTypeDef PCA9685_RestoreNose(void) { return SetFacePullPose(1U, 0U); }

HAL_StatusTypeDef PCA9685_StartCheekSmile(uint8_t restore)
{
    if (!g_pca9685.initialized || g_pca9685_test_state == PCA9685_TEST_ERROR ||
        g_pca9685_cheek_state == PCA9685_CHEEK_ERROR ||
        g_pca9685_ch12_pulse_us < 500U || g_pca9685_ch12_pulse_us > 2500U ||
        g_pca9685_ch14_pulse_us < 500U || g_pca9685_ch14_pulse_us > 2500U) {
        return HAL_ERROR;
    }
    if (g_pca9685_cheek_state == PCA9685_CHEEK_MOVING) { return HAL_BUSY; }
    cheek_from_us[0] = (uint16_t)g_pca9685_ch12_pulse_us;
    cheek_from_us[1] = (uint16_t)g_pca9685_ch14_pulse_us;
    cheek_target_us[0] = restore ? PCA9685_FACE_PULL_PULSE_US(PCA9685_LEFT_CHEEK_INITIAL_DEG) :
                                 PCA9685_FACE_PULL_PULSE_US(PCA9685_CHEEK_SMILE_LEFT_DEG);
    cheek_target_us[1] = restore ? PCA9685_FACE_PULL_PULSE_US(PCA9685_RIGHT_CHEEK_INITIAL_DEG) :
                                 PCA9685_FACE_PULL_PULSE_US(PCA9685_CHEEK_SMILE_RIGHT_DEG);
    g_pca9685_cheek_command = restore ? 27U : 26U;
    cheek_move_ms = PCA9685_CHEEK_MOVE_MS;
    cheek_started_ms = HAL_GetTick();
    cheek_last_update_ms = cheek_started_ms;
    g_pca9685_cheek_state = PCA9685_CHEEK_MOVING;
    return HAL_OK;
}

HAL_StatusTypeDef PCA9685_SetCheekTarget(uint16_t angle)
{
    if (angle > PCA9685_CHEEK_MAX_TRAVEL_DEG) { return HAL_ERROR; }
    return PCA9685_SetCheekTargetX10((uint16_t)(angle * 10U));
}

HAL_StatusTypeDef PCA9685_SetCheekTargetX10(uint16_t angle)
{
    uint16_t left, right;
    uint32_t left_distance, right_distance, distance;
    if (angle > PCA9685_CHEEK_MAX_TRAVEL_DEG * 10U || !g_pca9685.initialized ||
        g_pca9685_test_state == PCA9685_TEST_ERROR || g_pca9685_cheek_state == PCA9685_CHEEK_ERROR ||
        g_pca9685_ch12_pulse_us < 500U || g_pca9685_ch12_pulse_us > 2500U ||
        g_pca9685_ch14_pulse_us < 500U || g_pca9685_ch14_pulse_us > 2500U) { return HAL_ERROR; }
    if (g_pca9685_cheek_state == PCA9685_CHEEK_MOVING && g_pca9685_cheek_command != 30U) { return HAL_BUSY; }
    left = (uint16_t)PCA9685_EXTRA_PULSE_US_X10(angle);
    right = (uint16_t)PCA9685_EXTRA_PULSE_US_X10(1800U - angle);
    if (g_pca9685_cheek_state == PCA9685_CHEEK_MOVING &&
        cheek_target_us[0] == left && cheek_target_us[1] == right) { return HAL_OK; }
    cheek_from_us[0] = (uint16_t)g_pca9685_ch12_pulse_us;
    cheek_from_us[1] = (uint16_t)g_pca9685_ch14_pulse_us;
    cheek_target_us[0] = left;
    cheek_target_us[1] = right;
    left_distance = left > cheek_from_us[0] ? left - cheek_from_us[0] : cheek_from_us[0] - left;
    right_distance = right > cheek_from_us[1] ? right - cheek_from_us[1] : cheek_from_us[1] - right;
    distance = left_distance > right_distance ? left_distance : right_distance;
    /* Small drags follow in150ms; full60-degree travel uses600ms. */
    cheek_move_ms = (distance * PCA9685_CHEEK_MOVE_MS + 333U) / 667U;
    if (cheek_move_ms < PCA9685_CHEEK_TRACK_MS) { cheek_move_ms = PCA9685_CHEEK_TRACK_MS; }
    if (cheek_move_ms > PCA9685_CHEEK_MOVE_MS) { cheek_move_ms = PCA9685_CHEEK_MOVE_MS; }
    g_pca9685_cheek_command = 30U;
    cheek_started_ms = HAL_GetTick();
    cheek_last_update_ms = cheek_started_ms;
    g_pca9685_cheek_state = PCA9685_CHEEK_MOVING;
    return HAL_OK;
}

static void UpdateCheekSmile(void)
{
    uint32_t now, elapsed, progress, weight, i;
    if (g_pca9685_cheek_state != PCA9685_CHEEK_MOVING) { return; }
    now = HAL_GetTick();
    elapsed = (uint32_t)(now - cheek_started_ms);
    if (elapsed < cheek_move_ms &&
        (uint32_t)(now - cheek_last_update_ms) < PCA9685_CHEEK_UPDATE_MS) { return; }
    progress = elapsed >= cheek_move_ms ? 1000U : elapsed * 1000U / cheek_move_ms;
    weight = progress * progress * (3000U - 2U * progress) / 1000000U;
    for (i = 0U; i < 2U; ++i) {
        const FacePullChannel *pull = &face_pull_channels[i * 2U];
        int32_t delta = (int32_t)cheek_target_us[i] - (int32_t)cheek_from_us[i];
        uint32_t distance = (uint32_t)(delta < 0 ? -delta : delta);
        uint32_t offset = (distance * weight + 500U) / 1000U;
        uint16_t pulse = (uint16_t)(delta < 0 ? cheek_from_us[i] - offset : cheek_from_us[i] + offset);
        HAL_StatusTypeDef status;
        if (*pull->pulse_cache == pulse) { continue; }
        status = PCA9685_SetPulseUs(&g_pca9685, pull->channel, pulse);
        if (status != HAL_OK) { LatchBusError(status); return; }
        *pull->pulse_cache = pulse;
    }
    cheek_last_update_ms = now;
    if (elapsed >= cheek_move_ms) {
        g_pca9685_cheek_state = PCA9685_CHEEK_IDLE;
        ++g_pca9685_cheek_completed;
    }
}

static HAL_StatusTypeDef SetEyebrowPose(EyebrowPose pose, uint8_t first, uint8_t end)
{
    uint32_t i;
    HAL_StatusTypeDef status;
    if (!g_pca9685.initialized || g_pca9685_test_state == PCA9685_TEST_ERROR) {
        return HAL_ERROR;
    }
    /* Any explicit brow pose cancels the slider; unselected channels hold. */
    g_pca9685_brow_slider_state = PCA9685_BROW_SLIDER_IDLE;
    brow_mask = 0U;
    /* Entries [0,2) are inner brows; [2,4) are outer brows. */
    for (i = first; i < end; ++i) {
        const EyebrowChannel *brow = &eyebrow_channels[i];
        uint16_t target = pose == BROW_POSE_FROWN ? brow->frown_us :
                          (pose == BROW_POSE_ACTIVE ? brow->active_us : brow->initial_us);
        if (*brow->pulse_cache == target) { continue; }
        status = PCA9685_SetPulseUs(&g_pca9685, brow->channel, target);
        if (status != HAL_OK) {
            /* Earlier channels may already have moved. Stop at the failed write. */
            LatchBusError(status);
            return status;
        }
        *brow->pulse_cache = target;
    }
    g_pca9685_eyebrow_status = HAL_OK;
    return HAL_OK;
}

HAL_StatusTypeDef PCA9685_SetBrowTarget(uint8_t mode, uint16_t value)
{
    if (mode > 2U || value > (mode == 0U ? 100U : (mode == 1U ? PCA9685_BROW_INNER_MAX_X10 / 10U : 30U))) { return HAL_ERROR; }
    return PCA9685_SetBrowTargetX10(mode, (uint16_t)(value * 10U));
}

HAL_StatusTypeDef PCA9685_SetBrowTargetX10(uint8_t mode, uint16_t value)
{
    uint32_t i, distance = 0U;
    uint16_t inner, outer, degrees_x10[4], targets[4];
    uint8_t mask, same = 1U;
    if (mode > 2U || value > (mode == 0U ? 1000U : (mode == 1U ? PCA9685_BROW_INNER_MAX_X10 : 300U)) ||
        !g_pca9685.initialized || g_pca9685_test_state == PCA9685_TEST_ERROR ||
        g_pca9685_brow_slider_state == PCA9685_BROW_SLIDER_ERROR) { return HAL_ERROR; }
    inner = mode == 0U ? (uint16_t)((PCA9685_BROW_INNER_MAX_X10 * value + 500U) / 1000U) : value;
    outer = mode == 0U ? (uint16_t)((value * 3U + 5U) / 10U) : value;
    degrees_x10[0] = 1350U - inner;
    degrees_x10[1] = 300U + inner;
    degrees_x10[2] = 800U - outer;
    degrees_x10[3] = outer;
    mask = mode == 0U ? 15U : (mode == 1U ? 3U : 12U);
    for (i = 0U; i < 4U; ++i) {
        uint32_t current = *eyebrow_channels[i].pulse_cache, delta;
        targets[i] = (uint16_t)current;
        if (!(mask & (1U << i))) { continue; }
        if (current < 500U || current > 2500U) { return HAL_ERROR; }
        targets[i] = (uint16_t)(500U + (2000U * degrees_x10[i] + 900U) / 1800U);
        if (targets[i] != brow_target_us[i]) { same = 0U; }
        delta = targets[i] > current ? targets[i] - current : current - targets[i];
        if (delta > distance) { distance = delta; }
    }
    if (g_pca9685_brow_slider_state == PCA9685_BROW_SLIDER_MOVING && brow_mask == mask && same) { return HAL_OK; }
    for (i = 0U; i < 4U; ++i) {
        brow_from_us[i] = (uint16_t)*eyebrow_channels[i].pulse_cache;
        brow_target_us[i] = targets[i];
    }
    brow_mask = mask;
    brow_move_ms = (distance * 600U + 166U) / 333U;
    if (brow_move_ms < 150U) { brow_move_ms = 150U; }
    if (brow_move_ms > 600U) { brow_move_ms = 600U; }
    brow_started_ms = HAL_GetTick(); brow_last_update_ms = brow_started_ms;
    g_pca9685_brow_slider_state = PCA9685_BROW_SLIDER_MOVING;
    return HAL_OK;
}

static void UpdateBrowSlider(void)
{
    uint32_t now, elapsed, progress, weight, i;
    if (g_pca9685_brow_slider_state != PCA9685_BROW_SLIDER_MOVING) { return; }
    now = HAL_GetTick(); elapsed = (uint32_t)(now - brow_started_ms);
    if (elapsed < brow_move_ms && (uint32_t)(now - brow_last_update_ms) < 20U) { return; }
    progress = elapsed >= brow_move_ms ? 1000U : elapsed * 1000U / brow_move_ms;
    weight = progress * progress * (3000U - 2U * progress) / 1000000U;
    for (i = 0U; i < 4U; ++i) {
        int32_t delta;
        uint32_t offset;
        uint16_t pulse;
        HAL_StatusTypeDef status;
        if (!(brow_mask & (1U << i))) { continue; }
        delta = (int32_t)brow_target_us[i] - (int32_t)brow_from_us[i];
        offset = ((uint32_t)(delta < 0 ? -delta : delta) * weight + 500U) / 1000U;
        pulse = (uint16_t)(delta < 0 ? brow_from_us[i] - offset : brow_from_us[i] + offset);
        if (*eyebrow_channels[i].pulse_cache == pulse) { continue; }
        status = PCA9685_SetPulseUs(&g_pca9685, eyebrow_channels[i].channel, pulse);
        if (status != HAL_OK) { LatchBusError(status); return; }
        *eyebrow_channels[i].pulse_cache = pulse;
    }
    brow_last_update_ms = now;
    if (elapsed >= brow_move_ms) {
        g_pca9685_brow_slider_state = PCA9685_BROW_SLIDER_IDLE;
        ++g_pca9685_brow_slider_completed;
    }
}

HAL_StatusTypeDef PCA9685_ActivateEyebrows(void)
{
    return SetEyebrowPose(BROW_POSE_ACTIVE, 0U, 4U);
}

HAL_StatusTypeDef PCA9685_RestoreEyebrows(void)
{
    return SetEyebrowPose(BROW_POSE_INITIAL, 0U, 4U);
}

HAL_StatusTypeDef PCA9685_FrownEyebrows(void)
{
    return SetEyebrowPose(BROW_POSE_FROWN, 0U, 4U);
}

HAL_StatusTypeDef PCA9685_ActivateInnerEyebrows(void)
{
    return SetEyebrowPose(BROW_POSE_ACTIVE, 0U, 2U);
}

HAL_StatusTypeDef PCA9685_RestoreInnerEyebrows(void)
{
    return SetEyebrowPose(BROW_POSE_INITIAL, 0U, 2U);
}

HAL_StatusTypeDef PCA9685_ActivateOuterEyebrows(void)
{
    return SetEyebrowPose(BROW_POSE_ACTIVE, 2U, 4U);
}

HAL_StatusTypeDef PCA9685_RestoreOuterEyebrows(void)
{
    return SetEyebrowPose(BROW_POSE_INITIAL, 2U, 4U);
}

HAL_StatusTypeDef PCA9685_BoardInit(void)
{
    smile_linked = 0U;
    g_pca9685_yawn_state = PCA9685_YAWN_IDLE;
    g_pca9685_surprise_state = PCA9685_SURPRISE_IDLE;
    g_pca9685_laugh_state = PCA9685_LAUGH_IDLE;
    g_pca9685_wink_state = PCA9685_WINK_IDLE;
    g_pca9685_speech_state = PCA9685_SPEECH_IDLE;
    g_pca9685_gaze_state[0] = g_pca9685_gaze_state[1] = PCA9685_GAZE_IDLE;
    GPIO_InitTypeDef pins = {0};
    HAL_StatusTypeDef status;
    uint32_t i;
    g_pca9685_jaw_slider_state = PCA9685_JAW_SLIDER_IDLE;
    g_pca9685_cheek_state = PCA9685_CHEEK_IDLE;
    g_pca9685_cheek_command = 0U;
    g_pca9685_brow_slider_state = PCA9685_BROW_SLIDER_IDLE;
    brow_mask = 0U;
    g_pca9685_corner_state = PCA9685_CORNER_IDLE;
    /* Keep extension state/caches until reinit succeeds or a fault shuts it
       down, so a primary reinit failure also stops an already active board. */
    g_pca9685_test_state = PCA9685_TEST_IDLE;
    g_pca9685_test_status = HAL_OK;
    g_pca9685_shutdown_status = HAL_OK;
    g_pca9685_left_upper_status = HAL_OK;
    g_pca9685_left_lower_status = HAL_OK;
    g_pca9685_third_status = HAL_OK;
    g_pca9685_fourth_status = HAL_OK;
    g_pca9685_eyebrow_status = HAL_OK;
    g_pca9685_eye_sweep_state = PCA9685_EYE_IDLE;
    g_pca9685_eye_sweep_status = HAL_OK;
    eye_phase_started_ms = 0U;
    eye_last_update_ms = 0U;
    eye_approach_start_us = 0U;
    g_pca9685_mouth_state = PCA9685_MOUTH_IDLE;
    g_pca9685_mouth_status = HAL_OK;
    g_pca9685_mouth_cycles_remaining = 0U;
    mouth_phase_started_ms = 0U;
    mouth_last_update_ms = 0U;
    mouth_start_us = 0U;
    g_pca9685_blink_state = PCA9685_BLINK_IDLE;
    g_pca9685_blink_status = HAL_OK;
    blink_restore_upper_us = 0U;
    blink_restore_lower_us = 0U;
    blink_restore_right_upper_us = 0U;
    blink_restore_right_lower_us = 0U;
    g_pca9685.initialized = 0U;
    __HAL_RCC_AFIO_CLK_ENABLE();
    __HAL_RCC_GPIOB_CLK_ENABLE();
    __HAL_RCC_I2C1_CLK_ENABLE();
    __HAL_AFIO_REMAP_I2C1_DISABLE();
    pins.Pin = GPIO_PIN_6 | GPIO_PIN_7;
    pins.Mode = GPIO_MODE_AF_OD;
    pins.Speed = GPIO_SPEED_FREQ_HIGH;
    HAL_GPIO_Init(GPIOB, &pins);
    __HAL_RCC_I2C1_FORCE_RESET();
    __HAL_RCC_I2C1_RELEASE_RESET();
    s_i2c1.Instance = I2C1;
    s_i2c1.Init.ClockSpeed = 100000U;
    s_i2c1.Init.DutyCycle = I2C_DUTYCYCLE_2;
    s_i2c1.Init.OwnAddress1 = 0U;
    s_i2c1.Init.AddressingMode = I2C_ADDRESSINGMODE_7BIT;
    s_i2c1.Init.DualAddressMode = I2C_DUALADDRESS_DISABLE;
    s_i2c1.Init.OwnAddress2 = 0U;
    s_i2c1.Init.GeneralCallMode = I2C_GENERALCALL_DISABLE;
    s_i2c1.Init.NoStretchMode = I2C_NOSTRETCH_DISABLE;
    status = HAL_I2C_Init(&s_i2c1);
    if (status == HAL_OK) {
        status = PCA9685_Init(&g_pca9685, &s_i2c1, PCA9685_BOARD_ADDRESS,
                            PCA9685_BOARD_OSC_HZ, PCA9685_BOARD_FREQUENCY_HZ);
    }
    g_pca9685_init_status = (uint32_t)status;
    if (status != HAL_OK) {
        g_pca9685_test_state = PCA9685_TEST_ERROR;
        g_pca9685_test_status = (uint32_t)status;
        g_pca9685_left_upper_status = (uint32_t)status;
        g_pca9685_left_lower_status = (uint32_t)status;
        g_pca9685_third_status = (uint32_t)status;
        g_pca9685_fourth_status = (uint32_t)status;
        g_pca9685_eye_sweep_state = PCA9685_EYE_ERROR;
        g_pca9685_eye_sweep_status = (uint32_t)status;
        g_pca9685_mouth_state = PCA9685_MOUTH_ERROR;
        g_pca9685_mouth_status = (uint32_t)status;
        g_pca9685_blink_state = PCA9685_BLINK_ERROR;
        g_pca9685_blink_status = (uint32_t)status;
        g_pca9685_eyebrow_status = (uint32_t)status;
        if (extra_pca9685.initialized) { LatchExtraError(status); }
        return status;
    }
    /* PCA initialization has disabled every channel. Establish the user-
       selected eyelid, eyeball, mouth, eyebrow and face pull cord baselines. */
    g_pca9685_ch15_pulse_us = 0U;
    g_pca9685_ch0_pulse_us = 0U;
    g_pca9685_ch1_pulse_us = 0U;
    g_pca9685_ch2_pulse_us = 0U;
    g_pca9685_ch3_pulse_us = 0U;
    g_pca9685_ch4_pulse_us = 0U;
    g_pca9685_ch5_pulse_us = 0U;
    g_pca9685_ch6_pulse_us = 0U;
    g_pca9685_ch8_pulse_us = 0U;
    g_pca9685_ch9_pulse_us = 0U;
    g_pca9685_ch10_pulse_us = 0U;
    g_pca9685_ch11_pulse_us = 0U;
    g_pca9685_ch12_pulse_us = 0U;
    g_pca9685_ch13_pulse_us = 0U;
    g_pca9685_ch14_pulse_us = 0U;
    status = PCA9685_SetPulseUs(&g_pca9685, PCA9685_LEFT_UPPER_EYELID_CHANNEL,
        (uint16_t)PCA9685_LEFT_UPPER_PULSE_US(PCA9685_LEFT_UPPER_INITIAL_DEG));
    g_pca9685_init_status = (uint32_t)status;
    if (status != HAL_OK) {
        LatchBusError(status);
        return status;
    }
    g_pca9685_ch0_pulse_us = PCA9685_LEFT_UPPER_PULSE_US(PCA9685_LEFT_UPPER_INITIAL_DEG);
    status = PCA9685_SetPulseUs(&g_pca9685, PCA9685_LEFT_LOWER_EYELID_CHANNEL,
        (uint16_t)PCA9685_LEFT_LOWER_PULSE_US(PCA9685_LEFT_LOWER_INITIAL_DEG));
    g_pca9685_init_status = (uint32_t)status;
    if (status != HAL_OK) {
        LatchBusError(status);
        return status;
    }
    g_pca9685_ch1_pulse_us = PCA9685_LEFT_LOWER_PULSE_US(PCA9685_LEFT_LOWER_INITIAL_DEG);
    status = PCA9685_SetPulseUs(&g_pca9685, PCA9685_THIRD_EYELID_CHANNEL,
        (uint16_t)PCA9685_THIRD_PULSE_US(PCA9685_THIRD_INITIAL_DEG));
    g_pca9685_init_status = (uint32_t)status;
    if (status != HAL_OK) {
        LatchBusError(status);
        return status;
    }
    g_pca9685_ch2_pulse_us = PCA9685_THIRD_PULSE_US(PCA9685_THIRD_INITIAL_DEG);
    status = PCA9685_SetPulseUs(&g_pca9685, PCA9685_FOURTH_EYELID_CHANNEL,
        (uint16_t)PCA9685_FOURTH_PULSE_US(PCA9685_FOURTH_INITIAL_DEG));
    g_pca9685_init_status = (uint32_t)status;
    if (status != HAL_OK) {
        LatchBusError(status);
        return status;
    }
    g_pca9685_ch3_pulse_us = PCA9685_FOURTH_PULSE_US(PCA9685_FOURTH_INITIAL_DEG);
    status = PCA9685_SetPulseUs(&g_pca9685, PCA9685_EYE_CHANNEL,
        (uint16_t)PCA9685_EYE_PULSE_US(PCA9685_EYE_INITIAL_DEG));
    g_pca9685_init_status = (uint32_t)status;
    if (status != HAL_OK) {
        LatchBusError(status);
        return status;
    }
    g_pca9685_ch4_pulse_us = PCA9685_EYE_PULSE_US(PCA9685_EYE_INITIAL_DEG);
    status = PCA9685_SetPulseUs(&g_pca9685, PCA9685_GAZE_VERTICAL_CHANNEL,
        (uint16_t)PCA9685_MOUTH_PULSE_US_X10(PCA9685_GAZE_VERTICAL_HOME_X10));
    g_pca9685_init_status = (uint32_t)status;
    if (status != HAL_OK) { LatchBusError(status); return status; }
    g_pca9685_ch5_pulse_us = PCA9685_MOUTH_PULSE_US_X10(PCA9685_GAZE_VERTICAL_HOME_X10);
    status = PCA9685_SetPulseUs(&g_pca9685, PCA9685_MOUTH_CHANNEL,
        (uint16_t)PCA9685_MOUTH_INITIAL_US);
    g_pca9685_init_status = (uint32_t)status;
    if (status != HAL_OK) {
        LatchBusError(status);
        return status;
    }
    g_pca9685_ch6_pulse_us = PCA9685_MOUTH_INITIAL_US;
    status = PCA9685_RestoreEyebrows();
    g_pca9685_init_status = (uint32_t)status;
    if (status != HAL_OK) { return status; }
    for (i = 0U; i < sizeof(face_pull_channels) / sizeof(face_pull_channels[0]); ++i) {
        const FacePullChannel *pull = &face_pull_channels[i];
        status = PCA9685_SetPulseUs(&g_pca9685, pull->channel, pull->initial_us);
        g_pca9685_init_status = (uint32_t)status;
        if (status != HAL_OK) {
            LatchBusError(status);
            return status;
        }
        *pull->pulse_cache = pull->initial_us;
    }
    /* An absent/faulted extension is reported separately; 0x40 remains usable. */
    (void)InitExtraBoard();
    return HAL_OK;
}

static HAL_StatusTypeDef SetEyelidPulse(uint8_t channel, uint16_t target,
                                     volatile uint32_t *pulse_cache,
                                     volatile uint32_t *last_status, uint8_t force_write)
{
    HAL_StatusTypeDef status;
    if (!g_pca9685.initialized || g_pca9685_test_state == PCA9685_TEST_ERROR) {
        *last_status = HAL_ERROR;
        return HAL_ERROR;
    }
    if (!force_write && *pulse_cache == target) {
        return HAL_OK;
    }
    status = PCA9685_SetPulseUs(&g_pca9685, channel, target);
    *last_status = (uint32_t)status;
    if (status != HAL_OK) {
        LatchBusError(status);
        return status;
    }
    *pulse_cache = target;
    return HAL_OK;
}

static HAL_StatusTypeDef SetManualEyelidPulse(uint8_t channel, uint16_t target,
                                           volatile uint32_t *pulse_cache,
                                           volatile uint32_t *last_status,
                                           uint8_t force_write)
{
    HAL_StatusTypeDef status = SetEyelidPulse(channel, target, pulse_cache,
                                            last_status, force_write);
    if (status == HAL_OK && g_pca9685_blink_state == PCA9685_BLINK_HOLD) {
        /* A newer explicit command wins, including a duplicate closed target.
           Other eyelids retain their own scheduled restore deadlines. */
        if (channel == PCA9685_LEFT_UPPER_EYELID_CHANNEL) {
            blink_restore_upper_us = target;
        } else if (channel == PCA9685_LEFT_LOWER_EYELID_CHANNEL) {
            blink_restore_lower_us = target;
        } else if (channel == PCA9685_THIRD_EYELID_CHANNEL) {
            blink_restore_right_upper_us = target;
        } else if (channel == PCA9685_FOURTH_EYELID_CHANNEL) {
            blink_restore_right_lower_us = target;
        }
    }
    return status;
}

HAL_StatusTypeDef PCA9685_CloseFourthEyelid(void)
{
    return SetManualEyelidPulse(PCA9685_FOURTH_EYELID_CHANNEL,
        (uint16_t)PCA9685_FOURTH_PULSE_US(PCA9685_FOURTH_CLOSED_DEG),
        &g_pca9685_ch3_pulse_us, &g_pca9685_fourth_status, 0U);
}

HAL_StatusTypeDef PCA9685_OpenFourthEyelid(void)
{
    return SetManualEyelidPulse(PCA9685_FOURTH_EYELID_CHANNEL,
        (uint16_t)PCA9685_FOURTH_PULSE_US(PCA9685_FOURTH_OPEN_DEG),
        &g_pca9685_ch3_pulse_us, &g_pca9685_fourth_status, 0U);
}

HAL_StatusTypeDef PCA9685_ResetThirdEyelid(void)
{
    return SetManualEyelidPulse(PCA9685_THIRD_EYELID_CHANNEL,
        (uint16_t)PCA9685_THIRD_PULSE_US(PCA9685_THIRD_SINGLE_OPEN_DEG),
        &g_pca9685_ch2_pulse_us, &g_pca9685_third_status, 0U);
}

HAL_StatusTypeDef PCA9685_CloseThirdEyelid(void)
{
    return SetManualEyelidPulse(PCA9685_THIRD_EYELID_CHANNEL,
        (uint16_t)PCA9685_THIRD_PULSE_US(PCA9685_THIRD_CLOSED_DEG),
        &g_pca9685_ch2_pulse_us, &g_pca9685_third_status, 0U);
}

HAL_StatusTypeDef PCA9685_CloseLeftUpperEyelid(void)
{
    return SetManualEyelidPulse(PCA9685_LEFT_UPPER_EYELID_CHANNEL,
        (uint16_t)PCA9685_LEFT_UPPER_PULSE_US(PCA9685_LEFT_UPPER_CLOSED_DEG),
        &g_pca9685_ch0_pulse_us, &g_pca9685_left_upper_status, 0U);
}

static HAL_StatusTypeDef SetBothEyesPose(uint8_t closed)
{
    HAL_StatusTypeDef status;
    /* Manual writes also replace all four pending blink restore targets.
       Stop on the first failure; successful channels may already have moved. */
    status = SetManualEyelidPulse(PCA9685_LEFT_UPPER_EYELID_CHANNEL,
        (uint16_t)PCA9685_LEFT_UPPER_PULSE_US(closed ? PCA9685_LEFT_UPPER_CLOSED_DEG :
                                                     PCA9685_BOTH_OPEN_LEFT_UPPER_DEG),
        &g_pca9685_ch0_pulse_us, &g_pca9685_left_upper_status, 0U);
    if (status != HAL_OK) { return status; }
    status = SetManualEyelidPulse(PCA9685_LEFT_LOWER_EYELID_CHANNEL,
        (uint16_t)PCA9685_LEFT_LOWER_PULSE_US(closed ? PCA9685_LEFT_LOWER_CLOSED_DEG :
                                                     PCA9685_BOTH_OPEN_LEFT_LOWER_DEG),
        &g_pca9685_ch1_pulse_us, &g_pca9685_left_lower_status, 0U);
    if (status != HAL_OK) { return status; }
    status = SetManualEyelidPulse(PCA9685_THIRD_EYELID_CHANNEL,
        (uint16_t)PCA9685_THIRD_PULSE_US(closed ? PCA9685_THIRD_CLOSED_DEG :
                                               PCA9685_BOTH_OPEN_RIGHT_UPPER_DEG),
        &g_pca9685_ch2_pulse_us, &g_pca9685_third_status, 0U);
    if (status != HAL_OK) { return status; }
    return SetManualEyelidPulse(PCA9685_FOURTH_EYELID_CHANNEL,
        (uint16_t)PCA9685_FOURTH_PULSE_US(closed ? PCA9685_FOURTH_CLOSED_DEG :
                                                PCA9685_BOTH_OPEN_RIGHT_LOWER_DEG),
        &g_pca9685_ch3_pulse_us, &g_pca9685_fourth_status, 0U);
}

HAL_StatusTypeDef PCA9685_CloseBothEyes(void)
{
    return SetBothEyesPose(1U);
}

HAL_StatusTypeDef PCA9685_OpenBothEyes(void)
{
    return SetBothEyesPose(0U);
}

HAL_StatusTypeDef PCA9685_AdvanceLeftLowerEyelid(void)
{
    return SetManualEyelidPulse(PCA9685_LEFT_LOWER_EYELID_CHANNEL,
        (uint16_t)PCA9685_LEFT_LOWER_PULSE_US(PCA9685_LEFT_LOWER_FORWARD_DEG),
        &g_pca9685_ch1_pulse_us, &g_pca9685_left_lower_status, 0U);
}

HAL_StatusTypeDef PCA9685_StartBothEyesBlink(void)
{
    HAL_StatusTypeDef status;
    if (!g_pca9685.initialized || g_pca9685_test_state == PCA9685_TEST_ERROR ||
        g_pca9685_blink_state == PCA9685_BLINK_ERROR) {
        return HAL_ERROR;
    }
    if (g_pca9685_blink_state != PCA9685_BLINK_IDLE) {
        return HAL_BUSY;
    }
    blink_restore_upper_us = (uint16_t)g_pca9685_ch0_pulse_us;
    blink_restore_lower_us = (uint16_t)g_pca9685_ch1_pulse_us;
    blink_restore_right_upper_us = (uint16_t)g_pca9685_ch2_pulse_us;
    blink_restore_right_lower_us = (uint16_t)g_pca9685_ch3_pulse_us;
    status = SetEyelidPulse(PCA9685_LEFT_UPPER_EYELID_CHANNEL,
        (uint16_t)PCA9685_LEFT_UPPER_PULSE_US(PCA9685_LEFT_UPPER_CLOSED_DEG),
        &g_pca9685_ch0_pulse_us, &g_pca9685_left_upper_status, 0U);
    if (status != HAL_OK) { return status; }
    status = SetEyelidPulse(PCA9685_LEFT_LOWER_EYELID_CHANNEL,
        (uint16_t)PCA9685_LEFT_LOWER_PULSE_US(PCA9685_LEFT_LOWER_CLOSED_DEG),
        &g_pca9685_ch1_pulse_us, &g_pca9685_left_lower_status, 0U);
    if (status != HAL_OK) { return status; }
    status = SetEyelidPulse(PCA9685_THIRD_EYELID_CHANNEL,
        (uint16_t)PCA9685_THIRD_PULSE_US(PCA9685_THIRD_CLOSED_DEG),
        &g_pca9685_ch2_pulse_us, &g_pca9685_third_status, 0U);
    if (status != HAL_OK) { return status; }
    status = SetEyelidPulse(PCA9685_FOURTH_EYELID_CHANNEL,
        (uint16_t)PCA9685_FOURTH_PULSE_US(PCA9685_FOURTH_CLOSED_DEG),
        &g_pca9685_ch3_pulse_us, &g_pca9685_fourth_status, 0U);
    if (status != HAL_OK) { return status; }
    /* All four targets must succeed before the shared nonblocking dwell. */
    blink_started_ms = HAL_GetTick();
    g_pca9685_blink_status = HAL_OK;
    g_pca9685_blink_state = PCA9685_BLINK_HOLD;
    ++g_pca9685_blink_started;
    return HAL_OK;
}

static void UpdateBothEyesBlink(void)
{
    uint32_t elapsed_ms;
    if (g_pca9685_blink_state != PCA9685_BLINK_HOLD) { return; }
    if (!g_pca9685.initialized) {
        LatchBusError(HAL_ERROR);
        return;
    }
    elapsed_ms = (uint32_t)(HAL_GetTick() - blink_started_ms);
    if (elapsed_ms < PCA9685_BLINK_HOLD_MS) {
        return;
    }
    if (SetEyelidPulse(PCA9685_LEFT_UPPER_EYELID_CHANNEL, blink_restore_upper_us,
        &g_pca9685_ch0_pulse_us, &g_pca9685_left_upper_status, 0U) != HAL_OK) {
        return;
    }
    if (SetEyelidPulse(PCA9685_LEFT_LOWER_EYELID_CHANNEL, blink_restore_lower_us,
        &g_pca9685_ch1_pulse_us, &g_pca9685_left_lower_status, 0U) != HAL_OK) {
        return;
    }
    /* Right-eye mechanics reopened earlier in the camera trial. Keep its
       targets closed a little longer, without blocking UART/other motions.
       Left restores above are cache-deduplicated on subsequent updates;
       explicit manual commands still win during this compensation window. */
    if (elapsed_ms < PCA9685_BLINK_HOLD_MS + PCA9685_BLINK_RIGHT_REOPEN_DELAY_MS) {
        return;
    }
    if (SetEyelidPulse(PCA9685_THIRD_EYELID_CHANNEL, blink_restore_right_upper_us,
        &g_pca9685_ch2_pulse_us, &g_pca9685_third_status, 0U) != HAL_OK) {
        return;
    }
    if (SetEyelidPulse(PCA9685_FOURTH_EYELID_CHANNEL, blink_restore_right_lower_us,
        &g_pca9685_ch3_pulse_us, &g_pca9685_fourth_status, 0U) != HAL_OK) {
        return;
    }
    g_pca9685_blink_state = PCA9685_BLINK_IDLE;
    ++g_pca9685_blink_completed;
}

/* Independent horizontal/vertical target tracks, updated without blocking. */
static HAL_StatusTypeDef WriteGaze(uint8_t axis, uint16_t pulse)
{
    HAL_StatusTypeDef status;
    volatile uint32_t *cache = axis ? &g_pca9685_ch5_pulse_us : &g_pca9685_ch4_pulse_us;
    if (*cache == pulse) { return HAL_OK; }
    status = PCA9685_SetPulseUs(&g_pca9685, axis ? PCA9685_GAZE_VERTICAL_CHANNEL : PCA9685_EYE_CHANNEL, pulse);
    if (status != HAL_OK) { LatchBusError(status); return status; }
    *cache = pulse;
    return HAL_OK;
}

HAL_StatusTypeDef PCA9685_SetGazeTarget(uint8_t axis, uint16_t angle_x10)
{
    uint16_t target, current;
    uint32_t distance;
    GazeTrack *track;
    if (axis > 1U || angle_x10 < (axis ? PCA9685_GAZE_VERTICAL_MIN_X10 : PCA9685_GAZE_HORIZONTAL_MIN_X10) ||
        angle_x10 > (axis ? PCA9685_GAZE_VERTICAL_MAX_X10 : PCA9685_GAZE_HORIZONTAL_MAX_X10) ||
        !g_pca9685.initialized || g_pca9685_test_state == PCA9685_TEST_ERROR ||
        g_pca9685_gaze_state[axis] == PCA9685_GAZE_ERROR) { return HAL_ERROR; }
    if (!axis && g_pca9685_eye_sweep_state != PCA9685_EYE_IDLE) { return HAL_BUSY; }
    current = (uint16_t)(axis ? g_pca9685_ch5_pulse_us : g_pca9685_ch4_pulse_us);
    if (current < 500U || current > 2500U) { return HAL_ERROR; }
    target = (uint16_t)PCA9685_MOUTH_PULSE_US_X10(angle_x10);
    track = &gaze_track[axis];
    if (g_pca9685_gaze_state[axis] == PCA9685_GAZE_MOVING && track->target_us == target) { return HAL_OK; }
    track->from_us = current; track->target_us = target;
    distance = target > current ? target-current : current-target;
    /* Full50-degree horizontal span takes600ms. Smaller moves take>=150ms. */
    track->duration_ms = (distance * 600U + 277U) / 555U;
    if (track->duration_ms < 150U) { track->duration_ms = 150U; }
    /* Retain angular speed across the enlarged70-degree vertical span. */
    if (track->duration_ms > 900U) { track->duration_ms = 900U; }
    track->started_ms = HAL_GetTick(); track->updated_ms = track->started_ms;
    g_pca9685_gaze_state[axis] = PCA9685_GAZE_MOVING;
    return HAL_OK;
}

HAL_StatusTypeDef PCA9685_RestoreGaze(void)
{
    HAL_StatusTypeDef status = PCA9685_SetGazeTarget(0U,PCA9685_GAZE_HORIZONTAL_HOME_X10);
    if (status != HAL_OK) { return status; }
    return PCA9685_SetGazeTarget(1U,PCA9685_GAZE_VERTICAL_HOME_X10);
}

static void UpdateGaze(void)
{
    uint8_t axis;
    for (axis = 0U; axis < 2U; ++axis) {
        uint32_t now, elapsed, progress, weight, offset;
        int32_t delta;
        uint16_t pulse;
        GazeTrack *track = &gaze_track[axis];
        if (g_pca9685_gaze_state[axis] != PCA9685_GAZE_MOVING) { continue; }
        now = HAL_GetTick(); elapsed = (uint32_t)(now-track->started_ms);
        if (elapsed < track->duration_ms && (uint32_t)(now-track->updated_ms) < 20U) { continue; }
        progress = elapsed >= track->duration_ms ? 1000U : elapsed*1000U/track->duration_ms;
        weight = progress*progress*(3000U-2U*progress)/1000000U;
        delta = (int32_t)track->target_us-(int32_t)track->from_us;
        offset = ((uint32_t)(delta<0 ? -delta : delta)*weight+500U)/1000U;
        pulse = (uint16_t)(delta<0 ? track->from_us-offset : track->from_us+offset);
        if (WriteGaze(axis,pulse) != HAL_OK) { return; }
        track->updated_ms = now;
        if (elapsed >= track->duration_ms) { g_pca9685_gaze_state[axis] = PCA9685_GAZE_IDLE; }
    }
}

static HAL_StatusTypeDef WriteEyePulse(uint16_t pulse_us)
{
    HAL_StatusTypeDef status;
    if (g_pca9685_ch4_pulse_us == pulse_us) { return HAL_OK; }
    status = PCA9685_SetPulseUs(&g_pca9685, PCA9685_EYE_CHANNEL, pulse_us);
    if (status != HAL_OK) {
        LatchBusError(status);
        return status;
    }
    g_pca9685_ch4_pulse_us = pulse_us;
    g_pca9685_eye_sweep_status = HAL_OK;
    return HAL_OK;
}

HAL_StatusTypeDef PCA9685_StartEyeSweep(void)
{
    if (!g_pca9685.initialized || g_pca9685_test_state == PCA9685_TEST_ERROR ||
        g_pca9685_eye_sweep_state == PCA9685_EYE_ERROR || g_pca9685_ch4_pulse_us == 0U) {
        return HAL_ERROR;
    }
    if (g_pca9685_eye_sweep_state != PCA9685_EYE_IDLE || g_pca9685_gaze_state[0] != PCA9685_GAZE_IDLE) { return HAL_BUSY; }
    /* The first leg starts from the last successful target, without a jump. */
    eye_approach_start_us = (uint16_t)g_pca9685_ch4_pulse_us;
    eye_phase_started_ms = HAL_GetTick();
    eye_last_update_ms = eye_phase_started_ms;
    g_pca9685_eye_sweep_status = HAL_OK;
    g_pca9685_eye_sweep_state = PCA9685_EYE_APPROACH;
    ++g_pca9685_eye_sweep_started;
    return HAL_OK;
}

static void UpdateEyeSweep(void)
{
    uint32_t state = g_pca9685_eye_sweep_state;
    uint32_t now, elapsed, hold_ms, progress, weight, offset, next_state;
    uint16_t start_us, target_us, pulse_us;
    if (state == PCA9685_EYE_IDLE || state == PCA9685_EYE_ERROR) { return; }
    if (!g_pca9685.initialized) { LatchBusError(HAL_ERROR); return; }
    now = HAL_GetTick();
    elapsed = (uint32_t)(now - eye_phase_started_ms);
    if (state == PCA9685_EYE_LOW_HOLD || state == PCA9685_EYE_HIGH_HOLD) {
        hold_ms = state == PCA9685_EYE_LOW_HOLD ? PCA9685_EYE_LOW_HOLD_MS :
                                                PCA9685_EYE_HIGH_HOLD_MS;
        if (elapsed >= hold_ms) {
            g_pca9685_eye_sweep_state = state == PCA9685_EYE_LOW_HOLD ?
                                       PCA9685_EYE_OUTWARD : PCA9685_EYE_RETURN;
            eye_phase_started_ms = now;
            eye_last_update_ms = now;
        }
        return;
    }
    switch (state) {
    case PCA9685_EYE_APPROACH:
        start_us = eye_approach_start_us;
        target_us = PCA9685_EYE_PULSE_US(PCA9685_EYE_LOW_DEG);
        next_state = PCA9685_EYE_LOW_HOLD;
        break;
    case PCA9685_EYE_OUTWARD:
        start_us = PCA9685_EYE_PULSE_US(PCA9685_EYE_LOW_DEG);
        target_us = PCA9685_EYE_PULSE_US(PCA9685_EYE_HIGH_DEG);
        next_state = PCA9685_EYE_HIGH_HOLD;
        break;
    case PCA9685_EYE_RETURN:
        start_us = PCA9685_EYE_PULSE_US(PCA9685_EYE_HIGH_DEG);
        target_us = PCA9685_EYE_PULSE_US(PCA9685_EYE_LOW_DEG);
        next_state = PCA9685_EYE_CENTER;
        break;
    case PCA9685_EYE_CENTER:
        start_us = PCA9685_EYE_PULSE_US(PCA9685_EYE_LOW_DEG);
        target_us = PCA9685_EYE_PULSE_US(PCA9685_EYE_INITIAL_DEG);
        next_state = PCA9685_EYE_IDLE;
        break;
    default:
        LatchBusError(HAL_ERROR);
        return;
    }
    if (elapsed >= PCA9685_EYE_MOVE_MS) {
        if (WriteEyePulse(target_us) != HAL_OK) { return; }
        g_pca9685_eye_sweep_state = next_state;
        /* Preserve complete endpoint holds even when I2C/service is slow. */
        eye_phase_started_ms = HAL_GetTick();
        eye_last_update_ms = eye_phase_started_ms;
        if (next_state == PCA9685_EYE_IDLE) { ++g_pca9685_eye_sweep_completed; }
    } else if ((uint32_t)(now - eye_last_update_ms) >= PCA9685_EYE_UPDATE_MS) {
        /* Fixed-point smoothstep, matching the 1pwm eyeball profile. */
        progress = elapsed * 1000U / PCA9685_EYE_MOVE_MS;
        weight = progress * progress * (3000U - 2U * progress) / 1000000U;
        if (target_us >= start_us) {
            offset = ((uint32_t)(target_us - start_us) * weight + 500U) / 1000U;
            pulse_us = (uint16_t)(start_us + offset);
        } else {
            offset = ((uint32_t)(start_us - target_us) * weight + 500U) / 1000U;
            pulse_us = (uint16_t)(start_us - offset);
        }
        (void)WriteEyePulse(pulse_us);
        eye_last_update_ms = HAL_GetTick();
    }
}

static HAL_StatusTypeDef WriteMouthPulse(uint16_t pulse_us)
{
    HAL_StatusTypeDef status;
    if (!g_pca9685.initialized || g_pca9685_test_state == PCA9685_TEST_ERROR ||
        g_pca9685_mouth_state == PCA9685_MOUTH_ERROR) { return HAL_ERROR; }
    if (g_pca9685_ch6_pulse_us == pulse_us) { return HAL_OK; }
    status = PCA9685_SetPulseUs(&g_pca9685, PCA9685_MOUTH_CHANNEL, pulse_us);
    if (status != HAL_OK) {
        LatchBusError(status);
        return status;
    }
    g_pca9685_ch6_pulse_us = pulse_us;
    g_pca9685_mouth_status = HAL_OK;
    return HAL_OK;
}

static HAL_StatusTypeDef SetManualMouth(uint16_t pulse_us)
{
    if (SpeechActive() || YawnActive() || SurpriseActive() || LaughActive() || WinkActive()) { return HAL_BUSY; }
    HAL_StatusTypeDef status = WriteMouthPulse(pulse_us);
    if (status == HAL_OK) {
        /* Even a repeated endpoint command overrides the remaining cycles. */
        g_pca9685_jaw_slider_state = PCA9685_JAW_SLIDER_IDLE;
        g_pca9685_mouth_state = PCA9685_MOUTH_IDLE;
        g_pca9685_mouth_cycles_remaining = 0U;
    }
    return status;
}

HAL_StatusTypeDef PCA9685_CloseMouth(void)
{
    return SetManualMouth(PCA9685_MOUTH_CLOSED_US);
}

HAL_StatusTypeDef PCA9685_OpenMouth(void)
{
    return SetManualMouth(PCA9685_MOUTH_OPEN_US);
}

static void StartMouthPhase(uint32_t state)
{
    g_pca9685_mouth_state = state;
    mouth_start_us = (uint16_t)g_pca9685_ch6_pulse_us;
    mouth_phase_started_ms = HAL_GetTick();
    mouth_last_update_ms = mouth_phase_started_ms;
}

HAL_StatusTypeDef PCA9685_StartMouthCycles(void)
{
    if (SpeechActive() || YawnActive() || SurpriseActive() || LaughActive() || WinkActive()) { return HAL_BUSY; }
    if (!g_pca9685.initialized || g_pca9685_test_state == PCA9685_TEST_ERROR ||
        g_pca9685_mouth_state == PCA9685_MOUTH_ERROR || g_pca9685_ch6_pulse_us == 0U) {
        return HAL_ERROR;
    }
    if (g_pca9685_mouth_state != PCA9685_MOUTH_IDLE) { return HAL_BUSY; }
    g_pca9685_jaw_slider_state = PCA9685_JAW_SLIDER_IDLE;
    g_pca9685_mouth_status = HAL_OK;
    g_pca9685_mouth_cycles_remaining = PCA9685_MOUTH_CYCLE_COUNT;
    /* Close first when already open, so command 8 always has three full cycles. */
    StartMouthPhase(g_pca9685_ch6_pulse_us == PCA9685_MOUTH_CLOSED_US ?
                    PCA9685_MOUTH_OPENING : PCA9685_MOUTH_PREPARE);
    ++g_pca9685_mouth_started;
    return HAL_OK;
}

HAL_StatusTypeDef PCA9685_SetJawTarget(uint16_t degrees_x10)
{
    if (SpeechActive() || YawnActive() || SurpriseActive() || LaughActive() || WinkActive()) { return HAL_BUSY; }
    uint16_t target;
    uint32_t distance;
    if (degrees_x10 < PCA9685_JAW_MIN_DEG_X10 || degrees_x10 > PCA9685_JAW_MAX_DEG_X10 ||
        !g_pca9685.initialized || g_pca9685_test_state == PCA9685_TEST_ERROR ||
        g_pca9685_jaw_slider_state == PCA9685_JAW_SLIDER_ERROR ||
        g_pca9685_mouth_state == PCA9685_MOUTH_ERROR ||
        g_pca9685_ch6_pulse_us < 500U || g_pca9685_ch6_pulse_us > 2500U) { return HAL_ERROR; }
    if (g_pca9685_mouth_state != PCA9685_MOUTH_IDLE) { return HAL_BUSY; }
    target = (uint16_t)PCA9685_MOUTH_PULSE_US_X10(degrees_x10);
    if (g_pca9685_jaw_slider_state == PCA9685_JAW_SLIDER_MOVING && target == jaw_target_us) { return HAL_OK; }
    jaw_from_us = (uint16_t)g_pca9685_ch6_pulse_us;
    jaw_target_us = target;
    distance = target > jaw_from_us ? target - jaw_from_us : jaw_from_us - target;
    /* Keep the original angular speed when the allowed opening increases. */
    jaw_move_ms = (distance * 600U + 126U) / 253U;
    if (jaw_move_ms < 150U) { jaw_move_ms = 150U; }
    if (jaw_move_ms > 3000U) { jaw_move_ms = 3000U; }
    jaw_started_ms = HAL_GetTick(); jaw_last_update_ms = jaw_started_ms;
    g_pca9685_jaw_slider_state = PCA9685_JAW_SLIDER_MOVING;
    return HAL_OK;
}

static void UpdateJawSlider(void)
{
    uint32_t now, elapsed, progress, weight, offset;
    int32_t delta;
    uint16_t pulse;
    if (g_pca9685_jaw_slider_state != PCA9685_JAW_SLIDER_MOVING) { return; }
    now = HAL_GetTick(); elapsed = (uint32_t)(now - jaw_started_ms);
    if (elapsed < jaw_move_ms && (uint32_t)(now - jaw_last_update_ms) < 20U) { return; }
    progress = elapsed >= jaw_move_ms ? 1000U : elapsed * 1000U / jaw_move_ms;
    weight = progress * progress * (3000U - 2U * progress) / 1000000U;
    delta = (int32_t)jaw_target_us - (int32_t)jaw_from_us;
    offset = ((uint32_t)(delta < 0 ? -delta : delta) * weight + 500U) / 1000U;
    pulse = (uint16_t)(delta < 0 ? jaw_from_us - offset : jaw_from_us + offset);
    if (WriteMouthPulse(pulse) != HAL_OK) { return; }
    jaw_last_update_ms = now;
    if (elapsed >= jaw_move_ms) {
        g_pca9685_jaw_slider_state = PCA9685_JAW_SLIDER_IDLE;
        ++g_pca9685_jaw_slider_completed;
    }
}

static void UpdateMouthCycles(void)
{
    uint32_t state = g_pca9685_mouth_state;
    uint32_t now, elapsed, progress, weight, offset, next_state;
    uint16_t target_us, pulse_us;
    if (state == PCA9685_MOUTH_IDLE || state == PCA9685_MOUTH_ERROR) { return; }
    if (!g_pca9685.initialized) { LatchBusError(HAL_ERROR); return; }
    now = HAL_GetTick();
    elapsed = (uint32_t)(now - mouth_phase_started_ms);
    if (state == PCA9685_MOUTH_OPEN_HOLD || state == PCA9685_MOUTH_CLOSED_HOLD ||
        state == PCA9685_MOUTH_PREPARE_HOLD) {
        if (elapsed < PCA9685_MOUTH_HOLD_MS) { return; }
        if (state == PCA9685_MOUTH_CLOSED_HOLD) {
            --g_pca9685_mouth_cycles_remaining;
            if (g_pca9685_mouth_cycles_remaining == 0U) {
                g_pca9685_mouth_state = PCA9685_MOUTH_IDLE;
                ++g_pca9685_mouth_completed;
                return;
            }
        }
        StartMouthPhase(state == PCA9685_MOUTH_OPEN_HOLD ? PCA9685_MOUTH_CLOSING :
                                                          PCA9685_MOUTH_OPENING);
        return;
    }
    if (state == PCA9685_MOUTH_OPENING) {
        target_us = PCA9685_MOUTH_OPEN_US;
        next_state = PCA9685_MOUTH_OPEN_HOLD;
    } else if (state == PCA9685_MOUTH_CLOSING || state == PCA9685_MOUTH_PREPARE) {
        target_us = PCA9685_MOUTH_CLOSED_US;
        next_state = state == PCA9685_MOUTH_CLOSING ? PCA9685_MOUTH_CLOSED_HOLD :
                                                    PCA9685_MOUTH_PREPARE_HOLD;
    } else {
        LatchBusError(HAL_ERROR);
        return;
    }
    if (elapsed >= PCA9685_MOUTH_MOVE_MS) {
        if (WriteMouthPulse(target_us) != HAL_OK) { return; }
        g_pca9685_mouth_state = next_state;
        mouth_phase_started_ms = HAL_GetTick();
        mouth_last_update_ms = mouth_phase_started_ms;
    } else if ((uint32_t)(now - mouth_last_update_ms) >= PCA9685_MOUTH_UPDATE_MS) {
        progress = elapsed * 1000U / PCA9685_MOUTH_MOVE_MS;
        weight = progress * progress * (3000U - 2U * progress) / 1000000U;
        if (target_us >= mouth_start_us) {
            offset = ((uint32_t)(target_us - mouth_start_us) * weight + 500U) / 1000U;
            pulse_us = (uint16_t)(mouth_start_us + offset);
        } else {
            offset = ((uint32_t)(mouth_start_us - target_us) * weight + 500U) / 1000U;
            pulse_us = (uint16_t)(mouth_start_us - offset);
        }
        (void)WriteMouthPulse(pulse_us);
        mouth_last_update_ms = HAL_GetTick();
    }
}

static void LatchExtraError(HAL_StatusTypeDef cause)
{
    if (smile_linked) { g_pca9685_cheek_state = PCA9685_CHEEK_ERROR; smile_linked = 0U; }
    g_pca9685_speech_state = PCA9685_SPEECH_ERROR;
    g_pca9685_yawn_state = PCA9685_YAWN_ERROR;
    g_pca9685_surprise_state = PCA9685_SURPRISE_ERROR;
    g_pca9685_laugh_state = PCA9685_LAUGH_ERROR;
    g_pca9685_wink_state = PCA9685_WINK_ERROR;
    uint32_t i;
    g_pca9685_extra_state = PCA9685_EXTRA_ERROR;
    g_pca9685_corner_state = PCA9685_CORNER_ERROR;
    g_pca9685_extra_status = (uint32_t)cause;
    /* Shut down only the extension. A missing 0x41 board must not disable 0x40. */
    g_pca9685_extra_shutdown_status = (uint32_t)PCA9685_AllOff(&extra_pca9685);
    if (g_pca9685_extra_shutdown_status == HAL_OK) {
        for (i = 0U; i < PCA9685_EXTRA_INITIAL_CHANNELS; ++i) {
            *extra_pulse_caches[i] = 0U;
        }
        for (i = 0U; i < PCA9685_CORNER_CHANNELS; ++i) {
            *corner_pulse_caches[i] = 0U;
        }
        for (i = 0U; i < PCA9685_LOWER_LIP_CHANNELS; ++i) {
            *lower_lip_pulse_caches[i] = 0U;
        }
    }
    extra_pca9685.initialized = 0U;
    extra_pca9685.last_status = cause;
}

static HAL_StatusTypeDef InitExtraBoard(void)
{
    HAL_StatusTypeDef status;
    uint32_t i;
    g_pca9685_extra_state = PCA9685_EXTRA_IDLE;
    g_pca9685_corner_state = PCA9685_CORNER_IDLE;
    g_pca9685_extra_status = HAL_OK;
    g_pca9685_extra_shutdown_status = HAL_OK;
    extra_phase_started_ms = 0U;
    extra_last_update_ms = 0U;
    status = PCA9685_Init(&extra_pca9685, &s_i2c1, PCA9685_EXTRA_ADDRESS,
                         PCA9685_BOARD_OSC_HZ, PCA9685_BOARD_FREQUENCY_HZ);
    if (status != HAL_OK) { LatchExtraError(status); return status; }
    /* Init has disabled all outputs. CH0/1/2 start at85/95/90 degrees, CH4/5 at0,
       CH6/7 at180, and CH8/9/10 at95/175/5. Keep these targets enabled. */
    for (i = 0U; i < PCA9685_LOWER_LIP_CHANNELS; ++i) {
        *lower_lip_pulse_caches[i] = 0U;
    }
    for (i = 0U; i < PCA9685_CORNER_CHANNELS; ++i) {
        *corner_pulse_caches[i] = 0U;
    }
    for (i = 0U; i < PCA9685_EXTRA_INITIAL_CHANNELS; ++i) {
        *extra_pulse_caches[i] = 0U;
    }
    for (i = 0U; i < PCA9685_EXTRA_INITIAL_CHANNELS; ++i) {
        status = PCA9685_SetPulseUs(&extra_pca9685, (uint8_t)i,
                                   extra_home_us[i]);
        if (status != HAL_OK) { LatchExtraError(status); return status; }
        *extra_pulse_caches[i] = extra_home_us[i];
    }
    for (i = 0U; i < PCA9685_CORNER_CHANNELS; ++i) {
        status = PCA9685_SetPulseUs(&extra_pca9685, corner_channels[i], corner_home_us[i]);
        if (status != HAL_OK) { LatchExtraError(status); return status; }
        *corner_pulse_caches[i] = corner_home_us[i];
    }
    for (i = 0U; i < PCA9685_LOWER_LIP_CHANNELS; ++i) {
        status = PCA9685_SetPulseUs(&extra_pca9685, lower_lip_channels[i],
                                   i == 0U ? PCA9685_PWM25_INITIAL_US : lower_lip_home_us[i]);
        if (status != HAL_OK) { LatchExtraError(status); return status; }
        *lower_lip_pulse_caches[i] = i == 0U ? PCA9685_PWM25_INITIAL_US : lower_lip_home_us[i];
    }
    return HAL_OK;
}

static HAL_StatusTypeDef SetTeethPose(uint8_t active)
{
    if (SpeechActive() || YawnActive() || SurpriseActive() || LaughActive() || WinkActive()) { return HAL_BUSY; }
    static const uint16_t active_us[PCA9685_EXTRA_INITIAL_CHANNELS] = {
        PCA9685_EXTRA_PULSE_US_X10(PCA9685_TEETH_PWM17_DEG_X10),
        PCA9685_EXTRA_PULSE_US_X10(PCA9685_TEETH_PWM18_DEG_X10),
        PCA9685_EXTRA_PULSE_US_X10(PCA9685_TEETH_PWM19_DEG_X10)
    };
    uint32_t i;
    HAL_StatusTypeDef status;
    if (!g_pca9685.initialized || !extra_pca9685.initialized ||
        g_pca9685_test_state == PCA9685_TEST_ERROR ||
        g_pca9685_extra_state == PCA9685_EXTRA_ERROR) { return HAL_ERROR; }
    /* Explicit poses override a running PWM17 test, even if no write is needed.
       Do not report completion of the cancelled test or restore its old target. */
    g_pca9685_extra_state = PCA9685_EXTRA_IDLE;
    extra_phase_started_ms = 0U;
    extra_last_update_ms = 0U;
    for (i = 0U; i < PCA9685_EXTRA_INITIAL_CHANNELS; ++i) {
        uint16_t target = active ? active_us[i] : extra_home_us[i];
        if (*extra_pulse_caches[i] == target) { continue; }
        status = PCA9685_SetPulseUs(&extra_pca9685, (uint8_t)i, target);
        if (status != HAL_OK) { LatchExtraError(status); return status; }
        *extra_pulse_caches[i] = target;
    }
    g_pca9685_extra_status = HAL_OK;
    return HAL_OK;
}

HAL_StatusTypeDef PCA9685_BareTeeth(void) { return SetTeethPose(1U); }
HAL_StatusTypeDef PCA9685_RestoreTeeth(void) { return SetTeethPose(0U); }

static HAL_StatusTypeDef SetMouthCornerPose(uint8_t active)
{
    static const uint16_t active_us[PCA9685_CORNER_CHANNELS] = {
        PCA9685_EXTRA_PULSE_US(PCA9685_CORNER_PWM21_DEG),
        PCA9685_EXTRA_PULSE_US(PCA9685_CORNER_PWM22_DEG),
        PCA9685_EXTRA_PULSE_US(PCA9685_CORNER_PWM23_DEG),
        PCA9685_EXTRA_PULSE_US(PCA9685_CORNER_PWM24_DEG)
    };
    uint32_t i;
    HAL_StatusTypeDef status;
    if (!g_pca9685.initialized || !extra_pca9685.initialized ||
        g_pca9685_test_state == PCA9685_TEST_ERROR ||
        g_pca9685_extra_state == PCA9685_EXTRA_ERROR) { return HAL_ERROR; }
    g_pca9685_corner_state = PCA9685_CORNER_IDLE;
    /* Independent of the PWM17 sweep and jaw/teeth actions. Do not change
       their timers or state; repeated targets remain enabled without writes. */
    for (i = 0U; i < PCA9685_CORNER_CHANNELS; ++i) {
        uint16_t target = active ? active_us[i] : corner_home_us[i];
        if (*corner_pulse_caches[i] == target) { continue; }
        status = PCA9685_SetPulseUs(&extra_pca9685, corner_channels[i], target);
        if (status != HAL_OK) { LatchExtraError(status); return status; }
        *corner_pulse_caches[i] = target;
    }
    g_pca9685_extra_status = HAL_OK;
    return HAL_OK;
}

HAL_StatusTypeDef PCA9685_RetractMouthCorners(void) { return SetMouthCornerPose(1U); }
HAL_StatusTypeDef PCA9685_RestoreMouthCorners(void) { return SetMouthCornerPose(0U); }

static HAL_StatusTypeDef SetMouthCornerTarget(uint16_t amplitude, uint8_t lifting)
{
    uint32_t i, distance = 0U;
    uint16_t degrees_x10[4], targets[4];
    uint8_t same = 1U;
    if (amplitude > (lifting ? PCA9685_CORNER_MAX_LIFT_DEG : PCA9685_CORNER_MAX_PULL_DEG) * 10U || !g_pca9685.initialized ||
        !extra_pca9685.initialized || g_pca9685_test_state == PCA9685_TEST_ERROR ||
        g_pca9685_extra_state == PCA9685_EXTRA_ERROR || g_pca9685_corner_state == PCA9685_CORNER_ERROR) { return HAL_ERROR; }
    degrees_x10[0] = lifting ? amplitude : (uint16_t)((amplitude * 4U + 5U) / 10U);
    degrees_x10[1] = lifting ? (uint16_t)((amplitude * 4U + 5U) / 10U) : amplitude;
    degrees_x10[2] = 1800U - degrees_x10[0];
    degrees_x10[3] = 1800U - degrees_x10[1];
    for (i = 0U; i < 4U; ++i) {
        uint32_t current = *corner_pulse_caches[i];
        uint32_t delta;
        if (current < 500U || current > 2500U) { return HAL_ERROR; }
        targets[i] = (uint16_t)PCA9685_EXTRA_PULSE_US_X10(degrees_x10[i]);
        if (targets[i] != corner_target_us[i]) { same = 0U; }
        delta = targets[i] > current ? targets[i] - current : current - targets[i];
        if (delta > distance) { distance = delta; }
    }
    if (g_pca9685_corner_state == PCA9685_CORNER_MOVING && same) { return HAL_OK; }
    for (i = 0U; i < 4U; ++i) {
        corner_from_us[i] = (uint16_t)*corner_pulse_caches[i];
        corner_target_us[i] = targets[i];
    }
    corner_move_ms = (distance * 600U + 278U) / 556U;
    if (corner_move_ms < 150U) { corner_move_ms = 150U; }
    if (corner_move_ms > 600U) { corner_move_ms = 600U; }
    corner_started_ms = HAL_GetTick();
    corner_last_update_ms = corner_started_ms;
    g_pca9685_corner_state = PCA9685_CORNER_MOVING;
    return HAL_OK;
}

HAL_StatusTypeDef PCA9685_SetMouthPullTarget(uint16_t pull_deg) { return pull_deg <= 50U ? SetMouthCornerTarget((uint16_t)(pull_deg * 10U), 0U) : HAL_ERROR; }
HAL_StatusTypeDef PCA9685_SetMouthLiftTarget(uint16_t lift_deg) { return lift_deg <= 50U ? SetMouthCornerTarget((uint16_t)(lift_deg * 10U), 1U) : HAL_ERROR; }

HAL_StatusTypeDef PCA9685_SetMouthPullTargetX10(uint16_t value) { return SetMouthCornerTarget(value, 0U); }
HAL_StatusTypeDef PCA9685_SetMouthLiftTargetX10(uint16_t value) { return SetMouthCornerTarget(value, 1U); }

/* Smile combines mirrored cheeks and mouth-corner lift. Targets are percentages
   of a camera-reviewed pose. Both tracks start together and finish in800ms. */
HAL_StatusTypeDef PCA9685_SetSmileTarget(uint16_t amount_x10)
{
    uint32_t i;
    uint16_t cheek, lift;
    HAL_StatusTypeDef status;
    if (amount_x10 > 1000U || !g_pca9685.initialized || !extra_pca9685.initialized ||
        g_pca9685_test_state == PCA9685_TEST_ERROR || g_pca9685_extra_state == PCA9685_EXTRA_ERROR ||
        g_pca9685_cheek_state == PCA9685_CHEEK_ERROR || g_pca9685_corner_state == PCA9685_CORNER_ERROR ||
        g_pca9685_ch12_pulse_us < 500U || g_pca9685_ch12_pulse_us > 2500U ||
        g_pca9685_ch14_pulse_us < 500U || g_pca9685_ch14_pulse_us > 2500U) { return HAL_ERROR; }
    if (g_pca9685_cheek_state == PCA9685_CHEEK_MOVING && g_pca9685_cheek_command != 30U) { return HAL_BUSY; }
    for (i = 0U; i < 4U; ++i) {
        if (*corner_pulse_caches[i] < 500U || *corner_pulse_caches[i] > 2500U) { return HAL_ERROR; }
    }
    cheek = (uint16_t)((PCA9685_SMILE_CHEEK_MAX_X10 * amount_x10 + 500U) / 1000U);
    lift = (uint16_t)((PCA9685_SMILE_LIFT_MAX_X10 * amount_x10 + 500U) / 1000U);
    if (g_pca9685_cheek_state == PCA9685_CHEEK_MOVING && g_pca9685_corner_state == PCA9685_CORNER_MOVING &&
        cheek_target_us[0] == PCA9685_EXTRA_PULSE_US_X10(cheek) &&
        corner_target_us[0] == PCA9685_EXTRA_PULSE_US_X10(lift)) { return HAL_OK; }
    /* All conditions are validated before either no-write target setter runs. */
    status = PCA9685_SetCheekTargetX10(cheek);
    if (status != HAL_OK) { return status; }
    status = PCA9685_SetMouthLiftTargetX10(lift);
    if (status != HAL_OK) { g_pca9685_cheek_state = PCA9685_CHEEK_IDLE; return status; }
    cheek_move_ms = corner_move_ms = 800U;
    smile_linked = 1U;
    cheek_started_ms = corner_started_ms = HAL_GetTick();
    cheek_last_update_ms = corner_last_update_ms = cheek_started_ms;
    return HAL_OK;
}

static void UpdateMouthPull(void)
{
    uint32_t now, elapsed, progress, weight, i;
    if (g_pca9685_corner_state != PCA9685_CORNER_MOVING) { return; }
    now = HAL_GetTick(); elapsed = (uint32_t)(now - corner_started_ms);
    if (elapsed < corner_move_ms && (uint32_t)(now - corner_last_update_ms) < 20U) { return; }
    progress = elapsed >= corner_move_ms ? 1000U : elapsed * 1000U / corner_move_ms;
    weight = progress * progress * (3000U - 2U * progress) / 1000000U;
    for (i = 0U; i < 4U; ++i) {
        int32_t delta = (int32_t)corner_target_us[i] - (int32_t)corner_from_us[i];
        uint32_t offset = ((uint32_t)(delta < 0 ? -delta : delta) * weight + 500U) / 1000U;
        uint16_t pulse = (uint16_t)(delta < 0 ? corner_from_us[i] - offset : corner_from_us[i] + offset);
        HAL_StatusTypeDef status;
        if (*corner_pulse_caches[i] == pulse) { continue; }
        status = PCA9685_SetPulseUs(&extra_pca9685, corner_channels[i], pulse);
        if (status != HAL_OK) { LatchExtraError(status); return; }
        *corner_pulse_caches[i] = pulse;
    }
    corner_last_update_ms = now;
    if (elapsed >= corner_move_ms) {
        g_pca9685_corner_state = PCA9685_CORNER_IDLE;
        ++g_pca9685_corner_completed;
    }
}

static HAL_StatusTypeDef SetLowerLipPose(uint8_t active)
{
    if (SpeechActive() || YawnActive() || SurpriseActive() || LaughActive() || WinkActive()) { return HAL_BUSY; }
    static const uint16_t active_us[PCA9685_LOWER_LIP_CHANNELS] = {
        PCA9685_EXTRA_PULSE_US(PCA9685_LOWER_LIP_PWM25_DEG),
        PCA9685_EXTRA_PULSE_US(PCA9685_LOWER_LIP_PWM26_DEG),
        PCA9685_EXTRA_PULSE_US(PCA9685_LOWER_LIP_PWM27_DEG)
    };
    uint32_t i;
    HAL_StatusTypeDef status;
    if (!g_pca9685.initialized || !extra_pca9685.initialized ||
        g_pca9685_test_state == PCA9685_TEST_ERROR ||
        g_pca9685_extra_state == PCA9685_EXTRA_ERROR) { return HAL_ERROR; }
    /* Hold absolute targets independently of mouth corners, teeth and PWM17. */
    for (i = 0U; i < PCA9685_LOWER_LIP_CHANNELS; ++i) {
        uint16_t target = active ? active_us[i] : lower_lip_home_us[i];
        if (*lower_lip_pulse_caches[i] == target) { continue; }
        status = PCA9685_SetPulseUs(&extra_pca9685, lower_lip_channels[i], target);
        if (status != HAL_OK) { LatchExtraError(status); return status; }
        *lower_lip_pulse_caches[i] = target;
    }
    g_pca9685_extra_status = HAL_OK;
    return HAL_OK;
}

HAL_StatusTypeDef PCA9685_LowerLipDown(void) { return SetLowerLipPose(1U); }
HAL_StatusTypeDef PCA9685_RestoreLowerLip(void) { return SetLowerLipPose(0U); }

static HAL_StatusTypeDef WritePWM17Pulse(uint16_t pulse_us)
{
    HAL_StatusTypeDef status;
    if (!extra_pca9685.initialized || g_pca9685_extra_state == PCA9685_EXTRA_ERROR) {
        return HAL_ERROR;
    }
    if (g_pca9685_pwm17_pulse_us == pulse_us) { return HAL_OK; }
    status = PCA9685_SetPulseUs(&extra_pca9685, PCA9685_EXTRA_CHANNEL, pulse_us);
    if (status != HAL_OK) { LatchExtraError(status); return status; }
    g_pca9685_pwm17_pulse_us = pulse_us;
    return HAL_OK;
}

HAL_StatusTypeDef PCA9685_StartPWM17Test(void)
{
    if (SpeechActive() || YawnActive() || SurpriseActive() || LaughActive() || WinkActive()) { return HAL_BUSY; }
    HAL_StatusTypeDef status;
    if (!g_pca9685.initialized || !extra_pca9685.initialized ||
        g_pca9685_test_state == PCA9685_TEST_ERROR ||
        g_pca9685_extra_state == PCA9685_EXTRA_ERROR) { return HAL_ERROR; }
    if (g_pca9685_extra_state != PCA9685_EXTRA_IDLE) { return HAL_BUSY; }
    status = WritePWM17Pulse(PCA9685_EXTRA_MIN_US);
    if (status != HAL_OK) { return status; }
    extra_phase_started_ms = HAL_GetTick();
    extra_last_update_ms = extra_phase_started_ms;
    g_pca9685_extra_status = HAL_OK;
    g_pca9685_extra_state = PCA9685_EXTRA_SETTLE;
    ++g_pca9685_extra_started;
    return HAL_OK;
}

static void UpdatePWM17Test(void)
{
    uint32_t state = g_pca9685_extra_state;
    uint32_t now, elapsed, hold_ms, progress, weight, offset;
    uint16_t pulse_us;
    if (state == PCA9685_EXTRA_IDLE || state == PCA9685_EXTRA_ERROR) { return; }
    if (!g_pca9685.initialized || !extra_pca9685.initialized) {
        LatchExtraError(HAL_ERROR); return;
    }
    now = HAL_GetTick();
    elapsed = (uint32_t)(now - extra_phase_started_ms);
    if (state == PCA9685_EXTRA_SETTLE || state == PCA9685_EXTRA_HIGH_HOLD) {
        hold_ms = state == PCA9685_EXTRA_SETTLE ? PCA9685_EXTRA_SETTLE_MS : PCA9685_EXTRA_HOLD_MS;
        if (elapsed >= hold_ms) {
            g_pca9685_extra_state = state == PCA9685_EXTRA_SETTLE ?
                                   PCA9685_EXTRA_OUTWARD : PCA9685_EXTRA_RETURN;
            extra_phase_started_ms = now;
            extra_last_update_ms = now;
        }
        return;
    }
    if (state != PCA9685_EXTRA_OUTWARD && state != PCA9685_EXTRA_RETURN) {
        LatchExtraError(HAL_ERROR); return;
    }
    if (elapsed >= PCA9685_EXTRA_MOVE_MS) {
        pulse_us = state == PCA9685_EXTRA_OUTWARD ? PCA9685_EXTRA_MAX_US : PCA9685_EXTRA_MIN_US;
        if (WritePWM17Pulse(pulse_us) != HAL_OK) { return; }
        g_pca9685_extra_state = state == PCA9685_EXTRA_OUTWARD ?
                               PCA9685_EXTRA_HIGH_HOLD : PCA9685_EXTRA_IDLE;
        extra_phase_started_ms = HAL_GetTick();
        extra_last_update_ms = extra_phase_started_ms;
        if (g_pca9685_extra_state == PCA9685_EXTRA_IDLE) { ++g_pca9685_extra_completed; }
    } else if ((uint32_t)(now - extra_last_update_ms) >= PCA9685_EXTRA_UPDATE_MS) {
        progress = elapsed * 1000U / PCA9685_EXTRA_MOVE_MS;
        weight = progress * progress * (3000U - 2U * progress) / 1000000U;
        offset = ((PCA9685_EXTRA_MAX_US - PCA9685_EXTRA_MIN_US) * weight + 500U) / 1000U;
        pulse_us = state == PCA9685_EXTRA_OUTWARD ? (uint16_t)(PCA9685_EXTRA_MIN_US + offset) :
                                                  (uint16_t)(PCA9685_EXTRA_MAX_US - offset);
        (void)WritePWM17Pulse(pulse_us);
        extra_last_update_ms = HAL_GetTick();
    }
}

/* Autonomous20-second speech gesture. No UART streaming is needed. */
typedef struct { uint16_t ms, jaw, upper, lower; } SpeechCue;
static const SpeechCue speech_cues[] = {
    /* 2.5-second phrase; upper lip enlarged to10deg, other cues retained. */
    {240U,240U,33U,40U}, {300U,420U,100U,24U},
    {200U,180U,0U,0U}, {240U,340U,33U,80U},
    {200U,260U,83U,36U}, {260U,180U,0U,0U},
    {280U,380U,67U,70U}, {180U,220U,17U,30U},
    {400U,180U,0U,0U}, {200U,180U,0U,0U}
};
static volatile uint32_t * const speech_caches[7] = {
    &g_pca9685_ch6_pulse_us, &g_pca9685_pwm17_pulse_us,
    &g_pca9685_pwm18_pulse_us, &g_pca9685_pwm19_pulse_us,
    &g_pca9685_pwm25_pulse_us, &g_pca9685_pwm26_pulse_us, &g_pca9685_pwm27_pulse_us
};
static const uint8_t speech_channels[7] = {6U,0U,1U,2U,8U,9U,10U};
static uint16_t speech_from_us[7];
static uint32_t speech_started_ms, speech_last_update_ms;

static uint16_t SpeechBlend(uint16_t from, uint16_t to, uint32_t elapsed, uint32_t duration)
{
    uint32_t progress = elapsed >= duration ? 1000U : elapsed * 1000U / duration;
    uint32_t weight = progress * progress * (3000U - 2U * progress) / 1000000U;
    int32_t delta = (int32_t)to - (int32_t)from;
    uint32_t offset = ((uint32_t)(delta < 0 ? -delta : delta) * weight + 500U) / 1000U;
    return (uint16_t)(delta < 0 ? from - offset : from + offset);
}

static void SpeechPose(uint16_t jaw, uint16_t upper, uint16_t lower, uint16_t out[7])
{
    out[0] = (uint16_t)PCA9685_MOUTH_PULSE_US_X10(jaw);
    out[1] = (uint16_t)PCA9685_EXTRA_PULSE_US_X10(PCA9685_PWM17_INITIAL_DEG * 10U + upper);
    out[2] = (uint16_t)PCA9685_EXTRA_PULSE_US_X10(PCA9685_PWM18_INITIAL_DEG * 10U - upper);
    out[3] = (uint16_t)PCA9685_EXTRA_PULSE_US_X10(PCA9685_PWM19_INITIAL_DEG * 10U - upper * 2U / 3U);
    out[4] = (uint16_t)PCA9685_EXTRA_PULSE_US_X10(PCA9685_PWM25_HOME_DEG * 10U + lower);
    out[5] = (uint16_t)PCA9685_EXTRA_PULSE_US_X10(PCA9685_PWM26_INITIAL_DEG * 10U - lower);
    out[6] = (uint16_t)PCA9685_EXTRA_PULSE_US_X10(PCA9685_PWM27_INITIAL_DEG * 10U + lower);
}

static void SpeechPattern(uint32_t elapsed, uint16_t out[7])
{
    uint32_t i, period = 0U;
    uint16_t from[7], to[7];
    const SpeechCue *cue, *previous;
    for (i = 0U; i < sizeof(speech_cues) / sizeof(speech_cues[0]); ++i) { period += speech_cues[i].ms; }
    elapsed %= period;
    for (i = 0U; elapsed >= speech_cues[i].ms; ++i) { elapsed -= speech_cues[i].ms; }
    cue = &speech_cues[i];
    previous = &speech_cues[i ? i - 1U : sizeof(speech_cues) / sizeof(speech_cues[0]) - 1U];
    SpeechPose(previous->jaw, previous->upper, previous->lower, from);
    SpeechPose(cue->jaw, cue->upper, cue->lower, to);
    for (i = 0U; i < 7U; ++i) { out[i] = SpeechBlend(from[i], to[i], elapsed, cue->ms); }
}

static HAL_StatusTypeDef SpeechReady(void)
{
    if (YawnActive() || SurpriseActive() || LaughActive() || WinkActive()) { return HAL_BUSY; }
    uint32_t i;
    if (!g_pca9685.initialized || !extra_pca9685.initialized ||
        g_pca9685_test_state == PCA9685_TEST_ERROR || g_pca9685_extra_state == PCA9685_EXTRA_ERROR ||
        g_pca9685_speech_state == PCA9685_SPEECH_ERROR) { return HAL_ERROR; }
    if (g_pca9685_mouth_state != PCA9685_MOUTH_IDLE ||
        g_pca9685_jaw_slider_state != PCA9685_JAW_SLIDER_IDLE ||
        g_pca9685_extra_state != PCA9685_EXTRA_IDLE) { return HAL_BUSY; }
    for (i = 0U; i < 7U; ++i) {
        if (*speech_caches[i] < 500U || *speech_caches[i] > 2500U) { return HAL_ERROR; }
    }
    return HAL_OK;
}

HAL_StatusTypeDef PCA9685_StartSpeech(void)
{
    uint32_t i;
    HAL_StatusTypeDef status = SpeechReady();
    if (status != HAL_OK) { return status; }
    if (SpeechActive() || YawnActive() || SurpriseActive() || LaughActive() || WinkActive()) { return HAL_BUSY; }
    for (i = 0U; i < 7U; ++i) { speech_from_us[i] = (uint16_t)*speech_caches[i]; }
    speech_started_ms = HAL_GetTick(); speech_last_update_ms = speech_started_ms;
    g_pca9685_speech_state = PCA9685_SPEECH_RUNNING;
    return HAL_OK;
}

HAL_StatusTypeDef PCA9685_StopSpeech(void)
{
    uint32_t i;
    HAL_StatusTypeDef status = SpeechReady();
    if (status != HAL_OK) { return status; }
    if (g_pca9685_speech_state == PCA9685_SPEECH_RETURNING) { return HAL_OK; }
    for (i = 0U; i < 7U; ++i) { speech_from_us[i] = (uint16_t)*speech_caches[i]; }
    speech_started_ms = HAL_GetTick(); speech_last_update_ms = speech_started_ms;
    g_pca9685_speech_state = PCA9685_SPEECH_RETURNING;
    return HAL_OK;
}

static void UpdateSpeech(void)
{
    uint32_t now, elapsed, duration, i;
    uint16_t targets[7], home[7], base[7];
    HAL_StatusTypeDef status;
    if (!SpeechActive()) { return; }
    now = HAL_GetTick(); elapsed = (uint32_t)(now - speech_started_ms);
    duration = g_pca9685_speech_state == PCA9685_SPEECH_RETURNING ? 1200U : PCA9685_SPEECH_DURATION_MS;
    if (elapsed < duration && (uint32_t)(now - speech_last_update_ms) < 20U) { return; }
    if (SpeechReady() != HAL_OK) { g_pca9685_speech_state = PCA9685_SPEECH_ERROR;
    g_pca9685_yawn_state = PCA9685_YAWN_ERROR;
    g_pca9685_surprise_state = PCA9685_SURPRISE_ERROR;
    g_pca9685_laugh_state = PCA9685_LAUGH_ERROR;
    g_pca9685_wink_state = PCA9685_WINK_ERROR; return; }
    SpeechPose(PCA9685_MOUTH_CLOSED_DEG_X10, 0U, 0U, home);
    if (elapsed >= duration) {
        for (i = 0U; i < 7U; ++i) { targets[i] = home[i]; }
    } else if (g_pca9685_speech_state == PCA9685_SPEECH_RETURNING) {
        for (i = 0U; i < 7U; ++i) { targets[i] = SpeechBlend(speech_from_us[i], home[i], elapsed, 1200U); }
    } else if (elapsed < 1200U) {
        SpeechPose(PCA9685_SPEECH_JAW_MIN_X10, 0U, 0U, base);
        for (i = 0U; i < 7U; ++i) { targets[i] = SpeechBlend(speech_from_us[i], base[i], elapsed, 1200U); }
    } else if (elapsed >= PCA9685_SPEECH_DURATION_MS - 1200U) {
        SpeechPattern(PCA9685_SPEECH_DURATION_MS - 2400U, base);
        for (i = 0U; i < 7U; ++i) {
            targets[i] = SpeechBlend(base[i], home[i], elapsed - (PCA9685_SPEECH_DURATION_MS - 1200U), 1200U);
        }
    } else { SpeechPattern(elapsed - 1200U, targets); }
    for (i = 0U; i < 7U; ++i) {
        if (*speech_caches[i] == targets[i]) { continue; }
        if (!i) { status = WriteMouthPulse(targets[i]); }
        else {
            status = PCA9685_SetPulseUs(&extra_pca9685, speech_channels[i], targets[i]);
            if (status != HAL_OK) { LatchExtraError(status); }
            else { *speech_caches[i] = targets[i]; }
        }
        if (status != HAL_OK) { return; }
    }
    speech_last_update_ms = now;
    if (elapsed >= duration) {
        g_pca9685_speech_state = PCA9685_SPEECH_IDLE;
        ++g_pca9685_speech_completed;
    }
}

/* One autonomous timeline; no UART streaming and no writes in target setup. */
#define YAWN_CHANNEL_COUNT 23U
static volatile uint32_t * const yawn_caches[YAWN_CHANNEL_COUNT] = {
    &g_pca9685_ch6_pulse_us, &g_pca9685_pwm17_pulse_us, &g_pca9685_pwm18_pulse_us,
    &g_pca9685_pwm19_pulse_us, &g_pca9685_pwm25_pulse_us, &g_pca9685_pwm26_pulse_us,
    &g_pca9685_pwm27_pulse_us, &g_pca9685_ch0_pulse_us, &g_pca9685_ch1_pulse_us,
    &g_pca9685_ch2_pulse_us, &g_pca9685_ch3_pulse_us, &g_pca9685_ch8_pulse_us,
    &g_pca9685_ch9_pulse_us, &g_pca9685_ch10_pulse_us, &g_pca9685_ch11_pulse_us,
    &g_pca9685_ch4_pulse_us, &g_pca9685_ch5_pulse_us, &g_pca9685_ch12_pulse_us,
    &g_pca9685_ch14_pulse_us, &g_pca9685_pwm21_pulse_us, &g_pca9685_pwm22_pulse_us,
    &g_pca9685_pwm23_pulse_us, &g_pca9685_pwm24_pulse_us
};
static const uint8_t yawn_channels[YAWN_CHANNEL_COUNT] = {
    6U,0U,1U,2U,8U,9U,10U,0U,1U,2U,3U,8U,9U,10U,11U,4U,5U,12U,14U,4U,5U,6U,7U
};
static uint16_t yawn_from_us[YAWN_CHANNEL_COUNT];
static uint32_t yawn_started_ms,yawn_updated_ms;
static uint8_t YawnExtra(uint32_t i) { return (i >= 1U && i <= 6U) || i >= 19U; }

/* 0 home,1 opening,2 peak,3 brows-only preparation,4 full lip stretch,
   5 upper lip neutral, lower lip held while jaw stays open,6 lip flutter with jaw held closed,7 blink closed. */
static void YawnPose(uint8_t phase,uint16_t out[YAWN_CHANNEL_COUNT])
{
    static const uint16_t jaw[8]={72U,600U,1030U,72U,1030U,1030U,72U,72U};
    static const uint16_t cheek[8]={0U,80U,600U,0U,600U,600U,0U,0U};
    static const uint16_t lids[8]={0U,500U,850U,0U,850U,850U,0U,1000U};
    static const uint16_t brow[8]={0U,PCA9685_BROW_INNER_MAX_X10,PCA9685_BROW_INNER_MAX_X10,PCA9685_BROW_INNER_MAX_X10,PCA9685_BROW_INNER_MAX_X10,PCA9685_BROW_INNER_MAX_X10,0U,0U};
    static const uint16_t outer[8]={0U,300U,300U,300U,300U,300U,0U,0U};
    static const uint16_t upper[8]={0U,0U,0U,0U,0U,0U,210U,0U};
    static const uint16_t lower[8]={0U,0U,0U,0U,0U,0U,150U,0U};
    static const uint16_t lid_open[4]={PCA9685_BOTH_OPEN_LEFT_UPPER_DEG*10U,PCA9685_BOTH_OPEN_LEFT_LOWER_DEG*10U,PCA9685_BOTH_OPEN_RIGHT_UPPER_DEG*10U,PCA9685_BOTH_OPEN_RIGHT_LOWER_DEG*10U};
    static const uint16_t lid_closed[4]={620U,670U,280U,350U};
    uint32_t i;
    SpeechPose(jaw[phase],upper[phase],lower[phase],out);
    /* Triple the previous per-channel flutter swing exactly (0.1deg units).
       PWM19 was quantized to83.4/88deg, so its new swing is13.8deg. */
    if(phase==6U) {out[3]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(762U);}
    if(phase==1U || phase==2U || phase==4U) {
        /* Use each calibrated endpoint, rather than a symmetric approximation. */
        out[1]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(PCA9685_TEETH_PWM17_DEG_X10);
        out[2]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(PCA9685_TEETH_PWM18_DEG_X10);
        out[3]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(PCA9685_TEETH_PWM19_DEG_X10);
        out[4]=(uint16_t)PCA9685_EXTRA_PULSE_US(PCA9685_LOWER_LIP_PWM25_DEG);
        out[5]=(uint16_t)PCA9685_EXTRA_PULSE_US(PCA9685_LOWER_LIP_PWM26_DEG);
        out[6]=(uint16_t)PCA9685_EXTRA_PULSE_US(PCA9685_LOWER_LIP_PWM27_DEG);
    }
    /* Put the opening waypoint on the same normalized travel as the jaw.
       The existing smooth segment blending then opens all six lip channels
       progressively, reaching their calibrated maxima with the jaw at6s. */
    if(phase==1U) {
        uint16_t neutral[7];
        SpeechPose(72U,0U,0U,neutral);
        for(i=1U;i<=6U;++i) {
            int32_t delta=(int32_t)out[i]-(int32_t)neutral[i];
            uint32_t offset=((uint32_t)(delta<0 ? -delta:delta)*528U+479U)/958U;
            out[i]=(uint16_t)(delta<0 ? neutral[i]-offset:neutral[i]+offset);
        }
    }
    /* During upper-lip recovery keep the lower lip fully down. The next
       segment blends this pose to home together with the closing jaw. */
    if(phase==5U) {
        out[4]=(uint16_t)PCA9685_EXTRA_PULSE_US(PCA9685_LOWER_LIP_PWM25_DEG);
        out[5]=(uint16_t)PCA9685_EXTRA_PULSE_US(PCA9685_LOWER_LIP_PWM26_DEG);
        out[6]=(uint16_t)PCA9685_EXTRA_PULSE_US(PCA9685_LOWER_LIP_PWM27_DEG);
    }
    for(i=0U;i<4U;++i) {
        int32_t delta=(int32_t)lid_closed[i]-(int32_t)lid_open[i];
        uint32_t offset=((uint32_t)(delta<0 ? -delta:delta)*lids[phase]+500U)/1000U;
        out[7U+i]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(delta<0 ? lid_open[i]-offset:lid_open[i]+offset);
    }
    out[11]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(1350U-brow[phase]);
    out[12]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(300U+brow[phase]);
    out[13]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(800U-outer[phase]);out[14]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(outer[phase]);
    out[15]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(PCA9685_GAZE_HORIZONTAL_HOME_X10);
    out[16]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(PCA9685_GAZE_VERTICAL_HOME_X10);
    out[17]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(cheek[phase]);out[18]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(1800U-cheek[phase]);
    /* Retract the mouth corners with jaw opening, using the existing
       2:5 lift/pull combination. At full jaw opening, release forward
       to home once (phase4), then pull back once (phase5) before closure. */
    {
        uint16_t pull=0U,lift;
        if(phase==1U) {pull=165U;}
        else if(phase==2U || phase==5U) {pull=300U;}
        lift=(uint16_t)((pull*4U+5U)/10U);
        out[19]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(lift);
        out[20]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(pull);
        out[21]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(1800U-lift);
        out[22]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(1800U-pull);
    }
}

typedef struct {uint16_t at_ms;uint8_t phase;} YawnCue;
static const YawnCue yawn_cues[]={
    {0U,0U},{1000U,3U},{3000U,1U},{6000U,2U},
    {6600U,4U},{7200U,5U},{10200U,0U},
    {10500U,6U},{10800U,0U},{11100U,6U},{11400U,0U},
    {11800U,7U},{12000U,7U},{12500U,0U},{14000U,0U}
};

static HAL_StatusTypeDef YawnReady(void)
{
    uint32_t i;
    if(!g_pca9685.initialized || !extra_pca9685.initialized ||
       g_pca9685_test_state==PCA9685_TEST_ERROR || g_pca9685_extra_state==PCA9685_EXTRA_ERROR ||
       g_pca9685_yawn_state==PCA9685_YAWN_ERROR) {return HAL_ERROR;}
    if(SpeechActive() || g_pca9685_blink_state!=PCA9685_BLINK_IDLE ||
       g_pca9685_gaze_state[0]!=PCA9685_GAZE_IDLE || g_pca9685_gaze_state[1]!=PCA9685_GAZE_IDLE ||
       g_pca9685_eye_sweep_state!=PCA9685_EYE_IDLE || g_pca9685_mouth_state!=PCA9685_MOUTH_IDLE ||
       g_pca9685_jaw_slider_state!=PCA9685_JAW_SLIDER_IDLE || g_pca9685_brow_slider_state!=PCA9685_BROW_SLIDER_IDLE ||
       g_pca9685_cheek_state!=PCA9685_CHEEK_IDLE || g_pca9685_corner_state!=PCA9685_CORNER_IDLE ||
       g_pca9685_extra_state!=PCA9685_EXTRA_IDLE) {return HAL_BUSY;}
    for(i=0U;i<YAWN_CHANNEL_COUNT;++i) {
        if(*yawn_caches[i]<500U || *yawn_caches[i]>2500U) {return HAL_ERROR;}
    }
    return HAL_OK;
}

HAL_StatusTypeDef PCA9685_StartYawn(void)
{
    if(SurpriseActive() || LaughActive() || WinkActive()) {return HAL_BUSY;}
    uint32_t i;HAL_StatusTypeDef status=YawnReady();
    if(status!=HAL_OK) {return status;}
    if(YawnActive()) {return HAL_BUSY;}
    for(i=0U;i<YAWN_CHANNEL_COUNT;++i) {yawn_from_us[i]=(uint16_t)*yawn_caches[i];}
    yawn_started_ms=yawn_updated_ms=HAL_GetTick();g_pca9685_yawn_state=PCA9685_YAWN_RUNNING;
    return HAL_OK;
}

HAL_StatusTypeDef PCA9685_StopYawn(void)
{
    if(SurpriseActive() || LaughActive() || WinkActive()) {return HAL_BUSY;}
    uint32_t i;HAL_StatusTypeDef status=YawnReady();
    if(status!=HAL_OK) {return status;}
    if(g_pca9685_yawn_state==PCA9685_YAWN_RETURNING) {return HAL_OK;}
    for(i=0U;i<YAWN_CHANNEL_COUNT;++i) {yawn_from_us[i]=(uint16_t)*yawn_caches[i];}
    yawn_started_ms=yawn_updated_ms=HAL_GetTick();g_pca9685_yawn_state=PCA9685_YAWN_RETURNING;
    return HAL_OK;
}

static void UpdateYawn(void)
{
    uint32_t now,elapsed,duration,i,local,segment;
    uint16_t targets[YAWN_CHANNEL_COUNT],from[YAWN_CHANNEL_COUNT],to[YAWN_CHANNEL_COUNT];
    HAL_StatusTypeDef status;
    if(!YawnActive()) {return;}
    now=HAL_GetTick();elapsed=(uint32_t)(now-yawn_started_ms);
    duration=g_pca9685_yawn_state==PCA9685_YAWN_RETURNING ? 3000U:PCA9685_YAWN_DURATION_MS;
    if(elapsed<duration && (uint32_t)(now-yawn_updated_ms)<20U) {return;}
    if(YawnReady()!=HAL_OK) {g_pca9685_yawn_state=PCA9685_YAWN_ERROR;return;}
    if(elapsed>=duration) {YawnPose(0U,targets);}
    else {
        if(g_pca9685_yawn_state==PCA9685_YAWN_RETURNING) {
            for(i=0U;i<YAWN_CHANNEL_COUNT;++i) {from[i]=yawn_from_us[i];}
            YawnPose(0U,to);local=elapsed;segment=3000U;
        } else {
            uint32_t cue=1U;
            while(cue<sizeof(yawn_cues)/sizeof(yawn_cues[0])-1U && elapsed>=yawn_cues[cue].at_ms) {++cue;}
            if(cue==1U) {for(i=0U;i<YAWN_CHANNEL_COUNT;++i) {from[i]=yawn_from_us[i];}}
            else {YawnPose(yawn_cues[cue-1U].phase,from);}
            /* Start jaw/face motion from the preserved pose after brows lead. */
            if(cue==2U) {
                for(i=0U;i<YAWN_CHANNEL_COUNT;++i) {
                    if(i<11U || i>14U) {from[i]=yawn_from_us[i];}
                }
            }
            YawnPose(yawn_cues[cue].phase,to);
            local=elapsed-yawn_cues[cue-1U].at_ms;segment=yawn_cues[cue].at_ms-yawn_cues[cue-1U].at_ms;
        }
        for(i=0U;i<YAWN_CHANNEL_COUNT;++i) {targets[i]=SpeechBlend(from[i],to[i],local,segment);}
    }
    /* The first second moves brows only, even from an arbitrary pose. */
    if(g_pca9685_yawn_state==PCA9685_YAWN_RUNNING && elapsed<=1000U) {
        for(i=0U;i<YAWN_CHANNEL_COUNT;++i) {
            if(i<11U || i>14U) {targets[i]=yawn_from_us[i];}
        }
    }
    /* Keep the calibrated300ms cheek delay after jaw opening starts. Later stages
       retain the peak until lip restoration, then return with the face. */
    if(g_pca9685_yawn_state==PCA9685_YAWN_RUNNING && elapsed<6300U) {
        uint32_t cheek_elapsed=elapsed>1300U ? elapsed-1300U:0U;
        if(cheek_elapsed<2000U) {
            from[17]=yawn_from_us[17];from[18]=yawn_from_us[18];
            YawnPose(1U,to);local=cheek_elapsed;segment=2000U;
        } else if(cheek_elapsed<5000U) {
            YawnPose(1U,from);YawnPose(2U,to);
            local=cheek_elapsed-2000U;segment=3000U;
        } else {
            YawnPose(2U,from);YawnPose(2U,to);local=0U;segment=1U;
        }
        for(i=17U;i<=18U;++i) {targets[i]=SpeechBlend(from[i],to[i],local,segment);}
    }
    /* With the jaw fully open and cheeks at their delayed peak, make one
       synchronized brow/cheek dip and rise. Inner brows use the common35deg limit;
       outer brows retain30deg and cheeks retain60->20->60deg. */
    if(g_pca9685_yawn_state==PCA9685_YAWN_RUNNING && elapsed>=6300U && elapsed<7100U) {
        uint32_t pulse_ms=elapsed-6300U;
        uint16_t inner_brow_angle,brow_angle,cheek_angle;
        if(pulse_ms<400U) {
            inner_brow_angle=SpeechBlend(PCA9685_BROW_INNER_MAX_X10,0U,pulse_ms,400U);
            brow_angle=SpeechBlend(300U,0U,pulse_ms,400U);
            cheek_angle=SpeechBlend(600U,200U,pulse_ms,400U);
        } else {
            inner_brow_angle=SpeechBlend(0U,PCA9685_BROW_INNER_MAX_X10,pulse_ms-400U,400U);
            brow_angle=SpeechBlend(0U,300U,pulse_ms-400U,400U);
            cheek_angle=SpeechBlend(200U,600U,pulse_ms-400U,400U);
        }
        targets[11]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(1350U-inner_brow_angle);
        targets[12]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(300U+inner_brow_angle);
        targets[13]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(800U-brow_angle);
        targets[14]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(brow_angle);
        targets[17]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(cheek_angle);
        targets[18]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(1800U-cheek_angle);
    }
    /* Two full calibrated corner lifts while the jaw is opening.
       First peak2.6s, home3.6s, second peak4.6s, home5.6s;
       then smoothly join the existing full-open pose at6s. */
    if(g_pca9685_yawn_state==PCA9685_YAWN_RUNNING && elapsed>=1600U && elapsed<6000U) {
        static const uint16_t peak_deg[4]={500U,200U,1300U,1600U};
        uint16_t peak_us;
        if(elapsed<2600U) {
            YawnPose(3U,from);YawnPose(1U,to);
            for(i=19U;i<23U;++i) {
                from[i]=SpeechBlend(yawn_from_us[i],to[i],600U,2000U);
                to[i]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(peak_deg[i-19U]);
            }
            local=elapsed-1600U;segment=1000U;
        } else if(elapsed<5600U) {
            YawnPose(0U,from);YawnPose(0U,to);
            for(i=19U;i<23U;++i) {
                peak_us=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(peak_deg[i-19U]);
                if(elapsed<3600U || elapsed>=4600U) {from[i]=peak_us;}
                else {to[i]=peak_us;}
            }
            local=(elapsed-2600U)%1000U;segment=1000U;
        } else {
            YawnPose(0U,from);YawnPose(2U,to);
            local=elapsed-5600U;segment=400U;
        }
        for(i=19U;i<23U;++i) {targets[i]=SpeechBlend(from[i],to[i],local,segment);}
    }
    /* Keep both brows at peak until the main jaw closes at10.2s.
       Release brows only afterward, while the two lip flutters run with the jaw held closed. */
    if(g_pca9685_yawn_state==PCA9685_YAWN_RUNNING && elapsed>=7200U && elapsed<11400U) {
        YawnPose(2U,from);YawnPose(0U,to);
        local=elapsed>10200U ? elapsed-10200U:0U;
        for(i=11U;i<=14U;++i) {targets[i]=SpeechBlend(from[i],to[i],local,1200U);}
    }
    for(i=0U;i<YAWN_CHANNEL_COUNT;++i) {
        if(*yawn_caches[i]==targets[i]) {continue;}
        status=PCA9685_SetPulseUs(YawnExtra(i) ? &extra_pca9685:&g_pca9685,yawn_channels[i],targets[i]);
        if(status!=HAL_OK) {
            if(YawnExtra(i)) {LatchExtraError(status);} else {LatchBusError(status);}
            return;
        }
        *yawn_caches[i]=targets[i];
    }
    yawn_updated_ms=now;
    if(elapsed>=duration) {g_pca9685_yawn_state=PCA9685_YAWN_IDLE;}
}

/* Surprise reuses the calibrated coordinated channels, with its own timeline. */
static uint16_t surprise_from_us[YAWN_CHANNEL_COUNT];
static uint32_t surprise_started_ms,surprise_updated_ms;
static void SurprisePose(uint8_t phase,uint16_t out[YAWN_CHANNEL_COUNT])
{
    YawnPose(0U,out);
    if(!phase) {return;}
    out[0]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(phase==1U ? 200U:750U);
    /* Use the shared upper-lid open targets at0/70deg. */
    out[7]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(PCA9685_BOTH_OPEN_LEFT_UPPER_DEG*10U);
    out[9]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(PCA9685_BOTH_OPEN_RIGHT_UPPER_DEG*10U);
    out[11]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(1200U);
    out[12]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(450U);
    out[13]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(600U);
    out[14]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(200U);
}
static HAL_StatusTypeDef SurpriseReady(void)
{
    if(g_pca9685_surprise_state==PCA9685_SURPRISE_ERROR) {return HAL_ERROR;}
    if(YawnActive() || LaughActive() || WinkActive()) {return HAL_BUSY;}
    return YawnReady();
}
HAL_StatusTypeDef PCA9685_StartSurprise(void)
{
    uint32_t i;HAL_StatusTypeDef status=SurpriseReady();
    if(status!=HAL_OK) {return status;}
    if(SurpriseActive() || LaughActive() || WinkActive()) {return HAL_BUSY;}
    for(i=0U;i<YAWN_CHANNEL_COUNT;++i) {surprise_from_us[i]=(uint16_t)*yawn_caches[i];}
    surprise_started_ms=surprise_updated_ms=HAL_GetTick();g_pca9685_surprise_state=PCA9685_SURPRISE_RUNNING;
    return HAL_OK;
}
HAL_StatusTypeDef PCA9685_StopSurprise(void)
{
    uint32_t i;HAL_StatusTypeDef status=SurpriseReady();
    if(status!=HAL_OK) {return status;}
    if(g_pca9685_surprise_state==PCA9685_SURPRISE_RETURNING) {return HAL_OK;}
    for(i=0U;i<YAWN_CHANNEL_COUNT;++i) {surprise_from_us[i]=(uint16_t)*yawn_caches[i];}
    surprise_started_ms=surprise_updated_ms=HAL_GetTick();g_pca9685_surprise_state=PCA9685_SURPRISE_RETURNING;
    return HAL_OK;
}
static void UpdateSurprise(void)
{
    uint32_t now,elapsed,duration,i,local,segment;
    uint16_t targets[YAWN_CHANNEL_COUNT],from[YAWN_CHANNEL_COUNT],to[YAWN_CHANNEL_COUNT];
    HAL_StatusTypeDef status;
    if(!SurpriseActive()) {return;}
    now=HAL_GetTick();elapsed=(uint32_t)(now-surprise_started_ms);
    duration=g_pca9685_surprise_state==PCA9685_SURPRISE_RETURNING ? 3000U:PCA9685_SURPRISE_DURATION_MS;
    if(elapsed<duration && (uint32_t)(now-surprise_updated_ms)<20U) {return;}
    if(SurpriseReady()!=HAL_OK) {g_pca9685_surprise_state=PCA9685_SURPRISE_ERROR;return;}
    if(elapsed>=duration) {SurprisePose(0U,targets);}
    else {
        if(g_pca9685_surprise_state==PCA9685_SURPRISE_RETURNING || elapsed<1000U) {
            for(i=0U;i<YAWN_CHANNEL_COUNT;++i) {from[i]=surprise_from_us[i];}
            SurprisePose(g_pca9685_surprise_state==PCA9685_SURPRISE_RETURNING ? 0U:1U,to);
            local=elapsed;segment=g_pca9685_surprise_state==PCA9685_SURPRISE_RETURNING ? 3000U:1000U;
        } else if(elapsed<2500U) {SurprisePose(1U,from);SurprisePose(2U,to);local=elapsed-1000U;segment=1500U;}
        else if(elapsed<4000U) {SurprisePose(2U,from);SurprisePose(2U,to);local=elapsed-2500U;segment=1500U;}
        else {SurprisePose(2U,from);SurprisePose(0U,to);local=elapsed-4000U;segment=2000U;}
        for(i=0U;i<YAWN_CHANNEL_COUNT;++i) {targets[i]=SpeechBlend(from[i],to[i],local,segment);}
    }
    for(i=0U;i<YAWN_CHANNEL_COUNT;++i) {
        if(*yawn_caches[i]==targets[i]) {continue;}
        status=PCA9685_SetPulseUs(YawnExtra(i) ? &extra_pca9685:&g_pca9685,yawn_channels[i],targets[i]);
        if(status!=HAL_OK) {
            if(YawnExtra(i)) {LatchExtraError(status);} else {LatchBusError(status);}
            return;
        }
        *yawn_caches[i]=targets[i];
    }
    surprise_updated_ms=now;
    if(elapsed>=duration) {g_pca9685_surprise_state=PCA9685_SURPRISE_IDLE;}
}

/* Three smooth laugh beats, using only previously calibrated facial channels. */
static uint16_t laugh_from_us[YAWN_CHANNEL_COUNT];
static uint32_t laugh_started_ms,laugh_updated_ms;
static void LaughPose(uint8_t phase,uint16_t out[YAWN_CHANNEL_COUNT])
{
    YawnPose(0U,out);
    if(!phase) {return;}
    SpeechPose(phase==1U ? 450U:750U,phase==1U ? 60U:80U,phase==1U ? 40U:60U,out);
    /* 30% eyelid closure; brows10/12deg, cheeks40deg, corner lift30/pull12deg. */
    out[7]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10((PCA9685_BOTH_OPEN_LEFT_UPPER_DEG*10U*7U+620U*3U+5U)/10U);
    out[8]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(509U);
    out[9]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10((PCA9685_BOTH_OPEN_RIGHT_UPPER_DEG*10U*7U+280U*3U+5U)/10U);
    out[10]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(553U);
    out[11]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(1250U);
    out[12]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(400U);
    out[13]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(680U);
    out[14]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(120U);
    out[17]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(400U);
    out[18]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(1400U);
    out[19]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(300U);
    out[20]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(120U);
    out[21]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(1500U);
    out[22]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(1680U);
}
static HAL_StatusTypeDef LaughReady(void)
{
    if(g_pca9685_laugh_state==PCA9685_LAUGH_ERROR) {return HAL_ERROR;}
    if(YawnActive() || SurpriseActive() || WinkActive()) {return HAL_BUSY;}
    return YawnReady();
}
HAL_StatusTypeDef PCA9685_StartLaugh(void)
{
    uint32_t i;HAL_StatusTypeDef status=LaughReady();
    if(status!=HAL_OK) {return status;}
    if(LaughActive()) {return HAL_BUSY;}
    for(i=0U;i<YAWN_CHANNEL_COUNT;++i) {laugh_from_us[i]=(uint16_t)*yawn_caches[i];}
    laugh_started_ms=laugh_updated_ms=HAL_GetTick();g_pca9685_laugh_state=PCA9685_LAUGH_RUNNING;
    return HAL_OK;
}
HAL_StatusTypeDef PCA9685_StopLaugh(void)
{
    uint32_t i;HAL_StatusTypeDef status=LaughReady();
    if(status!=HAL_OK) {return status;}
    if(g_pca9685_laugh_state==PCA9685_LAUGH_RETURNING) {return HAL_OK;}
    for(i=0U;i<YAWN_CHANNEL_COUNT;++i) {laugh_from_us[i]=(uint16_t)*yawn_caches[i];}
    laugh_started_ms=laugh_updated_ms=HAL_GetTick();g_pca9685_laugh_state=PCA9685_LAUGH_RETURNING;
    return HAL_OK;
}
static void UpdateLaugh(void)
{
    uint32_t now,elapsed,duration,i,local,segment,beat;
    uint16_t targets[YAWN_CHANNEL_COUNT],from[YAWN_CHANNEL_COUNT],to[YAWN_CHANNEL_COUNT];
    HAL_StatusTypeDef status;
    if(!LaughActive()) {return;}
    now=HAL_GetTick();elapsed=(uint32_t)(now-laugh_started_ms);
    duration=g_pca9685_laugh_state==PCA9685_LAUGH_RETURNING ? 3000U:PCA9685_LAUGH_DURATION_MS;
    if(elapsed<duration && (uint32_t)(now-laugh_updated_ms)<20U) {return;}
    if(LaughReady()!=HAL_OK) {g_pca9685_laugh_state=PCA9685_LAUGH_ERROR;return;}
    if(elapsed>=duration) {LaughPose(0U,targets);}
    else {
        if(g_pca9685_laugh_state==PCA9685_LAUGH_RETURNING || elapsed<2000U) {
            for(i=0U;i<YAWN_CHANNEL_COUNT;++i) {from[i]=laugh_from_us[i];}
            LaughPose(g_pca9685_laugh_state==PCA9685_LAUGH_RETURNING ? 0U:1U,to);
            local=elapsed;segment=g_pca9685_laugh_state==PCA9685_LAUGH_RETURNING ? 3000U:2000U;
        } else if(elapsed<6800U) {
            beat=(elapsed-2000U)/800U;
            LaughPose((beat&1U) ? 2U:1U,from);LaughPose((beat&1U) ? 1U:2U,to);
            local=(elapsed-2000U)%800U;segment=800U;
        } else {
            LaughPose(1U,from);LaughPose(0U,to);local=elapsed-6800U;segment=1200U;
        }
        for(i=0U;i<YAWN_CHANNEL_COUNT;++i) {targets[i]=SpeechBlend(from[i],to[i],local,segment);}
    }
    for(i=0U;i<YAWN_CHANNEL_COUNT;++i) {
        if(*yawn_caches[i]==targets[i]) {continue;}
        status=PCA9685_SetPulseUs(YawnExtra(i) ? &extra_pca9685:&g_pca9685,yawn_channels[i],targets[i]);
        if(status!=HAL_OK) {
            if(YawnExtra(i)) {LatchExtraError(status);} else {LatchBusError(status);}
            return;
        }
        *yawn_caches[i]=targets[i];
    }
    laugh_updated_ms=now;
    if(elapsed>=duration) {g_pca9685_laugh_state=PCA9685_LAUGH_IDLE;}
}

/* Left-eye acknowledgement. Only four lids and four brows are written. */
#define WINK_CHANNEL_COUNT 8U
static uint16_t wink_from_us[WINK_CHANNEL_COUNT];
static uint32_t wink_started_ms,wink_updated_ms;
static void WinkPose(uint8_t phase,uint16_t out[WINK_CHANNEL_COUNT])
{
    static const uint16_t home[WINK_CHANNEL_COUNT]={PCA9685_BOTH_OPEN_LEFT_UPPER_DEG*10U,PCA9685_BOTH_OPEN_LEFT_LOWER_DEG*10U,PCA9685_BOTH_OPEN_RIGHT_UPPER_DEG*10U,PCA9685_BOTH_OPEN_RIGHT_LOWER_DEG*10U,1350U,300U,800U,0U};
    uint32_t i;
    for(i=0U;i<WINK_CHANNEL_COUNT;++i) {out[i]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(home[i]);}
    if(phase) {
        out[4]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(1310U);
        out[7]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(80U);
    }
    if(phase==2U) {
        out[0]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(620U);
        out[1]=(uint16_t)PCA9685_EXTRA_PULSE_US_X10(670U);
    }
}
static HAL_StatusTypeDef WinkReady(void)
{
    if(g_pca9685_wink_state==PCA9685_WINK_ERROR) {return HAL_ERROR;}
    if(YawnActive() || SurpriseActive() || LaughActive()) {return HAL_BUSY;}
    return YawnReady();
}
HAL_StatusTypeDef PCA9685_StartWink(void)
{
    uint32_t i;HAL_StatusTypeDef status=WinkReady();
    if(status!=HAL_OK) {return status;}
    if(WinkActive()) {return HAL_BUSY;}
    for(i=0U;i<WINK_CHANNEL_COUNT;++i) {wink_from_us[i]=(uint16_t)*yawn_caches[7U+i];}
    wink_started_ms=wink_updated_ms=HAL_GetTick();g_pca9685_wink_state=PCA9685_WINK_RUNNING;
    return HAL_OK;
}
HAL_StatusTypeDef PCA9685_StopWink(void)
{
    uint32_t i;HAL_StatusTypeDef status=WinkReady();
    if(status!=HAL_OK) {return status;}
    if(g_pca9685_wink_state==PCA9685_WINK_RETURNING) {return HAL_OK;}
    for(i=0U;i<WINK_CHANNEL_COUNT;++i) {wink_from_us[i]=(uint16_t)*yawn_caches[7U+i];}
    wink_started_ms=wink_updated_ms=HAL_GetTick();g_pca9685_wink_state=PCA9685_WINK_RETURNING;
    return HAL_OK;
}
static void UpdateWink(void)
{
    uint32_t now,elapsed,duration,i,local,segment;
    uint16_t targets[WINK_CHANNEL_COUNT],from[WINK_CHANNEL_COUNT],to[WINK_CHANNEL_COUNT];
    HAL_StatusTypeDef status;
    if(!WinkActive()) {return;}
    now=HAL_GetTick();elapsed=(uint32_t)(now-wink_started_ms);
    duration=g_pca9685_wink_state==PCA9685_WINK_RETURNING ? 1500U:PCA9685_WINK_DURATION_MS;
    if(elapsed<duration && (uint32_t)(now-wink_updated_ms)<20U) {return;}
    if(WinkReady()!=HAL_OK) {g_pca9685_wink_state=PCA9685_WINK_ERROR;return;}
    if(elapsed>=duration) {WinkPose(0U,targets);}
    else {
        if(g_pca9685_wink_state==PCA9685_WINK_RETURNING || elapsed<800U) {
            for(i=0U;i<WINK_CHANNEL_COUNT;++i) {from[i]=wink_from_us[i];}
            WinkPose(g_pca9685_wink_state==PCA9685_WINK_RETURNING ? 0U:1U,to);
            local=elapsed;segment=g_pca9685_wink_state==PCA9685_WINK_RETURNING ? 1500U:800U;
        } else if(elapsed<1200U) {WinkPose(1U,from);WinkPose(2U,to);local=elapsed-800U;segment=400U;}
        else if(elapsed<1400U) {WinkPose(2U,from);WinkPose(2U,to);local=elapsed-1200U;segment=200U;}
        else if(elapsed<1800U) {WinkPose(2U,from);WinkPose(1U,to);local=elapsed-1400U;segment=400U;}
        else {WinkPose(1U,from);WinkPose(0U,to);local=elapsed-1800U;segment=1200U;}
        for(i=0U;i<WINK_CHANNEL_COUNT;++i) {targets[i]=SpeechBlend(from[i],to[i],local,segment);}
    }
    for(i=0U;i<WINK_CHANNEL_COUNT;++i) {
        if(*yawn_caches[7U+i]==targets[i]) {continue;}
        status=PCA9685_SetPulseUs(&g_pca9685,yawn_channels[7U+i],targets[i]);
        if(status!=HAL_OK) {LatchBusError(status);return;}
        *yawn_caches[7U+i]=targets[i];
    }
    wink_updated_ms=now;
    if(elapsed>=duration) {g_pca9685_wink_state=PCA9685_WINK_IDLE;}
}

void PCA9685_BoardUpdate(void)
{
    UpdateWink();
    UpdateLaugh();
    UpdateSurprise();
    UpdateYawn();
    UpdateGaze();
    UpdateSpeech();
    UpdateJawSlider();
    UpdateBrowSlider();
    UpdateMouthPull();
    UpdateCheekSmile();
    if (g_pca9685_cheek_state == PCA9685_CHEEK_IDLE && g_pca9685_corner_state == PCA9685_CORNER_IDLE) { smile_linked = 0U; }
    UpdateBothEyesBlink();
    UpdateEyeSweep();
    UpdateMouthCycles();
    UpdatePWM17Test();
}
