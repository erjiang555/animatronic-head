#ifndef PCA9685_BOARD_H
#define PCA9685_BOARD_H

#include "pca9685.h"

#define PCA9685_BOARD_ADDRESS       0x40U
#define PCA9685_BOARD_OSC_HZ         25000000UL
#define PCA9685_BOARD_FREQUENCY_HZ   50U
#define PCA9685_LEFT_UPPER_EYELID_CHANNEL 0U /* 1st socket, silk-screen 0. */
#define PCA9685_LEFT_UPPER_INITIAL_DEG    PCA9685_BOTH_OPEN_LEFT_UPPER_DEG
#define PCA9685_LEFT_UPPER_CLOSED_DEG     62U
#define PCA9685_LEFT_UPPER_MIN_US         500U
#define PCA9685_LEFT_UPPER_MAX_US         2500U
#define PCA9685_LEFT_UPPER_PULSE_US(deg) \
    (PCA9685_LEFT_UPPER_MIN_US + \
     ((PCA9685_LEFT_UPPER_MAX_US - PCA9685_LEFT_UPPER_MIN_US) * (deg) + 90U) / 180U)
#define PCA9685_LEFT_LOWER_EYELID_CHANNEL 1U /* 2nd socket, silk-screen 1. */
#define PCA9685_LEFT_LOWER_INITIAL_DEG    PCA9685_BOTH_OPEN_LEFT_LOWER_DEG
#define PCA9685_LEFT_LOWER_CLOSED_DEG     67U
/* Command27 is an absolute calibrated position, independent of startup. */
#define PCA9685_LEFT_LOWER_FORWARD_DEG   40U
#define PCA9685_LEFT_LOWER_MIN_US         500U
#define PCA9685_LEFT_LOWER_MAX_US         2500U
#define PCA9685_LEFT_LOWER_PULSE_US(deg) \
    (PCA9685_LEFT_LOWER_MIN_US + \
     ((PCA9685_LEFT_LOWER_MAX_US - PCA9685_LEFT_LOWER_MIN_US) * (deg) + 90U) / 180U)
#define PCA9685_THIRD_EYELID_CHANNEL     2U /* 3rd socket, silk-screen 2; right upper eyelid. */
#define PCA9685_THIRD_INITIAL_DEG        PCA9685_BOTH_OPEN_RIGHT_UPPER_DEG
#define PCA9685_THIRD_SINGLE_OPEN_DEG    100U
#define PCA9685_THIRD_CLOSED_DEG         28U
#define PCA9685_THIRD_MIN_US             500U
#define PCA9685_THIRD_MAX_US             2500U
#define PCA9685_THIRD_PULSE_US(deg) \
    (PCA9685_THIRD_MIN_US + \
     ((PCA9685_THIRD_MAX_US - PCA9685_THIRD_MIN_US) * (deg) + 90U) / 180U)
#define PCA9685_FOURTH_EYELID_CHANNEL    3U /* 4th socket, silk-screen 3. */
#define PCA9685_FOURTH_OPEN_DEG          85U
#define PCA9685_FOURTH_INITIAL_DEG       PCA9685_BOTH_OPEN_RIGHT_LOWER_DEG
#define PCA9685_FOURTH_CLOSED_DEG        35U
#define PCA9685_FOURTH_MIN_US            500U
#define PCA9685_FOURTH_MAX_US            2500U
#define PCA9685_FOURTH_PULSE_US(deg) \
    (PCA9685_FOURTH_MIN_US + \
     ((PCA9685_FOURTH_MAX_US - PCA9685_FOURTH_MIN_US) * (deg) + 90U) / 180U)
/* Protocol2 command11: held open targets are left upper0, left lower44,
   right upper70 and right lower64 degrees.
   Startup/rewarm use this same pose; standalone commands have separate targets. */
#define PCA9685_BOTH_OPEN_LEFT_UPPER_DEG  0U
#define PCA9685_BOTH_OPEN_LEFT_LOWER_DEG  44U
#define PCA9685_BOTH_OPEN_RIGHT_UPPER_DEG 70U
#define PCA9685_BOTH_OPEN_RIGHT_LOWER_DEG 64U
#if (PCA9685_BOTH_OPEN_LEFT_UPPER_DEG > 180U) || \
    (PCA9685_BOTH_OPEN_LEFT_LOWER_DEG > 180U) || \
    (PCA9685_BOTH_OPEN_RIGHT_UPPER_DEG > 180U) || \
    (PCA9685_BOTH_OPEN_RIGHT_LOWER_DEG > 180U)
