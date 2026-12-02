# Command to the drone, flight-controller style.  Neutral = 1500.  Range 1000..2000.
# pitch > 1500 -> accelerate toward +x ; roll > 1500 -> toward +y ; throttle: thrust (1500 hovers an unloaded drone)
float32 roll
float32 pitch
float32 yaw
float32 throttle
