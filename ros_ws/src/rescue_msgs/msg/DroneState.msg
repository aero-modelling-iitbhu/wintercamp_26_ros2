# Measured (noisy, slightly delayed) position and the current targets.  Metres.
float64 time
float32 x
float32 y
float32 z
float32 target_x
float32 target_y
float32 target_z
float32 battery            # 0..100
bool armed
bool crashed
bool active_x              # false while the helper is flying that axis (e.g. takeoff)
bool active_y
bool active_z
string status