#error Invalid both-eye opening angle
#endif
/* Fifth physical output: horizontal eyeball axis, silk-screen 4. */
#define PCA9685_GAZE_VERTICAL_CHANNEL 5U
#define PCA9685_GAZE_HORIZONTAL_HOME_X10 840U
#define PCA9685_GAZE_VERTICAL_HOME_X10 1500U
#define PCA9685_GAZE_HORIZONTAL_MIN_X10 600U
#define PCA9685_GAZE_HORIZONTAL_MAX_X10 1100U
#define PCA9685_GAZE_VERTICAL_MIN_X10 800U
#define PCA9685_GAZE_VERTICAL_MAX_X10 1500U
#define PCA9685_GAZE_IDLE 0U
#define PCA9685_GAZE_MOVING 1U
#define PCA9685_GAZE_ERROR 2U
extern volatile uint32_t g_pca9685_gaze_state[2];
extern volatile uint32_t g_pca9685_ch5_pulse_us;
HAL_StatusTypeDef PCA9685_SetGazeTarget(uint8_t axis, uint16_t angle_x10);
HAL_StatusTypeDef PCA9685_RestoreGaze(void);
#define PCA9685_EYE_CHANNEL         4U
#define PCA9685_EYE_INITIAL_DEG     (PCA9685_GAZE_HORIZONTAL_HOME_X10 / 10U)
#define PCA9685_EYE_LOW_DEG         60U
#define PCA9685_EYE_HIGH_DEG        110U
#define PCA9685_EYE_PULSE_US(deg)   (500U + (2000U * (deg) + 90U) / 180U)
/* Match 1pwm command 18: four smooth moves plus two endpoint dwells. */
#define PCA9685_EYE_MOVE_MS         2000U
#define PCA9685_EYE_LOW_HOLD_MS     1000U
#define PCA9685_EYE_HIGH_HOLD_MS    500U
#define PCA9685_EYE_UPDATE_MS       20U
#define PCA9685_EYE_IDLE            0U
#define PCA9685_EYE_APPROACH        1U
#define PCA9685_EYE_LOW_HOLD        2U
#define PCA9685_EYE_OUTWARD         3U
#define PCA9685_EYE_HIGH_HOLD       4U
#define PCA9685_EYE_RETURN          5U
#define PCA9685_EYE_CENTER          6U
#define PCA9685_EYE_ERROR           7U

#if (PCA9685_EYE_UPDATE_MS == 0U) || \
    (PCA9685_EYE_MOVE_MS < PCA9685_EYE_UPDATE_MS) || \
    (PCA9685_EYE_MOVE_MS > 60000U)
#error Invalid eyeball sweep timing
#endif

/* Seventh physical output: mouth, silk-screen 6. Zero degrees keeps PWM on. */
#define PCA9685_MOUTH_CHANNEL       6U
/* Fractional targets use tenths of a degree: 72=7.2, 152=15.2 deg. */
#define PCA9685_MOUTH_PULSE_US_X10(deg_x10) \
    (500U + (2000U * (deg_x10) + 900U) / 1800U)
#define PCA9685_MOUTH_INITIAL_DEG_X10 72U
#define PCA9685_MOUTH_INITIAL_US \
    PCA9685_MOUTH_PULSE_US_X10(PCA9685_MOUTH_INITIAL_DEG_X10)
#define PCA9685_MOUTH_CLOSED_DEG_X10 72U
#define PCA9685_MOUTH_CLOSED_US \
    PCA9685_MOUTH_PULSE_US_X10(PCA9685_MOUTH_CLOSED_DEG_X10)
#define PCA9685_MOUTH_OPEN_DEG_X10  152U
#define PCA9685_MOUTH_OPEN_US \
    PCA9685_MOUTH_PULSE_US_X10(PCA9685_MOUTH_OPEN_DEG_X10)
