# Task 3b: "fly there".  The simulator moves an invisible target point (the carrot) towards
# this position, at most `speed` metres per second, and the PID controller chases the carrot.
float32 x            # metres
float32 y            # metres
float32 z            # height in metres (0 = land)
float32 speed        # metres per second, 0.2 to 2.0
