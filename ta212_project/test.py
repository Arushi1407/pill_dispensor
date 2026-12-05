# quick one-shot test (from a Python shell)
import serial, time
s=serial.Serial("/dev/ttyACM0",115200,timeout=1); time.sleep(1)
s.write(b"DELTA:3200\n"); print("sent"); print(s.readline()); s.close()