#define PCA9685_MOUTH_CYCLE_COUNT   3U
#define PCA9685_MOUTH_MOVE_MS       600U
#define PCA9685_MOUTH_HOLD_MS       200U
#define PCA9685_MOUTH_UPDATE_MS     20U
#define PCA9685_MOUTH_IDLE          0U
#define PCA9685_MOUTH_OPENING       1U
#define PCA9685_MOUTH_OPEN_HOLD     2U
#define PCA9685_MOUTH_CLOSING       3U
#define PCA9685_MOUTH_CLOSED_HOLD   4U
#define PCA9685_MOUTH_PREPARE       5U
#define PCA9685_MOUTH_PREPARE_HOLD  6U
#define PCA9685_MOUTH_ERROR         7U
/* Coordinated jaw and lip speech gesture; total duration includes easing home. */
#define PCA9685_WINK_IDLE 0U
#define PCA9685_WINK_RUNNING 1U
#define PCA9685_WINK_RETURNING 2U
#define PCA9685_WINK_ERROR 3U
#define PCA9685_WINK_DURATION_MS 3000U
extern volatile uint32_t g_pca9685_wink_state;
HAL_StatusTypeDef PCA9685_StartWink(void);
HAL_StatusTypeDef PCA9685_StopWink(void);
#define PCA9685_LAUGH_IDLE 0U
#define PCA9685_LAUGH_RUNNING 1U
#define PCA9685_LAUGH_RETURNING 2U
#define PCA9685_LAUGH_ERROR 3U
#define PCA9685_LAUGH_DURATION_MS 8000U
extern volatile uint32_t g_pca9685_laugh_state;
HAL_StatusTypeDef PCA9685_StartLaugh(void);
HAL_StatusTypeDef PCA9685_StopLaugh(void);
#define PCA9685_SURPRISE_IDLE 0U
#define PCA9685_SURPRISE_RUNNING 1U
#define PCA9685_SURPRISE_RETURNING 2U
#define PCA9685_SURPRISE_ERROR 3U
#define PCA9685_SURPRISE_DURATION_MS 6000U
extern volatile uint32_t g_pca9685_surprise_state;
HAL_StatusTypeDef PCA9685_StartSurprise(void);
HAL_StatusTypeDef PCA9685_StopSurprise(void);
#define PCA9685_YAWN_IDLE 0U
#define PCA9685_YAWN_RUNNING 1U
#define PCA9685_YAWN_RETURNING 2U
#define PCA9685_YAWN_ERROR 3U
#define PCA9685_YAWN_DURATION_MS 14000U
extern volatile uint32_t g_pca9685_yawn_state;
HAL_StatusTypeDef PCA9685_StartYawn(void);
HAL_StatusTypeDef PCA9685_StopYawn(void);
#define PCA9685_SPEECH_IDLE        0U
#define PCA9685_SPEECH_RUNNING     1U
#define PCA9685_SPEECH_RETURNING   2U
#define PCA9685_SPEECH_ERROR       3U
#define PCA9685_SPEECH_DURATION_MS 20000U
#define PCA9685_SPEECH_JAW_MIN_X10 180U
#define PCA9685_SPEECH_JAW_MAX_X10 420U
#define PCA9685_SPEECH_CAPABILITY "CAP SPEECH_MICRO V1 DURATION=20000 JAW=180-420 UPPER=100 LOWER=80 UNIT=0.1DEG\r\n"
extern volatile uint32_t g_pca9685_speech_state;
extern volatile uint32_t g_pca9685_speech_completed;
HAL_StatusTypeDef PCA9685_StartSpeech(void);
HAL_StatusTypeDef PCA9685_StopSpeech(void);

#define PCA9685_JAW_MIN_DEG_X10     72U
#define PCA9685_JAW_MAX_DEG_X10     1030U
#define PCA9685_JAW_SLIDER_IDLE     0U
#define PCA9685_JAW_SLIDER_MOVING   1U
#define PCA9685_JAW_SLIDER_ERROR    2U
/* Live mouth opening: physicalPWM7 CH6, absolute7.2..50deg in tenths. */
HAL_StatusTypeDef PCA9685_SetJawTarget(uint16_t degrees_x10);
extern volatile uint32_t g_pca9685_jaw_slider_state;
extern volatile uint32_t g_pca9685_jaw_slider_completed;

#if (PCA9685_MOUTH_INITIAL_DEG_X10 > 1800U) || \
    (PCA9685_MOUTH_CLOSED_DEG_X10 > 1800U) || (PCA9685_MOUTH_OPEN_DEG_X10 > 1800U)
#error Invalid mouth fractional angle
#endif

#if (PCA9685_MOUTH_CYCLE_COUNT == 0U) || (PCA9685_MOUTH_CYCLE_COUNT > 255U) || \
    (PCA9685_MOUTH_UPDATE_MS == 0U) || \
    (PCA9685_MOUTH_MOVE_MS < PCA9685_MOUTH_UPDATE_MS) || \
    (PCA9685_MOUTH_MOVE_MS > 60000U) || \
    (PCA9685_MOUTH_HOLD_MS == 0U) || (PCA9685_MOUTH_HOLD_MS > 60000U)
#error Invalid mouth cycle timing
#endif

/* Eyebrows: physical outputs 9..12 are CH8..CH11, not CH9..CH12.
   Outer brows move in opposite directions; startup/restore pose stays80/0. */
#define PCA9685_BROW_1_CHANNEL      8U /* PWM9: left inner brow (user mapping). */
#define PCA9685_BROW_2_CHANNEL      9U /* PWM10: right inner brow (user mapping). */
#define PCA9685_BROW_3_CHANNEL      10U /* PWM11: right outer brow (user mapping). */
#define PCA9685_BROW_4_CHANNEL      11U /* PWM12: left outer brow (user mapping). */
#define PCA9685_BROW_1_INITIAL_DEG  135U
#define PCA9685_BROW_2_INITIAL_DEG  30U
#define PCA9685_BROW_3_INITIAL_DEG  80U
#define PCA9685_BROW_4_INITIAL_DEG  0U
#define PCA9685_BROW_INNER_MAX_X10  350U
#define PCA9685_BROW_1_ACTIVE_DEG   (PCA9685_BROW_1_INITIAL_DEG - PCA9685_BROW_INNER_MAX_X10 / 10U)
#define PCA9685_BROW_2_ACTIVE_DEG   (PCA9685_BROW_2_INITIAL_DEG + PCA9685_BROW_INNER_MAX_X10 / 10U)
#define PCA9685_BROW_3_ACTIVE_DEG   50U /* 30-deg travel from80; reduced by5. */
#define PCA9685_BROW_4_ACTIVE_DEG   30U /* 30-deg travel from0; increased by10. */
/* Mild frown: move inner brows 10 deg opposite the old raised direction.
   Outer brows use their neutral targets, including after command 10. */
