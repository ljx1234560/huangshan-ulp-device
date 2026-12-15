# Diagnostics

Implement deterministic serial commands for hardware inspection here. Commands should return machine-readable status in addition to human-readable logs so host-side tests can consume them reliably.

`speaker_test` plays one 1.5-second, 1 kHz PCM tone at bounded amplitude through the board speaker and closes the audio client. It prints `MANUAL_CONFIRM` when the stream completes; a person must confirm audible quality. Use it only with a speaker connected to the socket marked `SPK`.

`mic_test start` opens the on-board microphone for at most 120 seconds. `mic_test status` reports sample count, the latest mean absolute PCM level, the maximum level during the first two seconds (`baseline`), the maximum later level (`voice`), and the raw peak. `mic_test stop` closes the input early. Only numeric levels are retained; PCM is never saved or played back. The first two seconds can include codec startup transients, so compare a quiet `latest` reading with a reading observed during deliberate speech or clapping. The command's `MANUAL_CONFIRM` result proves sampling, not that the intended voice was heard.

`asr_capture arm` opens a 16 kHz mono microphone stream for at most 120 seconds; `asr_capture go` captures at most eight seconds and emits hex PCM with length and FNV-1a checksum on the serial console. `asr_capture stop` cancels the armed state. `host/local-asr/device_asr.py` validates the transcript and runs an offline Whisper model on the PC. This diagnostic does not install an on-device ASR service. Captured audio is exposed on serial and should only be run with the user's consent.
