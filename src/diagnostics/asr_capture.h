#ifndef VELAPET_ASR_CAPTURE_H
#define VELAPET_ASR_CAPTURE_H

/* Starts one bounded microphone capture on a worker thread. */
int velapet_asr_capture_start(void);
/* Defer optional ADC debug output during the serial microphone stream. */
int velapet_asr_capture_busy(void);

#endif