#define PCA9685_BROW_1_FROWN_DEG    145U
#define PCA9685_BROW_2_FROWN_DEG    20U
#define PCA9685_BROW_3_FROWN_DEG    PCA9685_BROW_3_INITIAL_DEG
#define PCA9685_BROW_4_FROWN_DEG    PCA9685_BROW_4_INITIAL_DEG
#define PCA9685_BROW_PULSE_US(deg)  (500U + (2000U * (deg) + 90U) / 180U)
#define PCA9685_BROW_SLIDER_IDLE   0U
#define PCA9685_BROW_SLIDER_MOVING 1U
#define PCA9685_BROW_SLIDER_ERROR  2U
/* mode0: all brows0..100%; mode1: inner0..35deg; mode2: outer0..30deg. */
HAL_StatusTypeDef PCA9685_SetBrowTarget(uint8_t mode, uint16_t value);
extern volatile uint32_t g_pca9685_brow_slider_state;
extern volatile uint32_t g_pca9685_brow_slider_completed;

#if (PCA9685_BROW_1_INITIAL_DEG > 180U) || (PCA9685_BROW_2_INITIAL_DEG > 180U) || \
    (PCA9685_BROW_3_INITIAL_DEG > 180U) || (PCA9685_BROW_4_INITIAL_DEG > 180U) || \
    (PCA9685_BROW_1_ACTIVE_DEG > 180U) || (PCA9685_BROW_2_ACTIVE_DEG > 180U) || \
    (PCA9685_BROW_3_ACTIVE_DEG > 180U) || (PCA9685_BROW_4_ACTIVE_DEG > 180U) || \
    (PCA9685_BROW_1_FROWN_DEG > 180U) || (PCA9685_BROW_2_FROWN_DEG > 180U) || \
    (PCA9685_BROW_3_FROWN_DEG > 180U) || (PCA9685_BROW_4_FROWN_DEG > 180U)
#error Invalid eyebrow angle
#endif

/* Face pull cords: physical outputs 13..16 are zero-based CH12..CH15. */
#define PCA9685_LEFT_CHEEK_CHANNEL       12U /* PWM13: left cheek pull cord. */
#define PCA9685_LEFT_NOSE_CHANNEL        13U /* PWM14: left nose pull cord. */
#define PCA9685_RIGHT_CHEEK_CHANNEL      14U /* PWM15: right cheek pull cord. */
#define PCA9685_RIGHT_NOSE_CHANNEL       15U /* PWM16: right nose pull cord. */
#define PCA9685_LEFT_CHEEK_INITIAL_DEG   0U
#define PCA9685_LEFT_NOSE_INITIAL_DEG    0U
#define PCA9685_RIGHT_CHEEK_INITIAL_DEG  180U
#define PCA9685_RIGHT_NOSE_INITIAL_DEG   180U
#define PCA9685_LEFT_CHEEK_ACTIVE_DEG    60U
#define PCA9685_LEFT_NOSE_ACTIVE_DEG     30U
#define PCA9685_RIGHT_CHEEK_ACTIVE_DEG   120U
#define PCA9685_RIGHT_NOSE_ACTIVE_DEG    155U
#define PCA9685_FACE_PULL_PULSE_US(deg)  (500U + (2000U * (deg) + 90U) / 180U)
/* Gentle cheek calibration: absolute mirrored targets, 600 ms smoothstep. */
#define PCA9685_CHEEK_SMILE_LEFT_DEG    15U
#define PCA9685_CHEEK_SMILE_RIGHT_DEG   165U
#define PCA9685_CHEEK_MOVE_MS           600U
#define PCA9685_CHEEK_UPDATE_MS         20U
#define PCA9685_CHEEK_TRACK_MS          150U
#define PCA9685_CHEEK_MAX_TRAVEL_DEG    60U
#define PCA9685_CHEEK_IDLE             0U
#define PCA9685_CHEEK_MOVING           1U
#define PCA9685_CHEEK_ERROR            2U
#if (PCA9685_LEFT_CHEEK_INITIAL_DEG > 180U) || \
    (PCA9685_LEFT_NOSE_INITIAL_DEG > 180U) || \
    (PCA9685_RIGHT_CHEEK_INITIAL_DEG > 180U) || \
    (PCA9685_RIGHT_NOSE_INITIAL_DEG > 180U) || \
    (PCA9685_LEFT_CHEEK_ACTIVE_DEG > 180U) || \
    (PCA9685_LEFT_NOSE_ACTIVE_DEG > 180U) || \
    (PCA9685_RIGHT_CHEEK_ACTIVE_DEG > 180U) || \
    (PCA9685_RIGHT_NOSE_ACTIVE_DEG > 180U)
