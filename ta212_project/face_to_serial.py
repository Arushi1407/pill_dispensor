import cv2, face_recognition, numpy as np, serial, time, sys
from collections import deque

# ===== SERIAL / MOTOR CONFIG =====
ARDUINO_PORT = "/dev/ttyACM0"
ARDUINO_BAUD = 115200

STEPS_PER_QUAD = 25              # <-- your measured value
QUADS_MAP = {
    "Arushi": 5,                 # 5 quadrants  -> 125 steps
    "atharv": 4,                 # 4 quadrants  -> 100 steps
    "harsh":  1,                 # 1 quadrant   -> 25 steps
}

DIST_THRESHOLD = 0.5
CONFIRM_FRAMES = 3
CLEAR_SECONDS = 2.0

ASSUMED_STEPS_PER_SEC = 300.0
MARGIN_SEC = 0.6

# ===== SERIAL =====
def open_arduino(port, baud):
    try:
        ser = serial.Serial(port, baud, timeout=0.2)
        time.sleep(1.0)
        ser.reset_input_buffer(); ser.reset_output_buffer()
        print(f"Opened Arduino serial on {port} @ {baud}")
        return ser
    except Exception as e:
        print("Arduino open failed:", e)
        return None

def send_and_wait_done(ser, steps):
    if not ser:
        time.sleep(abs(steps)/ASSUMED_STEPS_PER_SEC + MARGIN_SEC)
        return
    cmd = f"DELTA:{int(steps)}\n"
    ser.write(cmd.encode()); ser.flush()
    print("Sent ->", cmd.strip())
    start = time.time()
    timeout = max(0.2, abs(steps)/ASSUMED_STEPS_PER_SEC + 1.0 + MARGIN_SEC)
    while time.time() - start < timeout:
        try:
            line = ser.readline().decode(errors="ignore").strip()
            if line:
                print("Arduino ->", line)
                if "done" in line.lower():
                    break
        except:
            pass

# ===== LOAD KNOWN FACES =====
arushi_img = face_recognition.load_image_file("arushi.jpeg")
arushi_enc = face_recognition.face_encodings(arushi_img)[0]
atharv_img = face_recognition.load_image_file("atharv.jpg")
atharv_enc = face_recognition.face_encodings(atharv_img)[0]
harsh_img = face_recognition.load_image_file("harsh.jpg")
harsh_enc = face_recognition.face_encodings(harsh_img)[0]

encs = [arushi_enc, atharv_enc, harsh_enc]
names = ["Arushi", "atharv", "harsh"]

ser = open_arduino(ARDUINO_PORT, ARDUINO_BAUD)
cap = cv2.VideoCapture(0)
if not cap.isOpened():
    print("Cannot open camera"); sys.exit(1)
print("Press 'q' to quit.")

recent_names = deque(maxlen=CONFIRM_FRAMES)
armed = True
last_seen_time = 0.0

while True:
    ok, frame = cap.read()
    if not ok:
        print("Camera read fail"); break

    small = cv2.resize(frame, (0,0), fx=0.25, fy=0.25)
    rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)

    locs = face_recognition.face_locations(rgb)
    encs_frame = face_recognition.face_encodings(rgb, locs)

    best_name = "Unknown"
    best_dist = 1.0
    for fe in encs_frame:
        d = face_recognition.face_distance(encs, fe)
        i = int(np.argmin(d))
        if d[i] < best_dist:
            best_dist = float(d[i])
            best_name = names[i] if d[i] < DIST_THRESHOLD else "Unknown"

    recent_names.append(best_name)
    known_now = (best_name != "Unknown")
    now = time.time()
    if known_now:
        last_seen_time = now

    # re-arm when no known face for a while
    if not armed and (now - last_seen_time) >= CLEAR_SECONDS:
        armed = True
        recent_names.clear()
        print("Re-armed (scene clear).")

    # trigger only once per arrival
    if armed:
        if len(recent_names) == CONFIRM_FRAMES and len(set(recent_names)) == 1 and recent_names[-1] != "Unknown":
            who = recent_names[-1]
            quads = QUADS_MAP.get(who, 0)
            if quads > 0:
                steps = quads * STEPS_PER_QUAD
                print(f"[TRIGGER] {who}: {quads} quadrants = {steps} steps")
                send_and_wait_done(ser, steps)
                armed = False
                recent_names.clear()

    # draw UI
    face_names = [best_name]*len(locs)
    for (top,right,bottom,left), nm in zip(locs, face_names):
        top*=4; right*=4; bottom*=4; left*=4
        cv2.rectangle(frame,(left,top),(right,bottom),(0,255,0),2)
        cv2.rectangle(frame,(left,bottom-35),(right,bottom),(0,255,0),cv2.FILLED)
        cv2.putText(frame,nm,(left+6,bottom-6),cv2.FONT_HERSHEY_DUPLEX,0.8,(255,255,255),1)

    cv2.imshow("Video", frame)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release(); cv2.destroyAllWindows()
if ser: ser.close()