#error Invalid face pull cord startup angle
#endif

/* Retained debugger state names for the shared board fault latch.
   The legacy CH15 diagnostic sweep has been removed. */
#define PCA9685_TEST_IDLE            0U
#define PCA9685_TEST_ERROR           4U

/* Upper lip PWM17/18/19: second-board CH0/1/2. Center is PWM19.
   Lower the outer startup/home positions by5 deg:85/95; center stays90. */
#define PCA9685_EXTRA_ADDRESS        0x41U
#define PCA9685_EXTRA_CHANNEL        0U
#define PCA9685_EXTRA_INITIAL_CHANNELS 3U
#define PCA9685_PWM17_INITIAL_DEG    85U
#define PCA9685_PWM18_INITIAL_DEG    95U
#define PCA9685_PWM19_INITIAL_DEG    90U
#define PCA9685_EXTRA_PULSE_US(deg)  (500U + (2000U * (deg) + 90U) / 180U)
#define PCA9685_EXTRA_PULSE_US_X10(deg_x10) \
    (500U + (2000U * (deg_x10) + 900U) / 1800U)
#define PCA9685_PWM17_INITIAL_US     PCA9685_EXTRA_PULSE_US(PCA9685_PWM17_INITIAL_DEG)
#define PCA9685_PWM18_INITIAL_US     PCA9685_EXTRA_PULSE_US(PCA9685_PWM18_INITIAL_DEG)
#define PCA9685_PWM19_INITIAL_US     PCA9685_EXTRA_PULSE_US(PCA9685_PWM19_INITIAL_DEG)
/* Physical PWM21: fifth socket (CH4) on 0x41; keep PWM enabled at0 degrees. */
#define PCA9685_PWM21_CHANNEL        4U
#define PCA9685_PWM21_INITIAL_DEG    0U
#define PCA9685_PWM21_INITIAL_US     PCA9685_EXTRA_PULSE_US(PCA9685_PWM21_INITIAL_DEG)
#define PCA9685_PWM22_CHANNEL        5U
#define PCA9685_PWM22_INITIAL_DEG    0U
#define PCA9685_PWM22_INITIAL_US     PCA9685_EXTRA_PULSE_US(PCA9685_PWM22_INITIAL_DEG)
/* Physical PWM23/24: seventh/eighth sockets (CH6/7) on 0x41. */
#define PCA9685_PWM23_CHANNEL        6U
#define PCA9685_PWM24_CHANNEL        7U
#define PCA9685_PWM23_INITIAL_DEG    180U
#define PCA9685_PWM24_INITIAL_DEG    180U
#define PCA9685_PWM23_INITIAL_US     PCA9685_EXTRA_PULSE_US(PCA9685_PWM23_INITIAL_DEG)
#define PCA9685_PWM24_INITIAL_US     PCA9685_EXTRA_PULSE_US(PCA9685_PWM24_INITIAL_DEG)
/* Physical PWM25/26/27: second board CH8/9/10, enabled startup holds. */
#define PCA9685_LOWER_LIP_CHANNELS       3U
#define PCA9685_PWM25_CHANNEL        8U
#define PCA9685_PWM26_CHANNEL        9U
#define PCA9685_PWM27_CHANNEL        10U
/* PWM25 powers on at95deg; its restore and expression baseline remain90deg. */
#define PCA9685_PWM25_INITIAL_DEG    95U
#define PCA9685_PWM25_HOME_DEG       90U
#define PCA9685_PWM26_INITIAL_DEG    175U
#define PCA9685_PWM27_INITIAL_DEG    5U
#define PCA9685_PWM25_INITIAL_US     PCA9685_EXTRA_PULSE_US(PCA9685_PWM25_INITIAL_DEG)
#define PCA9685_PWM25_HOME_US        PCA9685_EXTRA_PULSE_US(PCA9685_PWM25_HOME_DEG)
#define PCA9685_PWM26_INITIAL_US     PCA9685_EXTRA_PULSE_US(PCA9685_PWM26_INITIAL_DEG)
#define PCA9685_PWM27_INITIAL_US     PCA9685_EXTRA_PULSE_US(PCA9685_PWM27_INITIAL_DEG)
#define PCA9685_LOWER_LIP_PWM25_DEG  145U
#define PCA9685_LOWER_LIP_PWM26_DEG  135U
#define PCA9685_LOWER_LIP_PWM27_DEG  38U
/* Combined mirrored mouth pull: lift PWM21/23 by20, retract PWM22/24 by50.
   Command22 holds this absolute pose; command23 restores startup targets. */
#define PCA9685_SMILE_CHEEK_MAX_X10 200U
#define PCA9685_SMILE_LIFT_MAX_X10 300U
HAL_StatusTypeDef PCA9685_SetSmileTarget(uint16_t amount_x10);
#define PCA9685_CORNER_CHANNELS      4U
#define PCA9685_CORNER_PWM21_DEG     20U
#define PCA9685_CORNER_PWM22_DEG     50U
#define PCA9685_CORNER_PWM23_DEG     160U
#define PCA9685_CORNER_PWM24_DEG     130U
#define PCA9685_CORNER_MAX_PULL_DEG  50U
#define PCA9685_CORNER_MAX_LIFT_DEG  50U
#define PCA9685_CORNER_IDLE          0U
#define PCA9685_CORNER_MOVING        1U
#define PCA9685_CORNER_ERROR         2U
/* Retain two thirds of travel from home85/95/90 toward old130/45/60.
   Targets115/61.7/70 use tenths; PWM18's61.666... rounds to61.7. */
#define PCA9685_TEETH_PWM17_DEG_X10  1150U
#define PCA9685_TEETH_PWM18_DEG_X10  617U
#define PCA9685_TEETH_PWM19_DEG_X10  700U
#if (PCA9685_PWM21_INITIAL_DEG > 180U) || \
    (PCA9685_PWM22_INITIAL_DEG > 180U) || \
    (PCA9685_PWM23_INITIAL_DEG > 180U) || (PCA9685_PWM24_INITIAL_DEG > 180U) || \
    (PCA9685_PWM25_INITIAL_DEG > 180U) || (PCA9685_PWM26_INITIAL_DEG > 180U) || \
    (PCA9685_PWM27_INITIAL_DEG > 180U) || \
    (PCA9685_LOWER_LIP_PWM25_DEG > 180U) || (PCA9685_LOWER_LIP_PWM26_DEG > 180U) || \
    (PCA9685_LOWER_LIP_PWM27_DEG > 180U) || \
    (PCA9685_CORNER_PWM21_DEG > 180U) || (PCA9685_CORNER_PWM22_DEG > 180U) || \
    (PCA9685_CORNER_PWM23_DEG > 180U) || (PCA9685_CORNER_PWM24_DEG > 180U) || \
    (PCA9685_PWM17_INITIAL_DEG > 180U) || (PCA9685_PWM18_INITIAL_DEG > 180U) || \
    (PCA9685_PWM19_INITIAL_DEG > 180U) || (PCA9685_TEETH_PWM17_DEG_X10 > 1800U) || \
    (PCA9685_TEETH_PWM18_DEG_X10 > 1800U) || (PCA9685_TEETH_PWM19_DEG_X10 > 1800U)
#error Invalid second-board angle
#endif
#define PCA9685_EXTRA_MIN_US         500U
#define PCA9685_EXTRA_MAX_US         2500U
#define PCA9685_EXTRA_MOVE_MS        3000U
#define PCA9685_EXTRA_SETTLE_MS      1000U
#define PCA9685_EXTRA_HOLD_MS        500U
#define PCA9685_EXTRA_UPDATE_MS      20U
#define PCA9685_EXTRA_IDLE           0U
#define PCA9685_EXTRA_SETTLE         1U
#define PCA9685_EXTRA_OUTWARD        2U
#define PCA9685_EXTRA_HIGH_HOLD      3U
#define PCA9685_EXTRA_RETURN         4U
#define PCA9685_EXTRA_ERROR          5U

extern volatile uint32_t g_pca9685_extra_state;
extern volatile uint32_t g_pca9685_extra_status;
extern volatile uint32_t g_pca9685_extra_shutdown_status;
extern volatile uint32_t g_pca9685_pwm17_pulse_us;
extern volatile uint32_t g_pca9685_pwm18_pulse_us;
extern volatile uint32_t g_pca9685_pwm19_pulse_us;
extern volatile uint32_t g_pca9685_pwm21_pulse_us;
extern volatile uint32_t g_pca9685_pwm22_pulse_us;
extern volatile uint32_t g_pca9685_pwm23_pulse_us;
extern volatile uint32_t g_pca9685_pwm24_pulse_us;
extern volatile uint32_t g_pca9685_pwm25_pulse_us;
extern volatile uint32_t g_pca9685_pwm26_pulse_us;
extern volatile uint32_t g_pca9685_pwm27_pulse_us;
extern volatile uint32_t g_pca9685_extra_started;
extern volatile uint32_t g_pca9685_extra_completed;
/* Commands19/20: PWM17/18/19 to115/61.7/70 or85/95/90; hold, cancel command21.
   Only 0x41 CH0/1/2 change. Faults stop this board and latch until reset. */
HAL_StatusTypeDef PCA9685_BareTeeth(void);
HAL_StatusTypeDef PCA9685_RestoreTeeth(void);
/* Only 0x41 CH4..7 change; keep other actions running. Faults latch. */
HAL_StatusTypeDef PCA9685_RetractMouthCorners(void);
HAL_StatusTypeDef PCA9685_RestoreMouthCorners(void);
/* Commands24/25: only 0x41 CH8/9/10 move to60/135/38 or5/175/5. */
HAL_StatusTypeDef PCA9685_LowerLipDown(void);
HAL_StatusTypeDef PCA9685_RestoreLowerLip(void);
/* Command21: PWM17 0->180->0 once. Hold 0; PWM18/19 retain current targets.
   Repeated commands during motion return BUSY. Failure latches until reset. */
HAL_StatusTypeDef PCA9685_StartPWM17Test(void);

#define PCA9685_BLINK_HOLD_MS        200U
/* Initial camera-based compensation: right eye reopened about one 30fps
   frame early. Delay its restore only; tune after physical remeasurement. */
#define PCA9685_BLINK_RIGHT_REOPEN_DELAY_MS 33U
#if PCA9685_BLINK_RIGHT_REOPEN_DELAY_MS > 100U
#error Blink right-eye compensation must be within 0..100 milliseconds
#endif
#define PCA9685_BLINK_IDLE           0U
#define PCA9685_BLINK_HOLD           1U
#define PCA9685_BLINK_ERROR          2U

extern PCA9685_HandleTypeDef g_pca9685;
extern volatile uint32_t g_pca9685_init_status;
extern volatile uint32_t g_pca9685_test_state;
extern volatile uint32_t g_pca9685_test_status;
extern volatile uint32_t g_pca9685_shutdown_status;
extern volatile uint32_t g_pca9685_ch15_pulse_us;
extern volatile uint32_t g_pca9685_left_upper_status;
/* Last successfully written PWM target; 0 means signal disabled, not 0 deg. */
extern volatile uint32_t g_pca9685_ch0_pulse_us;
extern volatile uint32_t g_pca9685_left_lower_status;
extern volatile uint32_t g_pca9685_ch1_pulse_us;
extern volatile uint32_t g_pca9685_third_status;
extern volatile uint32_t g_pca9685_ch2_pulse_us;
extern volatile uint32_t g_pca9685_fourth_status;
extern volatile uint32_t g_pca9685_ch3_pulse_us;
extern volatile uint32_t g_pca9685_ch4_pulse_us;
extern volatile uint32_t g_pca9685_eye_sweep_state;
extern volatile uint32_t g_pca9685_eye_sweep_status;
extern volatile uint32_t g_pca9685_eye_sweep_started;
extern volatile uint32_t g_pca9685_eye_sweep_completed;
extern volatile uint32_t g_pca9685_ch6_pulse_us;
extern volatile uint32_t g_pca9685_mouth_state;
extern volatile uint32_t g_pca9685_mouth_status;
extern volatile uint32_t g_pca9685_mouth_cycles_remaining;
extern volatile uint32_t g_pca9685_mouth_started;
extern volatile uint32_t g_pca9685_mouth_completed;
extern volatile uint32_t g_pca9685_blink_state;
extern volatile uint32_t g_pca9685_blink_status;
extern volatile uint32_t g_pca9685_blink_started;
extern volatile uint32_t g_pca9685_blink_completed;
extern volatile uint32_t g_pca9685_eyebrow_status;
extern volatile uint32_t g_pca9685_ch8_pulse_us;
extern volatile uint32_t g_pca9685_ch9_pulse_us;
extern volatile uint32_t g_pca9685_ch10_pulse_us;
extern volatile uint32_t g_pca9685_ch11_pulse_us;
extern volatile uint32_t g_pca9685_ch12_pulse_us;
extern volatile uint32_t g_pca9685_ch13_pulse_us;
extern volatile uint32_t g_pca9685_ch14_pulse_us;

/* I2C1 PB6=SCL, PB7=SDA, 100 kHz. CH0=10, CH1=44, CH2=60 (right upper), CH3=64 deg;
   CH4=84 deg (horizontal gaze), CH5=150 deg (vertical gaze), CH6=7.2 deg (mouth), CH8..11=135/30/80/0 deg (eyebrows);
   CH12/13=0 deg (left cheek/nose), CH14/15=180 deg (right cheek/nose).
   Only CH7 remains off; 0 deg is an enabled 500us pulse. */
HAL_StatusTypeDef PCA9685_BoardInit(void);
/* Commands2/3: physical13/15 cheek cords to60/120 or0/180 degrees.
   Commands4/5: physical14/16 nose cords to30/155 or0/180 degrees.
   Absolute targets, hold enabled PWM; repeated commands do not accumulate. */
HAL_StatusTypeDef PCA9685_RaiseCheeks(void);
HAL_StatusTypeDef PCA9685_RestoreCheeks(void);
/* One combined mouth pull: CH4/6 lift by0.4*pull, CH5/7 retract bypull.
   Input0..50 degrees, mirrored right outputs. Smooth latest-target tracking. */
HAL_StatusTypeDef PCA9685_SetMouthPullTarget(uint16_t pull_deg);
/* Inverse combination: lift0..50 degrees and retract0..20, same four channels. */
HAL_StatusTypeDef PCA9685_SetMouthLiftTarget(uint16_t lift_deg);
extern volatile uint32_t g_pca9685_corner_state;
extern volatile uint32_t g_pca9685_corner_completed;
/* Commands26/27 smoothly move only PWM13/15 to15/165 or0/180 and hold.
   START accepts a target; DONE confirms final PWM writes, not measured position.
   Commands2/3 cancel the transition; a second26/27 while moving returns BUSY. */
HAL_StatusTypeDef PCA9685_StartCheekSmile(uint8_t restore);
/* Live slider: bounded mirrored0..60 degree travel, retarget from current PWM. */
HAL_StatusTypeDef PCA9685_SetCheekTarget(uint16_t angle);
extern volatile uint32_t g_pca9685_cheek_state;
extern volatile uint32_t g_pca9685_cheek_command;
extern volatile uint32_t g_pca9685_cheek_completed;
HAL_StatusTypeDef PCA9685_RetractNose(void);
HAL_StatusTypeDef PCA9685_RestoreNose(void);
/* Commands 10/11/12: sequential CH8..CH11 writes, then hold; no timed motion.
   10 selects 120/45/50/30 deg; 11 restores 135/30/80/0 deg.
   12 selects mild frown 145/20/80/0 deg; physical expression needs calibration.
   Repeated targets are idempotent. Any write failure uses the shared bus latch. */
HAL_StatusTypeDef PCA9685_ActivateEyebrows(void);
HAL_StatusTypeDef PCA9685_RestoreEyebrows(void);
HAL_StatusTypeDef PCA9685_FrownEyebrows(void);
/* Commands 22/23: only inner brows CH8/CH9 move to100/65 or135/30 deg.
   Preserve CH10/CH11 and all other targets unless a shared bus fault occurs. */
HAL_StatusTypeDef PCA9685_ActivateInnerEyebrows(void);
HAL_StatusTypeDef PCA9685_RestoreInnerEyebrows(void);
/* Commands 17/18: only outer brows CH10/CH11 move to50/30 or80/0 deg.
   Preserve CH8/CH9 and all other targets unless a shared bus fault occurs. */
HAL_StatusTypeDef PCA9685_ActivateOuterEyebrows(void);
HAL_StatusTypeDef PCA9685_RestoreOuterEyebrows(void);
/* Commands 6/7 set CH6 to closed7.2/open15.2 and cancel an active mouth cycle. */
HAL_StatusTypeDef PCA9685_CloseMouth(void);
HAL_StatusTypeDef PCA9685_OpenMouth(void);
/* Command 8: three smooth open15.2/close7.2 cycles, ending closed. An initially
   open mouth first closes; HAL_BUSY preserves an active cycle. */
HAL_StatusTypeDef PCA9685_StartMouthCycles(void);
/* Command 5: CH4 smoothly moves current -> 60 -> 110 -> 60 -> 90 once.
   Nonblocking; HAL_BUSY preserves an active sweep without restarting/queuing. */
HAL_StatusTypeDef PCA9685_StartEyeSweep(void);
/* Command 3: close only the fourth eyelid, CH3, at 35 deg and hold. */
HAL_StatusTypeDef PCA9685_CloseFourthEyelid(void);
/* Command 4: open only the fourth eyelid, CH3, at 85 deg and hold. */
HAL_StatusTypeDef PCA9685_OpenFourthEyelid(void);
/* Command 1: set only the third eyelid, CH2, to 100 deg and hold. */
HAL_StatusTypeDef PCA9685_ResetThirdEyelid(void);
/* Command 2: close only the right upper eyelid, CH2, at 33 deg and hold. */
HAL_StatusTypeDef PCA9685_CloseThirdEyelid(void);
/* Commands 15/16: hold all four eyelids closed62/67/28/35 or open10/44/60/64.
   Overrides pending blink restoration; repeated targets do not accumulate. */
HAL_StatusTypeDef PCA9685_CloseBothEyes(void);
HAL_StatusTypeDef PCA9685_OpenBothEyes(void);
/* Command 27: CH1 moves to its absolute calibrated target of40 deg;
   holds this absolute target, never accumulating on repeated commands. */
HAL_StatusTypeDef PCA9685_AdvanceLeftLowerEyelid(void);
/* Command 9: close the left upper eyelid on CH0 at 62 deg and hold. */
HAL_StatusTypeDef PCA9685_CloseLeftUpperEyelid(void);
/* Command 29: close CH0..CH3 once; restore left targets at 200 ms and right
   targets at 200 ms + RIGHT_REOPEN_DELAY_MS (initially 33 ms).
   A manual eyelid command overrides that channel's pending restore target.
   Remain busy until both eyes have restored; no blocking delay. */
HAL_StatusTypeDef PCA9685_StartBothEyesBlink(void);
void PCA9685_BoardUpdate(void);

/* Protocol2 decimal parameters, integer tenths internally. */
HAL_StatusTypeDef PCA9685_SetCheekTargetX10(uint16_t value);
HAL_StatusTypeDef PCA9685_SetBrowTargetX10(uint8_t mode, uint16_t value);
HAL_StatusTypeDef PCA9685_SetMouthPullTargetX10(uint16_t value);
HAL_StatusTypeDef PCA9685_SetMouthLiftTargetX10(uint16_t value);

#endif
